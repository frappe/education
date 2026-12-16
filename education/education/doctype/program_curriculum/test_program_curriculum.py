# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.doctype.program_curriculum.program_curriculum import (
	ProgramCurriculumLockedError,
	get_curriculum_levels,
	get_curriculum_unit,
	get_program_curriculum,
	lock_program_curriculum,
)
from education.education.profile_testing import (
	ACADEMIC_LEVELS,
	COMPANY,
	OTHER_COMPANY,
	UNIT_CATEGORIES,
	ProfileTestCase,
	curriculum_unit,
	make_grading_scale,
	make_program,
	make_program_curriculum,
	make_unit,
	make_user,
)

# The tests make their own records; these test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company", "Department", "Area of Study"]

YEAR_1, YEAR_2 = (name for name, _sequence in ACADEMIC_LEVELS)
CORE, ELECTIVE = UNIT_CATEGORIES


class TestProgramCurriculum(ProfileTestCase):
	def setUp(self):
		super().setUp()
		self.program = make_program("BSc Computer Science").name

	# names and Company

	def test_named_per_company(self):
		other_program = make_program("BSc Computer Science", company=OTHER_COMPANY).name
		self.assertEqual(make_program_curriculum(self.program, "BSc CS 2025").name, "BSc CS 2025 - _TC")
		self.assertEqual(make_program_curriculum(other_program, "BSc CS 2025").name, "BSc CS 2025 - _TC1")

	def test_company_comes_from_the_program(self):
		other_program = make_program("Diploma in ICT", company=OTHER_COMPANY).name
		curriculum = make_program_curriculum(other_program, company=COMPANY)
		self.assertEqual(curriculum.company, OTHER_COMPANY)

	def test_company_never_changes(self):
		curriculum = make_program_curriculum(self.program)
		curriculum.company = OTHER_COMPANY
		curriculum.save()
		self.assertEqual(frappe.db.get_value("Program Curriculum", curriculum.name, "company"), COMPANY)

	def test_unit_of_another_company_is_rejected(self):
		unit = make_unit("CSC 201", company=OTHER_COMPANY).name
		self.assertRaisesRegex(
			frappe.ValidationError, "not to Company", make_program_curriculum, self.program, units=[(unit,)]
		)

	def test_classification_scale_of_another_company_is_rejected(self):
		scale = make_grading_scale(company=OTHER_COMPANY, scale_type="Classification").name
		self.assertRaisesRegex(
			frappe.ValidationError,
			"not to Company",
			make_program_curriculum,
			self.program,
			classification_scale=scale,
		)

	# classification scale

	def test_classification_scale_must_be_of_type_classification(self):
		scale = make_grading_scale("Marks", scale_type="Marks to grade").name
		self.assertRaisesRegex(
			frappe.ValidationError,
			"Pick a scale of type Classification",
			make_program_curriculum,
			self.program,
			classification_scale=scale,
		)
		classes = make_grading_scale("Classes", scale_type="Classification").name
		self.assertEqual(
			make_program_curriculum(self.program, classification_scale=classes).classification_scale, classes
		)

	def test_disabled_classification_scale_is_rejected(self):
		scale = make_grading_scale(scale_type="Classification", disabled=1).name
		self.assertRaisesRegex(
			frappe.ValidationError,
			"is disabled",
			make_program_curriculum,
			self.program,
			classification_scale=scale,
		)

	# units

	def test_blank_credits_take_the_unit_default(self):
		unit = make_unit("CSC 201", credits=3).name
		curriculum = make_program_curriculum(self.program, units=[(unit,)])
		self.assertEqual(curriculum.units[0].credits, 3)

	def test_credits_set_in_the_curriculum_are_kept(self):
		unit = make_unit("CSC 201", credits=3).name
		other = make_unit("ATT 300", credits=3).name
		curriculum = make_program_curriculum(
			self.program, units=[(unit, YEAR_1, CORE, 4), (other, YEAR_1, None, 0)]
		)
		self.assertEqual([row.credits for row in curriculum.units], [4, 0])

	def test_unit_is_listed_once_per_level(self):
		unit = make_unit("CSC 340").name
		curriculum = make_program_curriculum(self.program, units=[(unit, YEAR_1), (unit, YEAR_2)])
		self.assertEqual(len(curriculum.units), 2)
		self.assertRaisesRegex(
			frappe.ValidationError,
			"already listed",
			make_program_curriculum,
			self.program,
			"Twice",
			units=[(unit, YEAR_1), (unit, YEAR_1)],
		)

	def test_credits_cannot_be_negative(self):
		unit = make_unit("CSC 201").name
		self.assertRaises(
			frappe.ValidationError, make_program_curriculum, self.program, units=[(unit, YEAR_1, None, -1)]
		)
		self.assertRaises(
			frappe.ValidationError,
			make_program_curriculum,
			self.program,
			"Negative",
			total_credits_required=-1,
		)

	# credit totals

	def test_minimum_load_must_not_be_above_the_maximum(self):
		self.assertRaisesRegex(
			frappe.ValidationError,
			"must not be above",
			make_program_curriculum,
			self.program,
			min_credits_per_period=25,
			max_credits_per_period=24,
		)
		# no maximum
		make_program_curriculum(self.program, min_credits_per_period=15, max_credits_per_period=0)

	def test_category_is_listed_once(self):
		rows = [{"unit_category": CORE, "minimum_credits": 10}, {"unit_category": CORE, "minimum_credits": 5}]
		self.assertRaisesRegex(
			frappe.ValidationError,
			"more than once",
			make_program_curriculum,
			self.program,
			category_minimums=rows,
		)

	def test_category_minimums_must_fit_the_total(self):
		rows = [
			{"unit_category": CORE, "minimum_credits": 120},
			{"unit_category": ELECTIVE, "minimum_credits": 50},
		]
		self.assertRaisesRegex(
			frappe.ValidationError,
			"more than the 160 Total Credits Required",
			make_program_curriculum,
			self.program,
			total_credits_required=160,
			category_minimums=rows,
		)

	def test_too_few_units_only_warn(self):
		unit = make_unit("CSC 201", credits=3).name
		frappe.clear_messages()
		curriculum = make_program_curriculum(
			self.program,
			total_credits_required=160,
			category_minimums=[{"unit_category": CORE, "minimum_credits": 120}],
			units=[(unit, YEAR_1, CORE)],
		)
		self.assertTrue(curriculum.name)
		messages = " ".join(message.get("message") for message in frappe.get_message_log())
		self.assertIn("less than the 160 Total Credits Required", messages)
		self.assertIn("less than the minimum of 120", messages)

	# versions

	def test_new_version_copies_the_curriculum(self):
		unit = make_unit("CSC 201", credits=3).name
		first = make_program_curriculum(
			self.program, "BSc CS 2025", "2025-09-01", units=[(unit, YEAR_2, CORE, 4)]
		)
		second = frappe.get_doc("Program Curriculum", first.create_new_version("BSc CS 2027", "2027-09-01"))

		self.assertEqual((first.version, second.version), (1, 2))
		self.assertEqual(second.previous_version, first.name)
		self.assertEqual(second.program, self.program)
		self.assertEqual(
			[(row.unit, row.academic_level, row.credits) for row in second.units], [(unit, YEAR_2, 4)]
		)

	def test_new_version_needs_a_later_date_and_a_name_of_its_own(self):
		first = make_program_curriculum(self.program, "BSc CS 2025", "2025-09-01")
		self.assertRaisesRegex(
			frappe.ValidationError,
			"must take effect after",
			first.create_new_version,
			"BSc CS 2024",
			"2025-09-01",
		)
		self.assertRaisesRegex(
			frappe.ValidationError,
			"a name of its own",
			first.create_new_version,
			"bsc cs 2025 ",
			"2026-09-01",
		)

	def test_version_in_effect_on_a_date(self):
		self.assertIsNone(get_program_curriculum(self.program, "2026-09-01"))
		first = make_program_curriculum(self.program, "BSc CS 2025", "2025-09-01").name
		second = make_program_curriculum(self.program, "BSc CS 2027", "2027-09-01").name

		self.assertIsNone(get_program_curriculum(self.program, "2025-08-31"))
		self.assertEqual(get_program_curriculum(self.program, "2026-09-01"), first)
		self.assertEqual(get_program_curriculum(self.program, "2027-09-01"), second)

		frappe.db.set_value("Program Curriculum", second, "disabled", 1)
		self.assertEqual(get_program_curriculum(self.program, "2027-09-01"), first)

	# lookups

	def test_levels_come_from_the_units_lowest_first(self):
		units = [make_unit(code).name for code in ("CSC 201", "CSC 101", "CSC 102")]
		curriculum = make_program_curriculum(
			self.program, units=[(units[0], YEAR_2), (units[1], YEAR_1), (units[2], YEAR_1)]
		)
		self.assertEqual(get_curriculum_levels(curriculum.name), [YEAR_1, YEAR_2])
		self.assertEqual(get_curriculum_levels(make_program_curriculum(self.program, "Empty").name), [])

	def test_unit_details_for_registration(self):
		unit = make_unit("CSC 340", credits=3).name
		curriculum = make_program_curriculum(
			self.program,
			units=[curriculum_unit(unit, YEAR_1, ELECTIVE, 3, 2), curriculum_unit(unit, YEAR_2, ELECTIVE, 4)],
		).name

		details = get_curriculum_unit(curriculum, unit, YEAR_2)
		self.assertEqual(
			(details.academic_level, details.unit_category, details.credits), (YEAR_2, ELECTIVE, 4)
		)
		self.assertEqual(get_curriculum_unit(curriculum, unit).period, 2)
		self.assertIsNone(get_curriculum_unit(curriculum, make_unit("CSC 999").name))

	# lock

	def test_locked_curriculum_keeps_its_rules(self):
		unit = make_unit("CSC 201", credits=3).name
		curriculum = make_program_curriculum(self.program, total_credits_required=160, units=[(unit,)])
		lock_program_curriculum(curriculum.name)
		curriculum = frappe.get_doc("Program Curriculum", curriculum.name)

		curriculum.units[0].credits = 4
		self.assertRaises(ProgramCurriculumLockedError, curriculum.save)

		curriculum.reload()
		curriculum.total_credits_required = 150
		self.assertRaises(ProgramCurriculumLockedError, curriculum.save)

		curriculum.reload()
		curriculum.description = "Replaced in 2027."
		curriculum.disabled = 1
		curriculum.save()
		self.assertTrue(curriculum.locked)

	def test_locked_curriculum_cannot_be_deleted(self):
		curriculum = make_program_curriculum(self.program).name
		lock_program_curriculum(curriculum)
		self.assertRaises(ProgramCurriculumLockedError, frappe.delete_doc, "Program Curriculum", curriculum)

	def test_new_version_starts_unlocked(self):
		first = make_program_curriculum(self.program, "BSc CS 2025", "2025-09-01")
		lock_program_curriculum(first.name)
		first.reload()
		second = frappe.get_doc("Program Curriculum", first.create_new_version("BSc CS 2027", "2027-09-01"))
		self.assertFalse(second.locked)

	# permissions

	def test_faculty_may_only_read(self):
		curriculum = make_program_curriculum(self.program).name
		make_user("curriculum-faculty@example.com", ["Faculty"])

		frappe.set_user("curriculum-faculty@example.com")
		self.assertTrue(frappe.has_permission("Program Curriculum", "read", curriculum))
		self.assertFalse(frappe.has_permission("Program Curriculum", "write", curriculum))
		self.assertRaises(frappe.PermissionError, make_program_curriculum, self.program, "Faculty Curriculum")

	def test_academics_user_maintains_curricula(self):
		make_user("curriculum-academics@example.com", ["Academics User"], company=COMPANY)

		frappe.set_user("curriculum-academics@example.com")
		unit = make_unit("CSC 201", credits=3).name
		curriculum = make_program_curriculum(self.program, units=[(unit, YEAR_1, CORE)])
		self.assertEqual(curriculum.company, COMPANY)
