# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	ProfileTestCase,
	make_academic_year,
	make_intake,
)

# The tests make their own records; the Company test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company"]


class TestIntake(ProfileTestCase):
	def setUp(self):
		super().setUp()
		self.year = make_academic_year("2026/27")

	def test_named_per_company_with_a_shared_title(self):
		first = make_intake(self.year.name, "September 2026")
		second = make_intake(make_academic_year("2026/27", OTHER_COMPANY).name, "September 2026")
		self.assertEqual(first.name, "September 2026 - _TC")
		self.assertEqual(second.name, "September 2026 - _TC1")
		self.assertEqual(first.intake_name, second.intake_name)

	def test_company_comes_from_the_year(self):
		self.assertEqual(make_intake(self.year.name).company, COMPANY)

	def test_end_cannot_be_before_start(self):
		self.assertRaises(
			frappe.ValidationError, make_intake, self.year.name, "September 2026", "2026-09-30", "2026-09-01"
		)

	def test_start_must_fall_within_the_year(self):
		self.assertRaises(
			frappe.ValidationError, make_intake, self.year.name, "August 2026", "2026-08-03", "2026-09-04"
		)

	def test_end_may_pass_the_end_of_the_year(self):
		# a late intake that keeps admitting into the next year
		intake = make_intake(self.year.name, "August 2027", "2027-08-02", "2027-09-10")
		self.assertEqual(str(intake.end_date), "2027-09-10")

	def test_year_of_another_company_is_rejected(self):
		intake = make_intake(self.year.name)
		intake.academic_year = make_academic_year("2026/27", OTHER_COMPANY).name
		self.assertRaises(frappe.CannotChangeConstantError, intake.save)
