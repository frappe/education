# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.profile_testing import COMPANY, OTHER_COMPANY, ProfileTestCase, make_unit, make_user
from education.education.test_company import SHARED_DEPARTMENT, make_department

# The tests make their own records; these test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company", "Department"]


class TestUnit(ProfileTestCase):
	def test_named_per_company(self):
		self.assertEqual(make_unit(company=COMPANY).name, "CSC 201 - _TC")
		self.assertEqual(make_unit(company=OTHER_COMPANY).name, "CSC 201 - _TC1")

	def test_code_is_used_once_per_company(self):
		make_unit()
		self.assertRaises(frappe.DuplicateEntryError, make_unit)

	def test_company_comes_from_the_user_default(self):
		make_user("unit-default@example.com", ["Academics User"])
		frappe.defaults.set_user_default("company", OTHER_COMPANY, "unit-default@example.com")

		frappe.set_user("unit-default@example.com")
		self.assertEqual(make_unit(company=None).company, OTHER_COMPANY)

	def test_department_must_share_the_company(self):
		self.assertEqual(make_unit(department=make_department(COMPANY)).company, COMPANY)
		self.assertEqual(make_unit("CSC 202", department=SHARED_DEPARTMENT).department, SHARED_DEPARTMENT)
		self.assertRaisesRegex(
			frappe.ValidationError,
			"not to Company",
			make_unit,
			"CSC 203",
			department=make_department(OTHER_COMPANY),
		)

	def test_company_never_changes(self):
		unit = make_unit()
		unit.company = OTHER_COMPANY
		self.assertRaises(frappe.CannotChangeConstantError, unit.save)

	def test_credits_and_hours_cannot_be_negative(self):
		for fieldname in ("credits", "contact_hours", "notional_hours"):
			with self.subTest(fieldname=fieldname):
				self.assertRaises(frappe.ValidationError, make_unit, f"NEG {fieldname}", **{fieldname: -1})
