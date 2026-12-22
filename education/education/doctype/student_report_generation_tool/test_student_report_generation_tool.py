# Copyright (c) 2018, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt


import frappe
from frappe.tests.utils import FrappeTestCase

from education.education.doctype.student_report_generation_tool.student_report_generation_tool import (
	get_attendance_count,
)


class TestStudentReportGenerationTool(FrappeTestCase):
	def test_get_attendance_count_builds_valid_query(self):
		academic_year = frappe.get_doc(
			{
				"doctype": "Academic Year",
				"academic_year_name": "_Test Report Card AY",
				"company": frappe.get_all("Company", limit=1, pluck="name")[0],
				"year_start_date": "2023-04-01",
				"year_end_date": "2024-03-31",
			}
		).insert(ignore_permissions=True)

		attendance = get_attendance_count("_Test Report Card Student", academic_year.name)

		self.assertEqual(attendance.total, 0)
