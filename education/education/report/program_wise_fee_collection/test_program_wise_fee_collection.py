# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from education.education.report.program_wise_fee_collection.program_wise_fee_collection import execute
from education.education.test_utils import create_fee_category

COMPANY = "_Test Company"
PROGRAM = "_Test Fee Collection Program"


def make(doctype, submit=False, **values):
	doc = frappe.get_doc({"doctype": doctype, "company": COMPANY, **values})
	doc.insert(ignore_mandatory=True)
	if submit:
		doc.submit()
	return doc


def make_fee_plan_invoice(fee):
	"""Enroll a student in a course with a Fee Term, which creates the Fee Plan and its invoice of today."""
	fee_category = create_fee_category("_Test Fee Collection Fee")
	fee_term = make(
		"Fee Term",
		fee_term_name="_Test Fee Collection Term",
		term_type="Duration Based Fees",
		bill_every="Month",
		invoice_cycles=1,
		fees_start_date=nowdate(),
		fee_components=[{"fees_category": fee_category.name, "value": 100}],
	)
	make("Program", program_name=PROGRAM)
	course = make("Course", course_name="_Test Fee Collection Course", program=PROGRAM)
	academic_year = make(
		"Academic Year",
		academic_year_name="_Test Fee Collection Year",
		year_start_date=nowdate(),
		year_end_date=add_days(nowdate(), 300),
	)
	register = make(
		"Admission Register",
		submit=True,
		name="_Test Fee Collection Register",
		academic_year=academic_year.name,
		admission_based_on="Course",
		course=course.name,
		course_fee_amount=fee,
		start_date=nowdate(),
		end_date=nowdate(),
		max_number_of_admissions=10,
		minimum_age=1,
	)
	register.db_set("status", "Admission Open")
	student = make("Student", first_name="Fee Collection", email_address="fee.collection@example.com")
	enrollment = make(
		"Course Enrollment",
		submit=True,
		admission_register=register.name,
		student=student.name,
		course=course.name,
		enrollment_date=nowdate(),
		fee_term=fee_term.name,
	)
	return frappe.get_doc("Sales Invoice", {"fee_plan": enrollment.fee_plan})


class TestProgramWiseFeeCollection(IntegrationTestCase):
	def get_grand_total(self, from_date, to_date):
		data = execute(frappe._dict(from_date=from_date, to_date=to_date))[1]
		return sum(row.grand_total for row in data if row.program == PROGRAM)

	def test_invoices_of_fee_plans_and_of_the_last_day(self):
		today = nowdate()
		invoice = make_fee_plan_invoice(fee=1000)
		self.assertEqual(self.get_grand_total(today, add_days(today, 1)), 1000)

		fee_schedule = make("Fee Schedule", program=PROGRAM)
		invoice = frappe.copy_doc(invoice)
		invoice.update({"fee_plan": None, "fee_schedule": fee_schedule.name})
		invoice.submit()
		self.assertEqual(self.get_grand_total(today, add_days(today, 1)), 2000)

		self.assertEqual(self.get_grand_total(today, today), 2000)
		self.assertEqual(self.get_grand_total(add_days(today, -1), add_days(today, -1)), 0)
