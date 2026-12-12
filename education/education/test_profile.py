# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.profile import SITE_KEYS, get_profile, get_profile_for_client
from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	SITE_VALUES,
	ProfileTestCase,
	forget_institution_profile,
	make_institution_settings,
	make_program,
	make_user,
	set_institution_profile,
)


class TestGetProfile(ProfileTestCase):
	def test_site_rules(self):
		profile = get_profile()
		self.assertEqual({key: profile[key] for key in SITE_KEYS}, without_type(SITE_VALUES))
		self.assertNotIn("institution_type", profile)

	def test_no_site_rules_until_the_profile_is_saved(self):
		forget_institution_profile()
		profile = get_profile()
		self.assertEqual({key: profile[key] for key in SITE_KEYS}, dict.fromkeys(SITE_KEYS))

	def test_overrides_apply_before_the_profile_is_saved(self):
		forget_institution_profile()
		make_institution_settings(registration_mode="Staff")
		program = make_program(assessment_engine="Marks")

		profile = get_profile(program.name)
		self.assertEqual((profile.registration_mode, profile.assessment_engine), ("Staff", "Marks"))
		self.assertIsNone(profile.period_type)

	def test_company_overrides_the_site(self):
		make_institution_settings(registration_mode="Staff")
		profile = get_profile(company=COMPANY)
		self.assertEqual(profile.registration_mode, "Staff")
		self.assertEqual(profile.attendance_mode, SITE_VALUES["attendance_mode"])
		self.assertEqual(get_profile(company=OTHER_COMPANY).registration_mode, "Self-registration")

	def test_company_without_settings_uses_the_site(self):
		profile = get_profile(company=COMPANY)
		self.assertEqual(profile.registration_mode, SITE_VALUES["registration_mode"])
		self.assertEqual(profile.company, COMPANY)

	def test_program_overrides_company_and_site(self):
		make_institution_settings(registration_mode="Staff", attendance_mode="Daily register")
		program = make_program(registration_mode="Automatic", assessment_engine="Competent-NYC")

		profile = get_profile(program.name)
		self.assertEqual(profile.registration_mode, "Automatic")  # Program
		# Program, with an engine of another institution type
		self.assertEqual(profile.assessment_engine, "Competent-NYC")
		self.assertEqual(profile.attendance_mode, "Daily register")  # Company
		self.assertEqual(profile.period_type, "Semester")  # site
		self.assertEqual((profile.company, profile.program), (COMPANY, program.name))

	def test_exam_eligibility_from_the_company(self):
		make_institution_settings(
			override_exam_eligibility=1, exam_min_attendance=0, exam_requires_fee_clearance=0
		)
		profile = get_profile(company=COMPANY)
		self.assertEqual((profile.exam_min_attendance, profile.exam_requires_fee_clearance), (0, 0))

	def test_saving_a_layer_clears_the_cache(self):
		program = make_program()
		self.assertEqual(get_profile(program.name).registration_mode, "Self-registration")

		set_institution_profile(registration_mode="Staff")
		self.assertEqual(get_profile(program.name).registration_mode, "Staff")

		settings = make_institution_settings(registration_mode="Automatic")
		self.assertEqual(get_profile(program.name).registration_mode, "Automatic")

		settings.registration_mode = ""
		settings.save()
		program.registration_mode = "Self-registration"
		program.save()
		self.assertEqual(get_profile(program.name).registration_mode, "Self-registration")

	def test_result_is_a_copy(self):
		get_profile().period_type = "Rolling"
		self.assertEqual(get_profile().period_type, "Semester")

	def test_program_of_another_company_is_rejected(self):
		program = make_program()
		self.assertEqual(get_profile(program.name, COMPANY).program, program.name)
		self.assertRaises(frappe.ValidationError, get_profile, program.name, OTHER_COMPANY)

	def test_client_needs_read_permission_on_the_program(self):
		program = make_program(company=OTHER_COMPANY)
		make_user("profile-client@example.com", ["Academics User"], company=COMPANY)

		frappe.set_user("profile-client@example.com")
		self.assertEqual(get_profile_for_client()["period_type"], "Semester")
		self.assertRaises(frappe.PermissionError, get_profile_for_client, program.name)

	def test_client_needs_permission_on_the_company(self):
		make_user("profile-company@example.com", ["Academics User"], company=COMPANY)

		frappe.set_user("profile-company@example.com")
		self.assertEqual(get_profile_for_client(company=COMPANY)["company"], COMPANY)
		self.assertRaises(frappe.PermissionError, get_profile_for_client, company=OTHER_COMPANY)


def without_type(values):
	return {key: value for key, value in values.items() if key != "institution_type"}
