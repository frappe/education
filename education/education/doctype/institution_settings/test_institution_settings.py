# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	ProfileTestCase,
	make_institution_settings,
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
