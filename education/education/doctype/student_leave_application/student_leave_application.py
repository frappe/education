# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt


from datetime import timedelta

import frappe
from erpnext.setup.doctype.holiday_list.holiday_list import is_holiday
from frappe import _
from frappe.model.document import Document
from frappe.utils import date_diff, flt, formatdate, get_link_to_form, getdate

from education.education.doctype.student_attendance.student_attendance import (
	get_holiday_list,
)


class StudentLeaveApplication(Document):
	def validate(self):
		self.validate_holiday_list()
		self.validate_mandatory()
		self.validate_duplicate()
		self.validate_from_to_dates("from_date", "to_date")
		self.validate_subject_schedule()

	def on_submit(self):
		self.update_attendance()

	def on_cancel(self):
		self.cancel_attendance()

	@property
	def attendance_status(self):
		return "Present" if self.mark_as_present else "Leave"

	def validate_mandatory(self):
		fieldname = "subject_schedule" if is_for_subject_schedule(self) else "student_batch"
		if not self.get(fieldname):
			frappe.throw(
				_("{0} is mandatory").format(frappe.bold(_(self.meta.get_label(fieldname)))),
				title=_("Mandatory Fields"),
			)

	def validate_duplicate(self):
		overlapping_applications = frappe.get_all(
			"Student Leave Application",
			filters={
				"name": ("!=", self.name),
				"student": self.student,
				"from_date": ("<=", self.to_date),
				"to_date": (">=", self.from_date),
				"docstatus": ("<", 2),
			},
			fields=[
				"name",
				"attendance_based_on",
				"student_batch",
				"subject_schedule",
				"from_date",
				"to_date",
			],
		)

		for application in overlapping_applications:
			if not self.covers_same_classes(application):
				continue

			link = get_link_to_form("Student Leave Application", application.name)
			frappe.throw(
				_("Leave application {0} already exists against the student {1}").format(
					link, frappe.bold(self.student)
				),
				title=_("Duplicate Entry"),
			)

	def covers_same_classes(self, application):
		"""A leave for a batch covers its classes in the leave period, a leave for a class only that class."""
		if is_for_subject_schedule(self) and is_for_subject_schedule(application):
			return self.subject_schedule == application.subject_schedule

		if not is_for_subject_schedule(self) and not is_for_subject_schedule(application):
			return self.student_batch == application.student_batch

		class_leave, batch_leave = (
			(self, application) if is_for_subject_schedule(self) else (application, self)
		)
		return frappe.db.exists(
			"Subject Schedule",
			{
				"name": class_leave.subject_schedule,
				"student_batch": batch_leave.student_batch,
				"schedule_date": ("between", [batch_leave.from_date, batch_leave.to_date]),
			},
		)

	def validate_subject_schedule(self):
		if not is_for_subject_schedule(self):
			return

		schedule_date = self.get_schedule_date()
		if not getdate(self.from_date) <= schedule_date <= getdate(self.to_date):
			frappe.throw(
				_("Subject Schedule {0} is on {1}, which is outside the leave period").format(
					get_link_to_form("Subject Schedule", self.subject_schedule),
					frappe.bold(formatdate(schedule_date)),
				)
			)

	def get_schedule_date(self):
		return getdate(frappe.db.get_value("Subject Schedule", self.subject_schedule, "schedule_date"))

	def validate_holiday_list(self):
		holiday_list = get_holiday_list()
		self.total_leave_days = get_number_of_leave_days(self.from_date, self.to_date, holiday_list)

	def update_attendance(self):
		if is_for_subject_schedule(self):
			# a class takes place on a single day
			dates = [self.get_schedule_date()]
		else:
			dates = daterange(getdate(self.from_date), getdate(self.to_date))

		holiday_list = get_holiday_list()

		for date in dates:
			if is_holiday(holiday_list, date):
				continue

			attendance_records = self.get_attendance_records(date)
			for attendance in attendance_records:
				# keep the marked status, it is restored if the leave is cancelled
				frappe.db.set_value(
					"Student Attendance",
					attendance.name,
					{
						"status": self.attendance_status,
						"status_before_leave": attendance.status,
						"leave_application": self.name,
					},
				)

			if not attendance_records:
				self.create_attendance(date)

	def get_attendance_records(self, date):
		"""Return the attendance already marked for the class, or for the batch and all its classes that day."""
		filters = {"student": self.student, "docstatus": ("!=", 2)}
		if is_for_subject_schedule(self):
			filters["subject_schedule"] = self.subject_schedule
		else:
			filters.update({"student_batch": self.student_batch, "date": date})

		return frappe.get_all("Student Attendance", filters=filters, fields=["name", "status"])

	def create_attendance(self, date):
		doc = frappe.new_doc("Student Attendance")
		doc.student = self.student
		doc.student_name = self.student_name
		doc.date = date
		doc.leave_application = self.name
		doc.status = self.attendance_status
		if is_for_subject_schedule(self):
			doc.subject_schedule = self.subject_schedule
		else:
			doc.student_batch = self.student_batch
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		doc.submit()

	def cancel_attendance(self):
		attendance_records = frappe.get_all(
			"Student Attendance",
			filters={"leave_application": self.name, "docstatus": ("<", 2)},
			fields=["name", "status", "status_before_leave"],
		)

		for attendance in attendance_records:
			changed_after_leave = attendance.status != self.attendance_status
			if not (attendance.status_before_leave or changed_after_leave):
				# the record exists only because of this leave
				frappe.db.set_value("Student Attendance", attendance.name, "docstatus", 2)
				continue

			frappe.db.set_value(
				"Student Attendance",
				attendance.name,
				{
					"status": attendance.status if changed_after_leave else attendance.status_before_leave,
					"status_before_leave": None,
					"leave_application": None,
				},
			)


def is_for_subject_schedule(leave_application):
	return leave_application.attendance_based_on == "Subject Schedule"


def daterange(start_date, end_date):
	for n in range(int((end_date - start_date).days) + 1):
		yield start_date + timedelta(n)


def get_number_of_leave_days(from_date, to_date, holiday_list):
	number_of_days = date_diff(to_date, from_date) + 1

	holidays = frappe.db.sql(
		"""
		SELECT
			COUNT(DISTINCT holiday_date)
		FROM `tabHoliday` h1,`tabHoliday List` h2
		WHERE
			h1.parent = h2.name and
			h1.holiday_date between %s and %s and
			h2.name = %s""",
		(from_date, to_date, holiday_list),
	)[0][0]

	number_of_days = flt(number_of_days) - flt(holidays)

	return number_of_days


@frappe.whitelist()
def get_student_batches(student: str):
	"""Return the batches the student is enrolled in."""
	return frappe.db.get_all(
		"Course Enrollment",
		pluck="student_batch",
		filters={"student": student, "docstatus": 1, "student_batch": ("is", "set")},
		distinct=True,
	)
