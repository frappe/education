# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	ProfileTestCase,
	make_program,
	make_user,
)

# The tests make their own records; the test records of these links pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company", "Department", "Area of Study"]


class TestProgram(ProfileTestCase):
	def test_named_per_company(self):
		first = make_program("BSc Computer Science", COMPANY)
		second = make_program("BSc Computer Science", OTHER_COMPANY)
		self.assertEqual(first.name, "BSc Computer Science - _TC")
		self.assertEqual(second.name, "BSc Computer Science - _TC1")

	def test_qualification_level_is_required(self):
		self.assertRaises(frappe.MandatoryError, make_program, qualification_level=None)

	def test_company_comes_from_the_user_default(self):
		make_user("program-default@example.com", ["Academics User"])
		# stored under "company", as ERPNext session defaults do
		frappe.defaults.set_user_default("company", OTHER_COMPANY, "program-default@example.com")

		frappe.set_user("program-default@example.com")
		program = make_program(company=None)
		self.assertEqual(program.company, OTHER_COMPANY)

	def test_company_comes_from_the_only_permitted_company(self):
		make_user("program-only@example.com", ["Academics User"], company=OTHER_COMPANY)

		frappe.set_user("program-only@example.com")
		program = make_program(company=None)
		self.assertEqual(program.company, OTHER_COMPANY)

	def test_company_cannot_change(self):
		program = make_program()
		program.company = OTHER_COMPANY
		self.assertRaises(frappe.CannotChangeConstantError, program.save)

	def test_linked_records_must_share_the_company(self):
		department = frappe.get_doc(
			{"doctype": "Department", "department_name": "Profile Test Physics", "company": OTHER_COMPANY}
		).insert()
		self.assertRaises(frappe.ValidationError, make_program, department=department.name)

	def test_engines_of_other_types_are_accepted(self):
		# a competency-based diploma on a university site
		program = make_program(assessment_engine="Competent-NYC", billing_basis="Per unit / module")
		self.assertEqual(
			program.get_overrides(),
			{"assessment_engine": "Competent-NYC", "billing_basis": "Per unit / module"},
		)

	def test_unknown_engine_is_rejected(self):
		self.assertRaises(frappe.ValidationError, make_program, assessment_engine="Astrology")
