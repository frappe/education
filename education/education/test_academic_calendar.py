# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

from education.education.academic_calendar import get_current_period, get_program_periods
from education.education.profile_testing import (
	OTHER_COMPANY,
	ProfileTestCase,
	make_academic_period,
	make_academic_year,
	make_program,
)


class TestAcademicCalendar(ProfileTestCase):
	def setUp(self):
		super().setUp()
		self.year = make_academic_year("2026/27").name
		self.semester_2 = make_academic_period(
			self.year, "Semester 2", "2027-01-11", "2027-05-07", sequence=2
		)
		self.semester_1 = make_academic_period(self.year, "Semester 1", "2026-09-07", "2026-12-18")
		self.module_1 = make_academic_period(
			self.year, "Module I", "2026-09-07", "2026-11-27", period_type="Module"
		)

	def test_program_uses_the_site_period_type(self):
		program = make_program().name
		self.assertEqual(get_current_period(program, "2026-10-01"), self.semester_1.name)
		self.assertEqual(
			get_program_periods(program, self.year), [self.semester_1.name, self.semester_2.name]
		)

	def test_program_uses_its_own_period_type(self):
		# a modular diploma on a semester site
		program = make_program("Diploma in Welding", period_type="Module").name
		self.assertEqual(get_current_period(program, "2026-10-01"), self.module_1.name)
		self.assertEqual(get_program_periods(program, self.year), [self.module_1.name])

	def test_no_period_between_periods(self):
		self.assertIsNone(get_current_period(make_program().name, "2026-12-28"))

	def test_periods_of_other_companies_are_ignored(self):
		other_year = make_academic_year("2026/27", OTHER_COMPANY).name
		make_academic_period(other_year, "Semester 1", "2026-09-01", "2026-12-11")
		program = make_program(company=OTHER_COMPANY).name
		self.assertIsNone(get_current_period(program, "2026-12-15"))
		self.assertEqual(get_program_periods(program, self.year), [])

	def test_latest_started_module_is_current(self):
		later = make_academic_period(
			self.year, "Module I (Oct)", "2026-10-05", "2026-12-18", period_type="Module", sequence=2
		)
		program = make_program("Diploma in Welding", period_type="Module").name
		self.assertEqual(get_current_period(program, "2026-10-12"), later.name)
