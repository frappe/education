"""Endpoints for applicants on the website. Each one checks that the application belongs to
the user who calls it, then acts on it without needing desk permissions."""

import frappe
from frappe import _
from frappe.utils import cint

from education.education.doctype.student_applicant.student_applicant import (
	DOCUMENT_UPLOAD_STATUSES,
	STATUS_DRAFT,
	STATUS_OFFERED,
	STATUS_TRANSITIONS,
	STATUS_WITHDRAWN,
)

APPLICANT_DOCTYPE = "Student Applicant"


@frappe.whitelist(methods=["GET"])
def get_admission_form_details(admission_register: str):
	"""What the application form needs to know about an open register."""
	register = frappe.db.get_value(
		"Admission Register",
		admission_register,
		["name", "admission_based_on", "course", "status", "register_type", "docstatus"],
		as_dict=True,
	)
	if not register or register.docstatus != 1 or register.register_type == "Continuing":
		frappe.throw(_("Admission Register {0} is not open for applications.").format(admission_register))

	courses = (
		[register.course]
		if register.admission_based_on == "Course"
		else frappe.get_all(
			"Admission Register Course",
			filters={"parent": register.name, "parenttype": "Admission Register"},
			pluck="course",
			order_by="idx",
		)
	)
	return {
		"admission_based_on": register.admission_based_on,
		"courses": courses,
		"is_open": register.status == "Admission Open",
	}


@frappe.whitelist(methods=["GET"])
def get_application(name: str):
	"""Status, documents and offer of the user's own application."""
	applicant = get_own_application(name)
	status = applicant.application_status
	allowed = STATUS_TRANSITIONS.get(status, set())

	return {
		"name": applicant.name,
		"status": status,
		"status_reason": applicant.status_reason,
		"eligibility_status": applicant.eligibility_status,
		"eligibility_notes": applicant.eligibility_notes,
		"can_upload": status in DOCUMENT_UPLOAD_STATUSES,
		"can_submit": status == STATUS_DRAFT,
		"can_withdraw": STATUS_WITHDRAWN in allowed,
		"documents": [
			{
				"name": row.name,
				"document_type": row.document_type,
				"mandatory": row.mandatory,
				"file": row.file,
				"status": row.status,
				"remarks": row.remarks,
			}
			for row in applicant.documents
		],
		"offer": get_offer(applicant) if status == STATUS_OFFERED else None,
		"deposit_invoice": applicant.deposit_invoice,
	}


@frappe.whitelist(methods=["POST"])
def attach_document(name: str, row_name: str, file_url: str):
	"""Link a file the applicant uploaded to this application to a required document."""
	applicant = get_own_application(name)
	row = next((row for row in applicant.documents if row.name == row_name), None)
	if not row:
		frappe.throw(_("Document row {0} was not found.").format(row_name))

	uploaded = frappe.db.exists(
		"File",
		{
			"file_url": file_url,
			"attached_to_doctype": APPLICANT_DOCTYPE,
			"attached_to_name": applicant.name,
		},
	)
	if not uploaded:
		frappe.throw(_("Upload the file to this application first."))

	row.file = file_url
	applicant.save(ignore_permissions=True)
	return get_application(applicant.name)


@frappe.whitelist(methods=["POST"])
def submit_application(name: str):
	applicant = get_own_application(name)
	applicant.submit_application()
	return get_application(applicant.name)


@frappe.whitelist(methods=["POST"])
def respond_to_offer(name: str, accept: int):
	applicant = get_own_application(name)
	applicant.respond_to_offer(cint(accept))
	return get_application(applicant.name)


@frappe.whitelist(methods=["POST"])
def withdraw_application(name: str):
	applicant = get_own_application(name)
	applicant.withdraw()
	return get_application(applicant.name)


def get_own_application(name):
	if frappe.session.user == "Guest":
		frappe.throw(_("Log in to see your application."), frappe.PermissionError)

	applicant = frappe.get_doc(APPLICANT_DOCTYPE, name)
	if frappe.session.user not in (applicant.applicant_user, applicant.owner):
		frappe.throw(_("This is not your application."), frappe.PermissionError)
	return applicant


def get_offer(applicant):
	return {
		"offered_on": applicant.offered_on,
		"offer_expiry_date": applicant.offer_expiry_date,
	}
