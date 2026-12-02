# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_to_date, cint, get_datetime

from education.education.utils import is_admissions_staff

CLOSED_APPLICATION_STATUSES = ("Admitted", "Rejected", "Declined", "Withdrawn")


class AdmissionInterview(Document):
	"""An interview, entrance test or assessment of an applicant, with its result."""

	def validate(self):
		self.validate_applicant()
		self.validate_interviewers()
		self.set_end_time()
		if self.status == "Cancelled":
			frappe.throw(_("Cancel the interview document to mark it Cancelled."))

	def after_insert(self):
		self.move_applicant_to_interview()

	def before_submit(self):
		if self.status not in ("Completed", "No Show"):
			frappe.throw(_("Set the status to Completed or No Show before submitting."))
		if self.status == "Completed" and not self.result:
			frappe.throw(_("Result is required for a completed interview."))

	def on_submit(self):
		applicant = frappe.get_doc("Student Applicant", self.student_applicant)
		if self.status == "No Show":
			text = _("{0} {1}: the applicant did not attend.").format(_(self.interview_type), self.name)
		else:
			text = _("{0} {1}: result {2}.").format(_(self.interview_type), self.name, _(self.result))
			if self.score:
				text += " " + _("Score: {0}.").format(self.score)
		applicant.add_comment("Info", text)

	def on_cancel(self):
		self.db_set("status", "Cancelled")

	def validate_applicant(self):
		status = frappe.db.get_value("Student Applicant", self.student_applicant, "application_status")
		if self.is_new() and status in (*CLOSED_APPLICATION_STATUSES, "Draft"):
			frappe.throw(
				_("Cannot schedule an interview for an application with status {0}.").format(
					frappe.bold(_(status))
				)
			)

	def validate_interviewers(self):
		seen = set()
		for row in self.interviewers:
			if row.faculty in seen:
				frappe.throw(_("Row {0}: {1} is on the panel twice.").format(row.idx, row.faculty_name))
			seen.add(row.faculty)

	def set_end_time(self):
		self.ends_on = (
			add_to_date(get_datetime(self.scheduled_on), minutes=cint(self.duration) or 30)
			if self.scheduled_on
			else None
		)

	def move_applicant_to_interview(self):
		applicant = frappe.get_doc("Student Applicant", self.student_applicant)
		if applicant.application_status in ("Applied", "Under Review", "Waitlisted"):
			applicant.set_status("Interview")


def is_panel_restricted(user):
	"""Faculty who are not admissions staff only see interviews they sit on."""
	return not is_admissions_staff(user) and "Faculty" in frappe.get_roles(user)


def get_permission_query_conditions(user=None):
	user = user or frappe.session.user
	if not is_panel_restricted(user):
		return ""

	return (
		"exists (select 1 from `tabAdmission Interview Panel` panel"
		" where panel.parent = `tabAdmission Interview`.name"
		" and panel.parenttype = 'Admission Interview'"
		f" and panel.user = {frappe.db.escape(user)})"
	)


def has_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	if not is_panel_restricted(user):
		return True
	return any(row.user == user for row in doc.interviewers)
