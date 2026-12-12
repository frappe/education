# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.profile_testing import (
	OTHER_COMPANY,
	ProfileTestCase,
	forget_institution_profile,
	make_academic_period,
	make_academic_year,
)

# The tests make their own records; the Company test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company"]


class TestAcademicPeriod(ProfileTestCase):
	def setUp(self):
		super().setUp()
		self.year = make_academic_year("2026/27")

	def test_named_after_its_year_and_company(self):
		period = make_academic_period(self.year.name, "Semester 1", "2026-09-07", "2026-12-18")
		self.assertEqual(period.name, "2026/27 Semester 1 - _TC")
		self.assertEqual(period.academic_period_name, "Semester 1")

	def test_company_comes_from_the_year(self):
		year = make_academic_year("2026/27", OTHER_COMPANY)
		period = make_academic_period(year.name, "Semester 1", "2026-09-07", "2026-12-18")
		self.assertEqual(period.company, OTHER_COMPANY)

	def test_end_cannot_be_before_start(self):
		self.assertRaises(
			frappe.ValidationError,
			make_academic_period,
			self.year.name,
			"Semester 1",
			"2026-12-18",
			"2026-09-07",
		)

	def test_start_must_fall_within_the_year(self):
		self.assertRaises(
			frappe.ValidationError,
			make_academic_period,
			self.year.name,
			"Semester 0",
			"2026-08-03",
			"2026-12-18",
		)

	def test_end_may_pass_the_end_of_the_year(self):
		period = make_academic_period(
			self.year.name, "Module IV", "2027-07-05", "2027-10-29", period_type="Module"
		)
		self.assertEqual(str(period.end_date), "2027-10-29")

	def test_sequence_is_unique_per_type_within_the_year(self):
		make_academic_period(self.year.name, "Semester 1", "2026-09-07", "2026-12-18")
		self.assertRaises(
			frappe.ValidationError,
			make_academic_period,
			self.year.name,
			"Semester 2",
			"2027-01-11",
			"2027-05-07",
		)
		# a module may reuse the number
		make_academic_period(self.year.name, "Module I", "2026-09-07", "2026-11-27", period_type="Module")

	def test_periods_of_one_type_cannot_overlap(self):
		make_academic_period(self.year.name, "Semester 1", "2026-09-07", "2026-12-18")
		self.assertRaises(
			frappe.ValidationError,
			make_academic_period,
			self.year.name,
			"Semester 2",
			"2026-12-14",
			"2027-05-07",
			sequence=2,
		)

	def test_periods_of_different_types_may_overlap(self):
		make_academic_period(self.year.name, "Semester 1", "2026-09-07", "2026-12-18")
		make_academic_period(self.year.name, "Term 1", "2026-09-07", "2026-12-04", period_type="Term")

	def test_overlap_is_checked_per_company(self):
		make_academic_period(self.year.name, "Semester 1", "2026-09-07", "2026-12-18")
		other_year = make_academic_year("2026/27", OTHER_COMPANY)
		make_academic_period(other_year.name, "Semester 1", "2026-09-07", "2026-12-18")

	def test_modules_may_overlap(self):
		# continuous intakes run modules side by side
		make_academic_period(self.year.name, "Module I", "2026-09-07", "2026-11-27", period_type="Module")
		make_academic_period(
			self.year.name, "Module I (Nov)", "2026-11-02", "2027-01-29", period_type="Module", sequence=2
		)

	def test_period_type_comes_from_the_profile(self):
		period = make_academic_period(
			self.year.name, "Semester 1", "2026-09-07", "2026-12-18", period_type=None
		)
		self.assertEqual(period.period_type, "Semester")

	def test_period_type_is_required_without_a_profile(self):
		forget_institution_profile()
		self.assertRaises(
			frappe.MandatoryError,
			make_academic_period,
			self.year.name,
			"Semester 1",
			"2026-09-07",
			"2026-12-18",
			period_type=None,
		)

	def test_year_cannot_change(self):
		period = make_academic_period(self.year.name, "Semester 1", "2026-09-07", "2026-12-18")
		period.academic_year = make_academic_year("Calendar Test 2026/27b").name
		self.assertRaises(frappe.CannotChangeConstantError, period.save)
