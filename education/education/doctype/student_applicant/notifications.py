# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Emails sent to applicants and admissions staff.

Wording lives in Email Template records (created by setup_admissions), so schools can change it.
"""

import frappe
from frappe import _
from frappe.utils import escape_html, get_link_to_form
from frappe.utils.user import get_users_with_role

from education.education.doctype.student_applicant.pipeline import (
	APPLIED,
	DECLINED,
	OFFERED,
	REJECTED,
	WAITLISTED,
)

TEMPLATE_RECEIVED = "Admission Application Received"
TEMPLATE_INTERVIEW = "Admission Interview Scheduled"
TEMPLATE_OFFER = "Admission Offer"
TEMPLATE_DOCUMENT_REJECTED = "Admission Document Rejected"
TEMPLATE_REJECTED = "Admission Application Rejected"
TEMPLATE_OFFER_EXPIRED = "Admission Offer Expired"

STATUS_TEMPLATES = {
	APPLIED: TEMPLATE_RECEIVED,
	OFFERED: TEMPLATE_OFFER,
	REJECTED: TEMPLATE_REJECTED,
}

OFFER_LETTER_PRINT_FORMAT = "Admission Offer Letter"
ADMISSIONS_MANAGER_ROLE = "Education Manager"
WAITLIST_PREVIEW_SIZE = 5


def send_status_email(applicant):
	template = STATUS_TEMPLATES.get(applicant.application_status)
	if applicant.application_status == DECLINED and applicant.flags.offer_expired:
		template = TEMPLATE_OFFER_EXPIRED
	if not template:
		return

	attachments = None
	if applicant.application_status == OFFERED:
		attachments = [get_offer_letter_attachment(applicant)]
	send_applicant_email(applicant, template, attachments=attachments)


def send_applicant_email(applicant, template, attachments=None, context=None):
	if not applicant.email_address or not frappe.db.exists("Email Template", template):
		return

	email = frappe.get_cached_doc("Email Template", template).get_formatted_email(
		{**applicant.as_dict(), **(context or {})}
	)
	frappe.sendmail(
		recipients=[applicant.email_address],
		subject=email["subject"],
		message=email["message"],
		reference_doctype=applicant.doctype,
		reference_name=applicant.name,
		attachments=attachments,
	)


def get_offer_letter_attachment(applicant):
	return frappe.attach_print(
		applicant.doctype,
		applicant.name,
		file_name=_("Offer Letter {0}").format(applicant.name),
		print_format=OFFER_LETTER_PRINT_FORMAT,
		doc=applicant,
	)


def notify_seat_freed(applicant):
	"""Tell admissions managers that a place is free, with the first waitlisted applicants."""
	waitlisted = frappe.get_all(
		"Student Applicant",
		filters={"admission_register": applicant.admission_register, "application_status": WAITLISTED},
		fields=["name", "title"],
		order_by="submitted_on asc, creation asc",
		limit=WAITLIST_PREVIEW_SIZE,
	)
	recipients = get_users_with_role(ADMISSIONS_MANAGER_ROLE)
	if not waitlisted or not recipients:
		return

	rows = "".join(
		f"<li>{get_link_to_form('Student Applicant', row.name, escape_html(row.title))}</li>"
		for row in waitlisted
	)
	frappe.sendmail(
		recipients=recipients,
		subject=_("A place is free in {0}").format(applicant.admission_register),
		message=_("{0} is now {1}, so a place is free. First applicants on the waitlist:").format(
			frappe.bold(escape_html(applicant.title)), _(applicant.application_status)
		)
		+ f"<ul>{rows}</ul>",
		reference_doctype="Admission Register",
		reference_name=applicant.admission_register,
	)
