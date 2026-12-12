# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	ProfileTestCase,
	make_academic_period,
	make_academic_year,
	make_intake,
	make_user,
)

# The tests make their own records; the Company test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company"]


class TestAcademicYear(ProfileTestCase):
	def test_named_per_company_with_a_shared_title(self):
		first = make_academic_year("2026/27", COMPANY)
		second = make_academic_year("2026/27", OTHER_COMPANY)
		self.assertEqual(first.name, "2026/27 - _TC")
		self.assertEqual(second.name, "2026/27 - _TC1")
		self.assertEqual(first.academic_year_name, second.academic_year_name)

	def test_company_comes_from_the_user_default(self):
		make_user("year-default@example.com", ["Education Manager"])
		frappe.defaults.set_user_default("company", OTHER_COMPANY, "year-default@example.com")

		frappe.set_user("year-default@example.com")
		self.assertEqual(make_academic_year(company=None).company, OTHER_COMPANY)

	def test_company_comes_from_the_only_permitted_company(self):
		make_user("year-only@example.com", ["Education Manager"], company=OTHER_COMPANY)

		frappe.set_user("year-only@example.com")
		self.assertEqual(make_academic_year(company=None).company, OTHER_COMPANY)

	def test_company_cannot_change(self):
		year = make_academic_year()
		year.company = OTHER_COMPANY
		self.assertRaises(frappe.CannotChangeConstantError, year.save)

	def test_end_cannot_be_before_start(self):
		self.assertRaises(
			frappe.ValidationError, make_academic_year, start_date="2027-08-31", end_date="2026-09-01"
		)

	def test_years_may_overlap(self):
		# a January year next to a September one, for programs on different calendars
		make_academic_year("Calendar Test 2026/27")
		make_academic_year("Calendar Test 2027", start_date="2027-01-01", end_date="2027-12-31")

	def test_new_dates_must_hold_its_periods_and_intakes(self):
		year = make_academic_year()
		make_academic_period(year.name, "Semester 2", "2027-01-11", "2027-05-07")
		year.end_date = "2026-12-31"
		self.assertRaises(frappe.ValidationError, year.save)

		year.reload()
		make_intake(year.name, "January 2027", "2027-01-04", "2027-01-15")
		frappe.db.delete("Academic Period", {"academic_year": year.name})
		year.end_date = "2026-12-31"
		self.assertRaises(frappe.ValidationError, year.save)

	def test_year_with_periods_cannot_be_deleted(self):
		year = make_academic_year()
		make_academic_period(year.name, "Semester 1", "2026-09-07", "2026-12-18")
		self.assertRaises(frappe.LinkExistsError, year.delete)

	def test_only_managers_maintain_years(self):
		make_user("year-reader@example.com", ["Academics User"])
		frappe.set_user("year-reader@example.com")
		self.assertRaises(frappe.PermissionError, make_academic_year)
