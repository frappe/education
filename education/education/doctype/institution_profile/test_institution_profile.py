# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.doctype.institution_profile.institution_profile import (
	is_institution_type_locked,
)
from education.education.profile import get_institution_type
from education.education.profile_testing import (
	ProfileTestCase,
	forget_institution_profile,
	make_academic_year,
	make_cohort,
	make_intake,
	make_program,
	make_program_curriculum,
	set_institution_profile,
)

IGNORE_TEST_RECORD_DEPENDENCIES = ["Company"]


class TestInstitutionProfile(ProfileTestCase):
	def test_type_can_change_while_no_academic_records_exist(self):
		frappe.db.delete("Program")
		self.assertFalse(is_institution_type_locked())

		profile = set_institution_profile(institution_type="TVET")
		self.assertEqual(profile.institution_type, "TVET")

	def test_type_is_locked_once_a_program_exists(self):
		make_program()
		self.assertTrue(is_institution_type_locked())

		profile = frappe.get_doc("Institution Profile")
		profile.institution_type = "TVET" if profile.institution_type != "TVET" else "K-12"
		self.assertRaises(frappe.ValidationError, profile.save)

	def test_first_save_may_pick_any_type_when_records_exist(self):
		# an unsaved profile loads with the first option; that is not a saved type
		forget_institution_profile()
		make_program()
		self.assertIsNone(get_institution_type())

		profile = frappe.get_doc("Institution Profile")
		profile.run_method("onload")
		self.assertFalse(profile.get_onload().institution_type_locked)

		profile.update(
			{
				"institution_type": "TVET",
				"assessment_engine": "Competent-NYC",
				"billing_basis": "Per unit / module",
			}
		)
		profile.save()
		self.assertEqual(get_institution_type(), "TVET")

	def test_onload_reports_the_lock(self):
		make_program()
		profile = frappe.get_doc("Institution Profile")
		profile.run_method("onload")
		self.assertTrue(profile.get_onload().institution_type_locked)

	def test_other_settings_can_change_while_the_type_is_locked(self):
		make_program()
		profile = set_institution_profile(period_type="Trimester")
		self.assertEqual(profile.period_type, "Trimester")

	def test_unknown_engine_is_rejected(self):
		self.assertRaises(frappe.ValidationError, set_institution_profile, assessment_engine="Astrology")
		self.assertRaises(frappe.ValidationError, set_institution_profile, billing_basis="Per smile")

	def test_engine_registered_by_another_app_is_accepted(self):
		engines = {setting: list(names) for setting, names in frappe.get_hooks("education_engines").items()}
		engines["assessment_engine"].append("Kenya CBC Rubric")
		with self.patch_hooks({"education_engines": engines}):
			profile = set_institution_profile(assessment_engine="Kenya CBC Rubric")
		self.assertEqual(profile.assessment_engine, "Kenya CBC Rubric")

	def test_onload_lists_the_registered_engines(self):
		profile = frappe.get_doc("Institution Profile")
		profile.run_method("onload")
		options = profile.get_onload().engine_options
		self.assertIn("Competent-NYC", options["assessment_engine"])
		self.assertIn("Per faculty session", options["billing_basis"])

	def test_cohort_key_can_change_while_no_cohorts_exist(self):
		frappe.db.delete("Cohort")
		profile = set_institution_profile(cohort_key="Academic Year")
		self.assertEqual(profile.cohort_key, "Academic Year")

	def test_cohort_key_is_locked_once_a_cohort_exists(self):
		make_test_cohort()
		self.assertRaisesRegex(
			frappe.ValidationError,
			"because cohorts exist",
			set_institution_profile,
			cohort_key="Academic Year",
		)

		profile = frappe.get_doc("Institution Profile")
		profile.run_method("onload")
		self.assertTrue(profile.get_onload().cohort_key_locked)

	def test_cohort_separation_can_change_once_cohorts_exist(self):
		make_test_cohort()
		profile = set_institution_profile(separate_cohorts_by_campus=1)
		self.assertTrue(profile.separate_cohorts_by_campus)


def make_test_cohort():
	program = make_program().name
	make_program_curriculum(program)
	intake = make_intake(make_academic_year().name).name
	return make_cohort(program, intake)
