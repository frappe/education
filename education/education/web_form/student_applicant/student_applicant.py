import frappe

from education.education.doctype.admission_register.admission_register import (
	REGISTER_TYPE_CONTINUING,
	STATUS_ADMISSION_OPEN,
)
from education.education.doctype.course_enrollment.course_enrollment import get_register_courses


def get_context(context):
	context.no_cache = 1

	# applications start from an open intake on /admission-registers, which sets the register
	if context.is_new and not frappe.form_dict.admission_register:
		frappe.local.flags.redirect_location = "/admission-registers"
		raise frappe.Redirect

	limit_link_options(context)


def limit_link_options(context):
	"""Frappe fills a web form's Link fields with every record of the linked DocType. Offer only
	open intakes, and only the courses of the chosen intake."""
	web_form_doc = context.get("web_form_doc")
	if not web_form_doc:
		return

	register = frappe.form_dict.admission_register
	if not register and frappe.form_dict.name:
		register = frappe.db.get_value("Student Applicant", frappe.form_dict.name, "admission_register")

	registers = frappe.get_all(
		"Admission Register",
		filters={
			"docstatus": 1,
			"status": STATUS_ADMISSION_OPEN,
			"register_type": ("!=", REGISTER_TYPE_CONTINUING),
		},
		pluck="name",
		order_by="start_date asc",
	)
	if register and register not in registers:
		# an application keeps showing its intake after the intake closes
		registers.append(register)

	courses = get_register_courses(register) if register else []

	for field in web_form_doc.web_form_fields:
		if field.fieldname == "admission_register":
			field.options = [{"value": name} for name in registers]
		elif field.fieldname == "course":
			field.options = [{"value": name} for name in courses]
