# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_to_date, get_datetime

from education.education.doctype.student_applicant.notifications import (
	TEMPLATE_INTERVIEW,
	send_applicant_email,
)
from education.education.doctype.student_applicant.pipeline import (
	APPLIED,
	IN_REVIEW,
	INTERVIEW,
	UNDER_REVIEW,
)

STATUS_SCHEDULED = "Scheduled"
FULL_ACCESS_ROLES = {"Academics User", "Education Manager", "System Manager"}


class AdmissionInterview(Document):
	def validate(self):
		self.ends_on = add_to_date(get_datetime(self.scheduled_on), minutes=self.duration)
		self.validate_applicant()
		self.validate_panel()
		if self.status == STATUS_SCHEDULED:
			self.validate_room_free()
			self.validate_panel_free()

	def after_insert(self):
		applicant = frappe.get_doc("Student Applicant", self.student_applicant)
		if applicant.application_status in (APPLIED, UNDER_REVIEW):
			applicant.set_status(INTERVIEW)

	def on_update(self):
		if self.status == STATUS_SCHEDULED and self.has_value_changed("scheduled_on"):
			self.send_schedule_email()
		if self.result and self.has_value_changed("result"):
			self.log_result()

	def validate_applicant(self):
		if not self.is_new():
			return
		status = frappe.db.get_value("Student Applicant", self.student_applicant, "application_status")
		if status not in IN_REVIEW:
			frappe.throw(
				_("Interviews can only be scheduled for applications in review, not {0}.").format(
					frappe.bold(_(status))
				)
			)

	def validate_panel(self):
		seen = set()
		for row in self.interviewers:
			if row.faculty in seen:
				frappe.throw(
					_("Row {0}: Faculty {1} is added twice.").format(row.idx, frappe.bold(row.faculty))
				)
			seen.add(row.faculty)

	def validate_room_free(self):
		if not self.room:
			return
		clash = self.get_overlapping_interviews().where(
			frappe.qb.DocType("Admission Interview").room == self.room
		)
		names = clash.run(pluck=True)
		if names:
			frappe.throw(
				_("Room {0} is booked for Admission Interview {1} at this time.").format(
					frappe.bold(self.room), frappe.bold(names[0])
				)
			)

	def validate_panel_free(self):
		faculty = [row.faculty for row in self.interviewers]
		if not faculty:
			return
		interview = frappe.qb.DocType("Admission Interview")
		panel = frappe.qb.DocType("Admission Interview Panel")
		clash = (
			self.get_overlapping_interviews()
			.inner_join(panel)
			.on((panel.parent == interview.name) & (panel.parenttype == "Admission Interview"))
			.where(panel.faculty.isin(faculty))
			.select(panel.faculty)
			.run(as_dict=True)
		)
		if clash:
			frappe.throw(
				_("Faculty {0} has Admission Interview {1} at this time.").format(
					frappe.bold(clash[0].faculty), frappe.bold(clash[0].name)
				)
			)

	def get_overlapping_interviews(self):
		interview = frappe.qb.DocType("Admission Interview")
		return (
			frappe.qb.from_(interview)
			.select(interview.name)
			.where(interview.name != (self.name or ""))
			.where(interview.status == STATUS_SCHEDULED)
			.where(interview.scheduled_on < self.ends_on)
			.where(interview.ends_on > self.scheduled_on)
		)

	def send_schedule_email(self):
		applicant = frappe.get_doc("Student Applicant", self.student_applicant)
		room_name = frappe.db.get_value("Room", self.room, "room_name") if self.room else ""
		send_applicant_email(
			applicant,
			TEMPLATE_INTERVIEW,
			context={
				"interview_type": _(self.interview_type),
				"scheduled_on": frappe.format(self.scheduled_on, "Datetime"),
				"duration": self.duration,
				"room": room_name,
			},
		)

	def log_result(self):
		text = _("{0} {1}: result {2}").format(_(self.interview_type), self.name, _(self.result))
		if self.score:
			text += " " + _("(score {0})").format(frappe.format(self.score))
		frappe.get_doc("Student Applicant", self.student_applicant).add_comment("Info", text)


def is_panel_only_user(user):
	return user != "Administrator" and not FULL_ACCESS_ROLES & set(frappe.get_roles(user))


def get_permission_query_conditions(user=None):
	"""Faculty without admissions roles see only interviews where they are on the panel."""
	user = user or frappe.session.user
	if not is_panel_only_user(user):
		return ""
	return (
		"exists (select 1 from `tabAdmission Interview Panel` panel"
		" where panel.parent = `tabAdmission Interview`.name"
		" and panel.parenttype = 'Admission Interview'"
		f" and panel.user = {frappe.db.escape(user)})"
	)


def has_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if not is_panel_only_user(user):
		return True
	return any(row.user == user for row in doc.interviewers)
