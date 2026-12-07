# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Admission pipeline: statuses, allowed transitions and status side effects."""

import frappe
from frappe import _
from frappe.utils import today

DRAFT = "Draft"
APPLIED = "Applied"
UNDER_REVIEW = "Under Review"
INTERVIEW = "Interview"
WAITLISTED = "Waitlisted"
OFFERED = "Offered"
APPROVED = "Approved"
ADMITTED = "Admitted"
REJECTED = "Rejected"
DECLINED = "Declined"
WITHDRAWN = "Withdrawn"

IN_REVIEW = {APPLIED, UNDER_REVIEW, INTERVIEW, WAITLISTED}

STATUS_TRANSITIONS = {
	DRAFT: {APPLIED, WITHDRAWN},
	# decisions come after review starts
	APPLIED: {UNDER_REVIEW, INTERVIEW, WITHDRAWN},
	UNDER_REVIEW: {INTERVIEW, WAITLISTED, OFFERED, APPROVED, REJECTED, WITHDRAWN},
	INTERVIEW: {UNDER_REVIEW, WAITLISTED, OFFERED, APPROVED, REJECTED, WITHDRAWN},
	WAITLISTED: {UNDER_REVIEW, INTERVIEW, OFFERED, APPROVED, REJECTED, WITHDRAWN},
	OFFERED: {APPROVED, DECLINED, REJECTED, WITHDRAWN},
	APPROVED: {ADMITTED, REJECTED, WITHDRAWN},
	ADMITTED: {APPROVED},
	REJECTED: {UNDER_REVIEW},
	DECLINED: {UNDER_REVIEW},
	WITHDRAWN: set(),
}

# Statuses without side effects. Staff can set these directly, such as by Kanban drag.
MANUAL_STATUSES = {UNDER_REVIEW, INTERVIEW, WAITLISTED, REJECTED}

# Applicants in these statuses hold a place in the register and in their batch.
SEAT_HOLDING_STATUSES = (OFFERED, APPROVED, ADMITTED)
SEAT_RELEASING_STATUSES = (DECLINED, WITHDRAWN, REJECTED)
NEW_APPLICATION_STATUSES = (DRAFT, APPLIED)


class ApplicantPipeline:
	"""Status handling for Student Applicant."""

	def set_status(self, status, reason=None):
		"""Change status through an action. The caller checks permissions."""
		self.flags.status_action = True
		self.application_status = status
		self.status_reason = reason
		self.save(ignore_permissions=True)

	def validate_status_change(self):
		if self.is_new():
			self.validate_new_status()
			return

		old_status = self.get_doc_before_save().application_status
		new_status = self.application_status
		if old_status == new_status:
			return

		if new_status not in STATUS_TRANSITIONS.get(old_status, set()):
			frappe.throw(
				_("Cannot change the status from {0} to {1}.").format(
					frappe.bold(_(old_status)), frappe.bold(_(new_status))
				)
			)

		if new_status not in MANUAL_STATUSES and not self.flags.status_action:
			frappe.throw(
				_("Use the actions on the Student Applicant to set the status to {0}.").format(
					frappe.bold(_(new_status))
				)
			)

		if old_status == APPROVED and new_status == REJECTED:
			self.validate_not_enrolled()

	def validate_new_status(self):
		if not self.application_status:
			self.application_status = DRAFT
		if self.application_status in NEW_APPLICATION_STATUSES or frappe.flags.in_import:
			return
		frappe.throw(_("A new Student Applicant must have the status Draft or Applied."))

	def validate_not_enrolled(self):
		enrollment = frappe.db.exists("Course Enrollment", {"student_applicant": self.name, "docstatus": 1})
		if enrollment:
			frappe.throw(
				_("The applicant is enrolled in Course Enrollment {0}. Cancel it first.").format(
					frappe.bold(enrollment)
				)
			)

	def on_status_change(self):
		if not self.has_value_changed("application_status"):
			return

		from education.education.doctype.student_applicant.notifications import (
			notify_seat_freed,
			send_status_email,
		)

		before = self.get_doc_before_save()
		old_status = before.application_status if before else None
		if old_status:
			self.add_status_comment(old_status)
		send_status_email(self)
		if old_status in SEAT_HOLDING_STATUSES and self.application_status in SEAT_RELEASING_STATUSES:
			notify_seat_freed(self)

	def add_status_comment(self, old_status):
		text = _("Status changed from {0} to {1}.").format(_(old_status), _(self.application_status))
		if self.status_reason:
			text += " " + _("Reason: {0}").format(self.status_reason)
		self.add_comment("Info", text)


def expire_lapsed_offers():
	"""Daily job: decline offers that the applicant did not answer in time."""
	applicants = frappe.get_all(
		"Student Applicant",
		filters={"application_status": OFFERED, "offer_expiry_date": ["<", today()]},
		pluck="name",
	)
	for name in applicants:
		try:
			applicant = frappe.get_doc("Student Applicant", name)
			applicant.flags.offer_expired = True
			applicant.set_status(DECLINED, reason=_("The offer expired."))
			if not frappe.flags.in_test:
				frappe.db.commit()  # nosemgrep: each applicant is independent
		except Exception:
			frappe.db.rollback()
			frappe.log_error(title=_("Could not expire offer for {0}").format(name))
