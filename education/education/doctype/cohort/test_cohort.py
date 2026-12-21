# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.doctype.cohort.cohort import get_default_curriculum, get_or_create_cohort
from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	ProfileTestCase,
	make_academic_year,
	make_campus,
	make_cohort,
	make_intake,
	make_program,
	make_program_curriculum,
	make_study_mode,
	make_user,
	set_institution_profile,
)

# The tests make their own records; these test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company", "Department", "Area of Study", "Employee"]


class TestCohort(ProfileTestCase):
	def setUp(self):
		super().setUp()
		self.program = make_program("BSc Computer Science").name
		self.year = make_academic_year("Cohort Test 2026/27").name
		self.intake = make_intake(self.year, "September 2026").name
		self.curriculum = make_program_curriculum(self.program, "BSc CS 2026").name

	# names and Company

	def test_named_after_program_and_intake_per_company(self):
		other_program = make_program("BSc Computer Science", company=OTHER_COMPANY).name
		other_year = make_academic_year("Cohort Test 2026/27", company=OTHER_COMPANY).name
		other_intake = make_intake(other_year, "September 2026").name
		make_program_curriculum(other_program, "BSc CS 2026")

		cohort = make_cohort(self.program, self.intake)
		self.assertEqual(cohort.cohort_name, "BSc Computer Science - September 2026")
		self.assertEqual(cohort.name, "BSc Computer Science - September 2026 - _TC")
		self.assertEqual(
			make_cohort(other_program, other_intake).name, "BSc Computer Science - September 2026 - _TC1"
		)

	def test_name_shows_campus_and_study_mode(self):
		campus = make_campus("Westlands").name
		make_study_mode("Evening")
		cohort = make_cohort(self.program, self.intake, campus=campus, study_mode="Evening")
		self.assertEqual(cohort.cohort_name, "BSc Computer Science - September 2026 - Westlands - Evening")

	def test_given_name_is_kept(self):
		cohort = make_cohort(self.program, self.intake, cohort_name="BSc CS - Sep 2026")
		self.assertEqual(cohort.name, "BSc CS - Sep 2026 - _TC")

	def test_academic_year_comes_from_the_intake(self):
		self.assertEqual(make_cohort(self.program, self.intake).academic_year, self.year)

	def test_company_comes_from_the_program(self):
		cohort = make_cohort(self.program, self.intake, company=OTHER_COMPANY)
		self.assertEqual(cohort.company, COMPANY)

	def test_company_never_changes(self):
		cohort = make_cohort(self.program, self.intake)
		cohort.company = OTHER_COMPANY
		cohort.save()
		self.assertEqual(frappe.db.get_value("Cohort", cohort.name, "company"), COMPANY)

	def test_intake_of_another_company_is_rejected(self):
		other_year = make_academic_year("Cohort Test 2026/27", company=OTHER_COMPANY).name
		other_intake = make_intake(other_year, "September 2026").name
		self.assertRaisesRegex(
			frappe.ValidationError, "not to Company", make_cohort, self.program, other_intake
		)

	def test_campus_of_another_company_is_rejected(self):
		campus = make_campus("Other Campus", company=OTHER_COMPANY).name
		self.assertRaisesRegex(
			frappe.ValidationError, "not to Company", make_cohort, self.program, self.intake, campus=campus
		)

	def test_coordinator_of_another_company_is_rejected(self):
		coordinator = make_employee("Asha", OTHER_COMPANY)
		self.assertRaisesRegex(
			frappe.ValidationError,
			"not to Company",
			make_cohort,
			self.program,
			self.intake,
			cohort_coordinator=coordinator,
		)

	def test_coordinator_name_comes_from_the_employee(self):
		cohort = make_cohort(self.program, self.intake, cohort_coordinator=make_employee("Asha", COMPANY))
		self.assertEqual(cohort.cohort_coordinator_name, "Asha Cohort")

	# the cohort key

	def test_intake_is_mandatory_when_grouped_by_intake(self):
		self.assertRaisesRegex(
			frappe.ValidationError, "Intake is mandatory", make_cohort, self.program, academic_year=self.year
		)

	def test_one_cohort_per_program_and_intake(self):
		make_cohort(self.program, self.intake)
		self.assertRaises(
			frappe.DuplicateEntryError, make_cohort, self.program, self.intake, cohort_name="Copy"
		)

	def test_campus_and_study_mode_make_separate_cohorts(self):
		campus = make_campus("Westlands").name
		make_study_mode("Evening")
		make_cohort(self.program, self.intake)
		make_cohort(self.program, self.intake, campus=campus)
		make_cohort(self.program, self.intake, study_mode="Evening")
		make_cohort(self.program, self.intake, campus=campus, study_mode="Evening")
		self.assertEqual(frappe.db.count("Cohort", {"program": self.program}), 4)
		self.assertRaises(
			frappe.DuplicateEntryError,
			make_cohort,
			self.program,
			self.intake,
			campus=campus,
			cohort_name="Copy",
		)

	def test_grouped_by_academic_year(self):
		group_by_academic_year()
		cohort = make_cohort(self.program, academic_year=self.year)
		self.assertEqual(cohort.cohort_name, "BSc Computer Science - Cohort Test 2026/27")
		self.assertRaises(
			frappe.DuplicateEntryError, make_cohort, self.program, academic_year=self.year, cohort_name="Copy"
		)

	def test_intake_is_rejected_when_grouped_by_academic_year(self):
		group_by_academic_year()
		self.assertRaisesRegex(
			frappe.ValidationError, "Leave Intake blank", make_cohort, self.program, self.intake
		)

	def test_key_cannot_change(self):
		cohort = make_cohort(self.program, self.intake)
		self.assertTrue(cohort.meta.get_field("program").set_only_once)
		self.assertTrue(cohort.meta.get_field("intake").set_only_once)
		cohort.intake = make_intake(self.year, "January 2027", "2027-01-04", "2027-01-29").name
		self.assertRaises(frappe.CannotChangeConstantError, cohort.save)

	# curriculum version

	def test_curriculum_defaults_to_the_version_in_effect_at_the_intake(self):
		later = make_program_curriculum(
			self.program, "BSc CS 2027", effective_from="2027-01-01", previous_version=self.curriculum
		).name
		january = make_intake(self.year, "January 2027", "2027-01-04", "2027-01-29").name

		self.assertEqual(make_cohort(self.program, self.intake).curriculum_version, self.curriculum)
		self.assertEqual(make_cohort(self.program, january).curriculum_version, later)

	def test_curriculum_defaults_to_the_version_at_the_year_start_when_grouped_by_year(self):
		make_program_curriculum(
			self.program, "BSc CS 2027", effective_from="2026-10-01", previous_version=self.curriculum
		)
		group_by_academic_year()
		self.assertEqual(
			make_cohort(self.program, academic_year=self.year).curriculum_version, self.curriculum
		)

	def test_curriculum_is_mandatory(self):
		program = make_program("Diploma in ICT").name
		self.assertRaisesRegex(frappe.ValidationError, "has no curriculum", make_cohort, program, self.intake)

	def test_curriculum_not_yet_in_effect_is_not_picked(self):
		program = make_program("Diploma in ICT").name
		make_program_curriculum(program, "Diploma 2027", effective_from="2027-01-01")
		self.assertRaisesRegex(frappe.ValidationError, "has no curriculum", make_cohort, program, self.intake)

	def test_cohort_may_pick_another_version(self):
		variant = make_program_curriculum(self.program, "BSc CS Variant", effective_from="2027-01-01").name
		self.assertEqual(
			make_cohort(self.program, self.intake, curriculum_version=variant).curriculum_version, variant
		)

	def test_curriculum_of_another_program_is_rejected(self):
		other = make_program_curriculum(make_program("Diploma in ICT").name, "Diploma 2026").name
		self.assertRaisesRegex(
			frappe.ValidationError,
			"not to Program",
			make_cohort,
			self.program,
			self.intake,
			curriculum_version=other,
		)

	def test_disabled_curriculum_is_rejected(self):
		disabled = make_program_curriculum(self.program, "BSc CS Old", disabled=1).name
		self.assertRaisesRegex(
			frappe.ValidationError,
			"is disabled",
			make_cohort,
			self.program,
			self.intake,
			curriculum_version=disabled,
		)

	def test_saving_locks_the_curriculum(self):
		self.assertFalse(frappe.db.get_value("Program Curriculum", self.curriculum, "locked"))
		make_cohort(self.program, self.intake)
		self.assertTrue(frappe.db.get_value("Program Curriculum", self.curriculum, "locked"))

	def test_changing_the_version_locks_the_new_one(self):
		cohort = make_cohort(self.program, self.intake)
		variant = make_program_curriculum(self.program, "BSc CS Variant", effective_from="2027-01-01").name
		cohort.curriculum_version = variant
		cohort.save()
		self.assertTrue(frappe.db.get_value("Program Curriculum", variant, "locked"))

	def test_default_curriculum_for_the_form(self):
		self.assertEqual(get_default_curriculum(self.program, intake=self.intake), self.curriculum)
		self.assertEqual(get_default_curriculum(self.program, academic_year=self.year), self.curriculum)
		self.assertIsNone(get_default_curriculum(self.program))

	# completion and status

	def test_expected_completion_must_follow_the_start(self):
		self.assertRaisesRegex(
			frappe.ValidationError,
			"must be after",
			make_cohort,
			self.program,
			self.intake,
			expected_completion="2026-09-01",
		)
		cohort = make_cohort(self.program, self.intake, expected_completion="2029-07-31")
		self.assertEqual(str(cohort.expected_completion), "2029-07-31")

	def test_starts_active(self):
		self.assertEqual(make_cohort(self.program, self.intake).status, "Active")

	# created on admission

	def test_get_or_create_returns_the_existing_cohort(self):
		cohort = make_cohort(self.program, self.intake).name
		self.assertEqual(get_or_create_cohort(self.program, self.intake), cohort)
		self.assertEqual(frappe.db.count("Cohort", {"program": self.program}), 1)

	def test_get_or_create_creates_the_first_cohort(self):
		cohort = frappe.get_doc("Cohort", get_or_create_cohort(self.program, self.intake))
		self.assertEqual((cohort.program, cohort.intake), (self.program, self.intake))
		self.assertEqual(cohort.curriculum_version, self.curriculum)

	def test_get_or_create_ignores_campus_and_study_mode_unless_separated(self):
		campus = make_campus("Westlands").name
		make_study_mode("Evening")
		cohort = get_or_create_cohort(self.program, self.intake, campus=campus, study_mode="Evening")
		self.assertEqual(frappe.db.get_value("Cohort", cohort, ["campus", "study_mode"]), (None, None))

	def test_get_or_create_separates_by_campus_and_study_mode_when_set(self):
		set_institution_profile(separate_cohorts_by_campus=1, separate_cohorts_by_study_mode=1)
		campus = make_campus("Westlands").name
		make_study_mode("Evening")
		cohort = get_or_create_cohort(self.program, self.intake, campus=campus, study_mode="Evening")
		self.assertEqual(frappe.db.get_value("Cohort", cohort, ["campus", "study_mode"]), (campus, "Evening"))
		self.assertNotEqual(get_or_create_cohort(self.program, self.intake), cohort)

	def test_get_or_create_takes_the_year_of_the_intake_when_grouped_by_year(self):
		group_by_academic_year()
		cohort = frappe.get_doc("Cohort", get_or_create_cohort(self.program, self.intake))
		self.assertEqual((cohort.intake, cohort.academic_year), (None, self.year))
		january = make_intake(self.year, "January 2027", "2027-01-04", "2027-01-29").name
		self.assertEqual(get_or_create_cohort(self.program, january), cohort.name)

	def test_get_or_create_works_for_users_who_cannot_create_cohorts(self):
		make_user("cohort-faculty@example.com", ["Faculty"])
		frappe.set_user("cohort-faculty@example.com")
		self.assertFalse(frappe.has_permission("Cohort", "create"))
		self.assertTrue(get_or_create_cohort(self.program, self.intake))

	# permissions

	def test_academics_user_maintains_cohorts(self):
		make_user("cohort-academics@example.com", ["Academics User"])
		frappe.set_user("cohort-academics@example.com")
		cohort = make_cohort(self.program, self.intake)
		cohort.status = "Completed"
		cohort.save()

	def test_student_may_only_read(self):
		cohort = make_cohort(self.program, self.intake).name
		make_user("cohort-student@example.com", ["Student"])

		frappe.set_user("cohort-student@example.com")
		self.assertTrue(frappe.has_permission("Cohort", "read", cohort))
		self.assertRaises(frappe.PermissionError, make_cohort, self.program, self.intake, cohort_name="Copy")


def group_by_academic_year():
	# the key is locked while cohorts exist; the test rolls back
	frappe.db.delete("Cohort")
	set_institution_profile(cohort_key="Academic Year")


def make_employee(first_name, company):
	return (
		frappe.get_doc(
			{
				"doctype": "Employee",
				"first_name": first_name,
				"last_name": "Cohort",
				"gender": frappe.get_all("Gender", pluck="name", limit=1)[0],
				"date_of_birth": "1985-04-12",
				"date_of_joining": "2020-01-06",
				"company": company,
				"status": "Active",
			}
		)
		.insert()
		.name
	)
