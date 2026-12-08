# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Portal API for applicants. Applicants only have read access to Student Applicant, so every
write here runs with ignore_permissions after checking that the session user owns the application.
"""

import frappe
from frappe import _
from frappe.utils import today

from education.education.admissions_setup import add_applicant_role
from education.education.doctype.admission_register.admission_register import (
	REGISTER_TYPE_CONTINUING,
	STATUS_ADMISSION_OPEN,
)
from education.education.doctype.admission_template.admission_template import (
	get_select_options,
)
from education.education.doctype.student_applicant.documents import DOCUMENT_REJECTED
from education.education.doctype.student_applicant.notifications import (
	OFFER_LETTER_PRINT_FORMAT,
)
from education.education.doctype.student_applicant.pipeline import (
	ADMITTED,
	APPROVED,
	DRAFT,
	OFFERED,
)
from education.education.doctype.student_applicant.student_applicant import (
	is_portal_user,
	validate_register_open,
)

# Fields the applicant may edit. Everything else is set by the system or by staff.
APPLICANT_FIELDS = (
	"first_name",
	"middle_name",
	"last_name",
	"date_of_birth",
	"gender",
	"blood_group",
	"student_mobile_number",
	"nationality",
	"address_line_1",
	"address_line_2",
	"city",
	"state",
	"pincode",
	"country",
	"course",
)
READ_ONLY_FIELDS = (
	"name",
	"admission_register",
	"admission_based_on",
	"application_status",
	"status_reason",
	"submitted_on",
	"offered_on",
	"offer_expiry_date",
	"responded_on",
	"email_address",
)
OFFER_LETTER_STATUSES = (OFFERED, APPROVED, ADMITTED)


# nosemgrep: frappe-semgrep-rules.rules.security.guest-whitelisted-method
@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_open_registers():
	registers = frappe.get_all(
		"Admission Register",
		filters={
			"docstatus": 1,
			"status": STATUS_ADMISSION_OPEN,
			"register_type": ("!=", REGISTER_TYPE_CONTINUING),
			"end_date": (">=", today()),
		},
		fields=[
			"name",
			"title",
			"academic_year",
			"admission_based_on",
			"course",
			"program",
			"end_date",
		],
		order_by="end_date asc",
	)
	for register in registers:
		register.courses = get_register_courses(register)
	return registers


# nosemgrep: frappe-semgrep-rules.rules.security.guest-whitelisted-method
@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_application_form(admission_register: str):
	validate_register_open(admission_register)
	register = frappe.get_doc("Admission Register", admission_register)
	if register.register_type == REGISTER_TYPE_CONTINUING:
		frappe.throw(_("This Admission Register does not take applications."))
	form = {
		"name": register.name,
		"title": register.title,
		"academic_year": register.academic_year,
		"admission_based_on": register.admission_based_on,
		"end_date": register.end_date,
		"minimum_age": register.minimum_age,
		"courses": get_register_courses(register),
		"instructions": None,
		"questions": [],
		"documents": [],
	}
	if register.admission_template:
		form.update(get_template_form(register.admission_template))
	return form


@frappe.whitelist(methods=["POST"])
def create_application(admission_register: str, course: str | None = None):
	"""Start a Draft. Returns the existing application when the user already applied to this register."""
	user = frappe.session.user
	if not is_portal_user(user):
		frappe.throw(_("Sign in with a portal account to apply."))
	if (
		frappe.db.get_value("Admission Register", admission_register, "register_type")
		== REGISTER_TYPE_CONTINUING
	):
		frappe.throw(_("This Admission Register does not take applications."))

	# accounts made by Sign Up have no roles; the role lets the applicant read and print the application
	add_applicant_role(user)
	existing = frappe.db.get_value(
		"Student Applicant",
		{"admission_register": admission_register, "applicant_user": user},
	)
	if existing:
		return existing

	names = frappe.db.get_value("User", user, ["first_name", "middle_name", "last_name"], as_dict=True)
	applicant = frappe.get_doc(
		{
			"doctype": "Student Applicant",
			"admission_register": admission_register,
			"applicant_user": user,
			"first_name": names.first_name,
			"middle_name": names.middle_name,
			"last_name": names.last_name,
			"application_status": DRAFT,
		}
	)
	if course and course in get_register_courses(frappe._dict(name=admission_register, course=None)):
		applicant.course = course
	applicant.insert(ignore_permissions=True)
	return applicant.name


@frappe.whitelist(methods=["GET"])
def get_my_applications():
	return frappe.get_all(
		"Student Applicant",
		filters={"applicant_user": frappe.session.user},
		fields=[
			"name",
			"admission_register",
			"course",
			"application_status",
			"submitted_on",
			"offer_expiry_date",
			"modified",
		],
		order_by="creation desc",
	)


@frappe.whitelist(methods=["GET"])
def get_application(name: str):
	applicant = get_own_application(name)
	data = {field: applicant.get(field) for field in (*READ_ONLY_FIELDS, *APPLICANT_FIELDS)}
	data["register_title"] = frappe.db.get_value("Admission Register", applicant.admission_register, "title")
	data["can_edit"] = applicant.application_status == DRAFT
	data["answers"] = {row.question: row.value for row in applicant.answers}
	data["documents"] = [
		{
			"name": row.name,
			"document_type": row.document_type,
			"mandatory": row.mandatory,
			"status": row.status,
			"remarks": row.remarks if row.status == DOCUMENT_REJECTED else None,
			"file": row.file,
			"file_name": row.file.rsplit("/", 1)[-1] if row.file else None,
		}
		for row in applicant.documents
	]
	data["interviews"] = get_interviews(applicant.name)
	data["form"] = get_template_form(applicant.admission_template) if applicant.admission_template else {}
	data["courses"] = (
		get_register_courses(frappe._dict(name=applicant.admission_register, course=None))
		if applicant.admission_based_on == "Program"
		else []
	)
	# applicants cannot read these link doctypes, so the options come with the form
	data["options"] = {
		"gender": frappe.get_all("Gender", pluck="name", order_by="name asc"),
		"country": frappe.get_all("Country", pluck="name", order_by="name asc"),
	}
	return data


@frappe.whitelist(methods=["POST"])
def save_application(name: str, data: dict):
	applicant = get_own_application(name)
	if applicant.application_status != DRAFT:
		frappe.throw(_("A submitted application cannot be changed."))

	if data.get("course") and data["course"] != applicant.course:
		# the fee term follows the course; the controller sets the new course's default
		applicant.fee_term = None
	for field in APPLICANT_FIELDS:
		if field in data:
			applicant.set(field, data[field] or None)

	answers = data.get("answers") or {}
	for row in applicant.answers:
		if row.question in answers:
			value = answers[row.question]
			row.value = None if value in (None, "") else str(value)

	applicant.save(ignore_permissions=True)
	return get_application(name)


@frappe.whitelist(methods=["POST"])
def upload_document():
	"""Upload endpoint for frappe-ui FileUploader: `docname` is the application, `fieldname` the row."""
	applicant = get_own_application(frappe.form_dict.docname)
	row = applicant.get_document_row(frappe.form_dict.fieldname)
	if applicant.application_status != DRAFT and row.status != DOCUMENT_REJECTED:
		frappe.throw(_("This document cannot be changed now."))

	upload = frappe.request.files.get("file")
	if not upload:
		frappe.throw(_("No file was uploaded."))

	document_type = frappe.get_cached_doc("Admission Document Type", row.document_type)
	content = validate_upload(upload, document_type)
	file = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": upload.filename,
			"attached_to_doctype": applicant.doctype,
			"attached_to_name": applicant.name,
			"is_private": 1,
			"content": content,
		}
	)
	file.save(ignore_permissions=True)

	row.file = file.file_url
	applicant.save(ignore_permissions=True)
	return {"file_url": file.file_url, "file_name": file.file_name}


@frappe.whitelist(methods=["POST"])
def submit_application(name: str):
	get_own_application(name).submit_for_review()
	return get_application(name)


@frappe.whitelist(methods=["POST"])
def respond_to_offer(name: str, accept: bool):
	applicant = get_own_application(name)
	if accept:
		applicant.accept_offer()
	else:
		applicant.decline_offer()
	return get_application(name)


@frappe.whitelist(methods=["POST"])
def withdraw_application(name: str):
	get_own_application(name).withdraw()
	return get_application(name)


@frappe.whitelist(methods=["GET"])
def download_offer_letter(name: str):
	applicant = get_own_application(name)
	if applicant.application_status not in OFFER_LETTER_STATUSES:
		frappe.throw(_("There is no offer letter for this application."))

	frappe.local.response.filename = f"{_('Offer Letter')} {applicant.name}.pdf"
	frappe.local.response.filecontent = frappe.get_print(
		applicant.doctype,
		applicant.name,
		OFFER_LETTER_PRINT_FORMAT,
		doc=applicant,
		as_pdf=True,
	)
	frappe.local.response.type = "pdf"


def get_own_application(name):
	applicant = frappe.get_doc("Student Applicant", name)
	if applicant.applicant_user != frappe.session.user:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	return applicant


def get_register_courses(register):
	if register.course:
		return [register.course]
	return frappe.get_all(
		"Admission Register Course",
		filters={"parent": register.name, "parenttype": "Admission Register"},
		pluck="course",
		order_by="idx asc",
	)


def get_template_form(template_name):
	template = frappe.get_cached_doc("Admission Template", template_name)
	return {
		"instructions": template.instructions,
		"questions": [
			{
				"fieldname": row.fieldname,
				"label": row.label,
				"fieldtype": row.fieldtype,
				"options": get_select_options(row.options),
				"mandatory": row.mandatory,
				"help_text": row.help_text,
			}
			for row in template.questions
		],
		"documents": [get_document_rules(row) for row in template.required_documents],
	}


def get_document_rules(row):
	document_type = frappe.get_cached_doc("Admission Document Type", row.document_type)
	return {
		"document_type": row.document_type,
		"mandatory": row.mandatory,
		"instructions": row.instructions or document_type.description,
		"file_types": [f".{ext}" for ext in document_type.get_allowed_extensions()],
		"max_size_mb": document_type.get_max_file_size() / (1024 * 1024),
	}


def get_interviews(applicant_name):
	interviews = frappe.get_all(
		"Admission Interview",
		filters={"student_applicant": applicant_name, "status": ("!=", "Cancelled")},
		fields=["interview_type", "scheduled_on", "duration", "room", "status"],
		order_by="scheduled_on asc",
	)
	for interview in interviews:
		interview.room = frappe.db.get_value("Room", interview.room, "room_name") if interview.room else None
	return interviews


def validate_upload(upload, document_type):
	extension = upload.filename.rsplit(".", 1)[-1].lower() if "." in upload.filename else ""
	allowed = document_type.get_allowed_extensions()
	if extension not in allowed:
		frappe.throw(_("Upload a file of type: {0}").format(", ".join(allowed)))

	max_size = document_type.get_max_file_size()
	content = upload.stream.read(max_size + 1)
	if len(content) > max_size:
		frappe.throw(_("The file is larger than {0} MB.").format(max_size // (1024 * 1024)))
	return content
