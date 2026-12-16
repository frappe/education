# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.doctype.grading_scale.grading_scale import (
	GradingScaleLockedError,
	get_band,
	get_effective_version,
	get_level,
	lock_grading_scale,
)
from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	ProfileTestCase,
	make_grading_scale,
	make_user,
)
from education.presets.grading_scales import GRADING_SCALE_PRESETS, get_example_bands

# The tests make their own records; these test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company"]


def bands(*rows):
	"""Bands from (grade, from, to, grade points, pass) rows."""
	return [
		{"grade": grade, "from_score": low, "to_score": high, "grade_points": points, "is_passing": passing}
		for grade, low, high, points, passing in rows
	]


def marks_scale(*rows, **values):
	return make_grading_scale(scale_type="Marks to grade", bands=bands(*rows), **values)


class TestGradingScale(ProfileTestCase):
	# names and Company

	def test_named_per_company(self):
		self.assertEqual(make_grading_scale("University 4.0").name, "University 4.0 - _TC")
		self.assertEqual(
			make_grading_scale("University 4.0", company=OTHER_COMPANY).name, "University 4.0 - _TC1"
		)

	def test_name_is_used_once_per_company(self):
		make_grading_scale()
		self.assertRaises(frappe.DuplicateEntryError, make_grading_scale)

	def test_company_comes_from_the_user_default(self):
		make_user("scale-default@example.com", ["Academics User"])
		frappe.defaults.set_user_default("company", OTHER_COMPANY, "scale-default@example.com")

		frappe.set_user("scale-default@example.com")
		self.assertEqual(make_grading_scale(company=None).company, OTHER_COMPANY)

	def test_company_never_changes(self):
		scale = make_grading_scale()
		scale.company = OTHER_COMPANY
		self.assertRaises(frappe.CannotChangeConstantError, scale.save)

	def test_faculty_may_only_read(self):
		scale = make_grading_scale()
		make_user("scale-faculty@example.com", ["Faculty"])

		frappe.set_user("scale-faculty@example.com")
		self.assertTrue(frappe.has_permission("Grading Scale", "read", scale.name))
		self.assertFalse(frappe.has_permission("Grading Scale", "write", scale.name))
		self.assertRaises(frappe.PermissionError, make_grading_scale, "Faculty Scale")

	# score bands

	def test_whole_number_and_decimal_bands_touch(self):
		whole = marks_scale(("Pass", 50, 100, 0, 1), ("Fail", 0, 49, 0, 0), scale_name="Whole")
		self.assertEqual([band.grade for band in whole.bands], ["Pass", "Fail"])
		marks_scale(("Pass", 50, 100, 0, 1), ("Fail", 0, 49.99, 0, 0), scale_name="Decimal")
		marks_scale(("Pass", 50, 100, 0, 1), ("Fail", 0, 49.9, 0, 0), scale_name="One Decimal")

	def test_bands_are_listed_from_the_highest(self):
		scale = marks_scale(("Fail", 0, 49, 0, 0), ("Merit", 70, 100, 0, 1), ("Pass", 50, 69, 0, 1))
		self.assertEqual(
			[(band.idx, band.grade) for band in scale.bands], [(1, "Merit"), (2, "Pass"), (3, "Fail")]
		)

	def test_gap_between_bands_is_rejected(self):
		for low_top in (48, 49.98, 49.8):
			with self.subTest(low_top=low_top):
				self.assertRaisesRegex(
					frappe.ValidationError,
					"have no band",
					marks_scale,
					("Pass", 50, 100, 0, 1),
					("Fail", 0, low_top, 0, 0),
				)

	def test_overlapping_bands_are_rejected(self):
		for low_top in (50, 60):
			with self.subTest(low_top=low_top):
				self.assertRaisesRegex(
					frappe.ValidationError,
					"overlap",
					marks_scale,
					("Pass", 50, 100, 0, 1),
					("Fail", 0, low_top, 0, 0),
				)

	def test_bands_must_cover_the_whole_range(self):
		self.assertRaisesRegex(
			frappe.ValidationError,
			"must start at the Lowest Score",
			marks_scale,
			("Pass", 50, 100, 0, 1),
			("Fail", 10, 49, 0, 0),
		)
		self.assertRaisesRegex(
			frappe.ValidationError,
			"must end at the Highest Score",
			marks_scale,
			("Pass", 50, 90, 0, 1),
			("Fail", 0, 49, 0, 0),
		)

	def test_band_must_lie_inside_the_range(self):
		self.assertRaisesRegex(
			frappe.ValidationError,
			"must lie between",
			marks_scale,
			("Pass", 50, 110, 0, 1),
			("Fail", 0, 49, 0, 0),
		)

	def test_from_must_not_be_above_to(self):
		self.assertRaisesRegex(
			frappe.ValidationError,
			"From must not be above To",
			marks_scale,
			("Pass", 100, 50, 0, 1),
			("Fail", 0, 49, 0, 0),
		)

	def test_from_and_to_are_required(self):
		self.assertRaisesRegex(
			frappe.ValidationError,
			"From and To are required",
			marks_scale,
			("Pass", 50, None, 0, 1),
			("Fail", 0, 49, 0, 0),
		)

	def test_lowest_score_must_be_below_the_highest(self):
		self.assertRaisesRegex(
			frappe.ValidationError,
			"must be below the Highest Score",
			marks_scale,
			("Pass", 0, 0, 0, 1),
			minimum_score=0,
			maximum_score=0,
		)

	def test_classification_covers_the_range_of_the_average(self):
		scale = make_grading_scale("Degree", scale_type="Classification")
		self.assertEqual(get_band(scale.name, 3.75).grade, "First Class")
		self.assertEqual(get_band(scale.name, 2.995).grade, "Second Class Lower")

	# grades, points and passing

	def test_grade_is_used_once_per_scale(self):
		self.assertRaisesRegex(
			frappe.ValidationError,
			"more than once",
			marks_scale,
			("A", 50, 100, 0, 1),
			("a", 0, 49, 0, 0),
		)

	def test_grade_points_are_required_on_a_grade_points_scale(self):
		self.assertRaisesRegex(
			frappe.ValidationError,
			"Grade Points are required",
			make_grading_scale,
			bands=bands(("A", 50, 100, 4, 1), ("F", 0, 49, None, 0)),
		)

	def test_better_bands_may_not_have_fewer_points(self):
		self.assertRaisesRegex(
			frappe.ValidationError,
			"may not have fewer Grade Points",
			make_grading_scale,
			bands=bands(("A", 50, 100, 1, 1), ("F", 0, 49, 2, 0)),
		)
		self.assertRaisesRegex(
			frappe.ValidationError,
			"may not have fewer Grade Points",
			make_grading_scale,
			scale_type="Levels",
			bands=bands(("EE", None, None, 1, 1), ("BE", None, None, 4, 0)),
		)

	def test_failing_band_may_not_be_better_than_a_passing_one(self):
		self.assertRaisesRegex(
			frappe.ValidationError,
			"which passes",
			marks_scale,
			("A", 50, 100, 0, 0),
			("F", 0, 49, 0, 1),
		)

	def test_a_band_must_pass(self):
		self.assertRaisesRegex(
			frappe.ValidationError,
			"At least one band must pass",
			marks_scale,
			("A", 50, 100, 0, 0),
			("F", 0, 49, 0, 0),
		)

	def test_competence_and_pass_fail_need_a_failing_band(self):
		for scale_type in ("Competence", "Pass/Fail"):
			with self.subTest(scale_type=scale_type):
				self.assertRaisesRegex(
					frappe.ValidationError,
					"does not pass",
					make_grading_scale,
					scale_type=scale_type,
					bands=bands(("Yes", None, None, None, 1)),
				)

	def test_level_scales_keep_no_score_ranges(self):
		scale = make_grading_scale(
			"Rubric", scale_type="Levels", bands=bands(("EE", 80, 100, 4, 1), ("BE", 0, 79, 1, 0))
		)
		scale.reload()
		self.assertEqual([(band.from_score, band.to_score) for band in scale.bands], [(0, 0), (0, 0)])
		self.assertEqual([band.grade for band in scale.bands], ["EE", "BE"])

	def test_outcome_scales_keep_no_grade_points(self):
		scale = make_grading_scale(
			"TVET", scale_type="Competence", bands=bands(("C", None, None, 2, 1), ("NYC", None, None, 1, 0))
		)
		scale.reload()
		self.assertEqual([band.grade_points for band in scale.bands], [0, 0])

	# lookups

	def test_score_gets_the_band_with_the_highest_from_it_reaches(self):
		scale = make_grading_scale().name
		for score, grade in ((100, "A"), (70, "A"), (69.995, "B"), (69.99, "B"), (40, "D"), (0, "E")):
			with self.subTest(score=score):
				self.assertEqual(get_band(scale, score).grade, grade)
		self.assertEqual(
			get_band(scale, 75),
			{"grade": "A", "grade_points": 4.0, "is_passing": 1, "description": "Excellent"},
		)

	def test_score_outside_the_range_is_rejected(self):
		scale = make_grading_scale().name
		for score in (-1, 100.01):
			with self.subTest(score=score):
				self.assertRaisesRegex(frappe.ValidationError, "outside the range", get_band, scale, score)

	def test_level_scale_has_no_score_bands(self):
		scale = make_grading_scale("Rubric", scale_type="Levels").name
		self.assertRaisesRegex(frappe.ValidationError, "lists levels", get_band, scale, 50)

	def test_level_is_found_by_grade(self):
		scale = make_grading_scale("Rubric", scale_type="Levels").name
		self.assertEqual(get_level(scale, "me").grade_points, 3)
		self.assertRaisesRegex(frappe.ValidationError, "has no grade", get_level, scale, "XX")

	# lock

	def test_locked_scale_cannot_change(self):
		scale = make_grading_scale()
		lock_grading_scale(scale.name)

		scale = frappe.get_doc("Grading Scale", scale.name)
		scale.bands[0].grade_points = 5
		self.assertRaises(GradingScaleLockedError, scale.save)

		scale.reload()
		scale.scale_type = "Marks to grade"
		self.assertRaises(GradingScaleLockedError, scale.save)

		scale.reload()
		scale.maximum_score = 120
		self.assertRaises(GradingScaleLockedError, scale.save)

	def test_locked_scale_may_be_described_or_disabled(self):
		scale = make_grading_scale()
		lock_grading_scale(scale.name)

		scale = frappe.get_doc("Grading Scale", scale.name)
		scale.update({"description": "Used by the 2026 cohort", "disabled": 1, "locked": 0})
		scale.save()
		self.assertEqual(frappe.db.get_value("Grading Scale", scale.name, ["disabled", "locked"]), (1, 1))

	def test_locked_scale_cannot_be_deleted(self):
		scale = make_grading_scale()
		lock_grading_scale(scale.name)
		self.assertRaises(GradingScaleLockedError, frappe.delete_doc, "Grading Scale", scale.name)

	def test_new_scale_starts_unlocked(self):
		self.assertEqual(make_grading_scale(locked=1).locked, 0)

	# versions

	def test_new_version_copies_the_scale(self):
		first = make_grading_scale("University 4.0", effective_from="2026-01-01")
		lock_grading_scale(first.name)

		name = frappe.get_doc("Grading Scale", first.name).create_new_version(
			"University 4.0 2027", "2027-01-01"
		)
		second = frappe.get_doc("Grading Scale", name)
		self.assertEqual(name, "University 4.0 2027 - _TC")
		self.assertEqual((second.version, second.previous_version, second.locked), (2, first.name, 0))
		self.assertEqual(
			[(band.grade, band.grade_points) for band in second.bands],
			[(band.grade, band.grade_points) for band in first.bands],
		)
		self.assertEqual(frappe.db.get_value("Grading Scale", first.name, "superseded_by"), name)

	def test_new_version_comes_from_the_latest_one(self):
		first = make_grading_scale(effective_from="2026-01-01")
		first.create_new_version("Test Scale 2027", "2027-01-01")
		first.reload()
		self.assertRaisesRegex(
			frappe.ValidationError, "newer version", first.create_new_version, "Test Scale 2028", "2028-01-01"
		)

	def test_new_version_needs_a_name_of_its_own(self):
		first = make_grading_scale(effective_from="2026-01-01")
		self.assertRaisesRegex(
			frappe.ValidationError, "name of its own", first.create_new_version, "test scale", "2027-01-01"
		)

	def test_new_version_takes_effect_later(self):
		first = make_grading_scale(effective_from="2026-01-01")
		for date in ("2025-12-31", "2026-01-01"):
			with self.subTest(date=date):
				self.assertRaisesRegex(
					frappe.ValidationError,
					"take effect after",
					first.create_new_version,
					"Test Scale Later",
					date,
				)

	def test_deleting_the_latest_version_makes_the_previous_one_latest(self):
		first = make_grading_scale(effective_from="2026-01-01")
		second = first.create_new_version("Test Scale 2027", "2027-01-01")
		self.assertRaises(frappe.LinkExistsError, frappe.delete_doc, "Grading Scale", first.name)

		frappe.delete_doc("Grading Scale", second)
		self.assertIsNone(frappe.db.get_value("Grading Scale", first.name, "superseded_by"))

	def test_effective_version_by_date(self):
		first = make_grading_scale(effective_from="2026-01-01")
		second = first.create_new_version("Test Scale 2027", "2027-01-01")
		third = frappe.get_doc("Grading Scale", second).create_new_version("Test Scale 2028", "2028-01-01")
		for date, version in (
			("2025-06-01", first.name),
			("2026-01-01", first.name),
			("2027-06-30", second),
			("2028-01-01", third),
		):
			with self.subTest(date=date):
				self.assertEqual(get_effective_version(first.name, date), version)
				self.assertEqual(get_effective_version(third, date), version)

	# presets

	def test_every_example_is_a_valid_scale(self):
		for scale_type in GRADING_SCALE_PRESETS:
			with self.subTest(scale_type=scale_type):
				make_grading_scale(f"Example {scale_type}", scale_type=scale_type)

	def test_unknown_scale_type_has_no_example(self):
		self.assertRaises(frappe.ValidationError, get_example_bands, "Stars")
