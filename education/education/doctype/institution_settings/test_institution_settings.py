# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.doctype.grading_scale.grading_scale import get_default_grading_scale
from education.education.profile import get_profile
from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	ProfileTestCase,
	make_grading_scale,
	make_institution_settings,
	make_program,
	make_user,
)

# The tests make their own records; the test records of these links pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company", "Email Account"]


class TestInstitutionSettings(ProfileTestCase):
	def test_named_after_its_company(self):
		settings = make_institution_settings()
		self.assertEqual(settings.name, COMPANY)

	def test_one_per_company(self):
		make_institution_settings()
		self.assertRaises(frappe.DuplicateEntryError, make_institution_settings)

	def test_blank_fields_are_not_overrides(self):
		settings = make_institution_settings(attendance_mode="Daily register")
		self.assertEqual(settings.get_overrides(), {"attendance_mode": "Daily register"})

	def test_exam_eligibility_is_overridden_only_when_switched_on(self):
		settings = make_institution_settings(exam_min_attendance=60, exam_requires_fee_clearance=0)
		self.assertEqual(settings.get_overrides(), {})

		settings.override_exam_eligibility = 1
		self.assertEqual(
			settings.get_overrides(), {"exam_min_attendance": 60, "exam_requires_fee_clearance": 0}
		)

	def test_staff_see_only_their_own_company(self):
		make_institution_settings(COMPANY)
		make_institution_settings(OTHER_COMPANY)
		make_user("profile-settings@example.com", ["Academics User"], company=COMPANY)

		frappe.set_user("profile-settings@example.com")
		self.assertEqual(frappe.get_list("Institution Settings", pluck="name"), [COMPANY])
		self.assertFalse(frappe.has_permission("Institution Settings", "read", OTHER_COMPANY))

	def test_academics_user_cannot_change_settings(self):
		settings = make_institution_settings()
		make_user("profile-reader@example.com", ["Academics User"])

		frappe.set_user("profile-reader@example.com")
		self.assertTrue(frappe.has_permission("Institution Settings", "read", settings.name))
		self.assertFalse(frappe.has_permission("Institution Settings", "write", settings.name))

	# default grading scale

	def test_default_grading_scale_is_read_through_the_profile(self):
		scale = make_grading_scale().name
		make_institution_settings(grading_scale=scale)
		program = make_program()

		self.assertEqual(get_profile(program.name).grading_scale, scale)
		self.assertEqual(get_profile(company=COMPANY).grading_scale, scale)
		self.assertIsNone(get_profile(company=OTHER_COMPANY).grading_scale)
		self.assertIsNone(get_profile().grading_scale)

	def test_default_grading_scale_follows_its_versions_by_date(self):
		first = make_grading_scale(effective_from="2026-01-01")
		second = first.create_new_version("Test Scale 2027", "2027-01-01")
		make_institution_settings(grading_scale=first.name)
		program = make_program()

		self.assertEqual(get_default_grading_scale(program.name, date="2026-06-01"), first.name)
		self.assertEqual(get_default_grading_scale(program.name, date="2027-06-01"), second)
		self.assertIsNone(get_default_grading_scale(company=OTHER_COMPANY))

	def test_default_grading_scale_must_belong_to_the_company(self):
		scale = make_grading_scale(company=OTHER_COMPANY).name
		self.assertRaisesRegex(
			frappe.ValidationError, "not to Company", make_institution_settings, grading_scale=scale
		)

	def test_default_grading_scale_is_not_a_classification_or_disabled(self):
		classification = make_grading_scale("Degree", scale_type="Classification").name
		disabled = make_grading_scale("Old", disabled=1).name
		self.assertRaisesRegex(
			frappe.ValidationError, "Classification", make_institution_settings, grading_scale=classification
		)
		self.assertRaisesRegex(
			frappe.ValidationError, "disabled", make_institution_settings, grading_scale=disabled
		)
