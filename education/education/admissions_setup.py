# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Records the admissions pipeline needs: the applicant role, the Kanban board and email templates.

Existing records are never overwritten, so schools can edit them.
"""

import frappe

APPLICANT_ROLE = "Admissions Applicant"
GUARDIAN_ROLE = "Guardian"
# an approved applicant gets the Student role too
PORTAL_ROLES = (APPLICANT_ROLE, "Student", GUARDIAN_ROLE)
APPLICANT_HOME_PAGE = "/student-portal"
KANBAN_BOARD = "Admissions Pipeline"
KANBAN_FIELD = "application_status"

EMAIL_TEMPLATES = {
	"Admission Application Received": (
		"We received your application {{ name }}",
		"<p>Dear {{ first_name }},</p>"
		"<p>Thank you for applying to {{ admission_register }}. Your application number is "
		"<b>{{ name }}</b>. We will contact you about the next steps.</p>",
	),
	"Admission Interview Scheduled": (
		"Your {{ interview_type }} for application {{ name }}",
		"<p>Dear {{ first_name }},</p>"
		"<p>Your {{ interview_type }} is on <b>{{ scheduled_on }}</b> and takes {{ duration }} minutes."
		"{% if room %} Place: {{ room }}.{% endif %}</p>",
	),
	"Admission Offer": (
		"Offer of admission: {{ admission_register }}",
		"<p>Dear {{ first_name }},</p>"
		"<p>We are pleased to offer you a place. The offer letter is attached. Please accept or decline "
		"the offer in the student portal before <b>{{ frappe.format(offer_expiry_date, 'Date') }}</b>.</p>",
	),
	"Admission Document Rejected": (
		"Please upload your {{ document_type }} again",
		"<p>Dear {{ first_name }},</p>"
		"<p>We could not accept the {{ document_type }} you uploaded for application {{ name }}.</p>"
		"<p>{{ remarks }}</p><p>Please upload it again in the student portal.</p>",
	),
	"Admission Application Rejected": (
		"Your application {{ name }}",
		"<p>Dear {{ first_name }},</p>"
		"<p>Thank you for your interest. We are not able to offer you a place in "
		"{{ admission_register }}.</p>",
	),
	"Admission Offer Expired": (
		"Your offer of admission expired",
		"<p>Dear {{ first_name }},</p>"
		"<p>The offer for application {{ name }} expired because we did not receive your answer in time. "
		"Please contact the admissions office if you are still interested.</p>",
	),
}


def setup_admissions():
	setup_portal_roles()
	create_kanban_board()
	create_email_templates()


def setup_portal_roles():
	"""Applicants and students are Website Users, so their roles must not give desk access.

	A doctype sync creates any missing role named in its permissions with desk access on,
	and a user with such a role becomes a System User. So turn it off even if the role exists.
	"""
	for role in PORTAL_ROLES:
		setup_portal_role(role)


def setup_portal_role(role):
	"""Create a portal role, or turn desk access off on an existing one."""
	if not frappe.db.exists("Role", role):
		frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 0}).insert(
			ignore_permissions=True
		)

	doc = frappe.get_doc("Role", role)
	changed = bool(doc.desk_access)
	# saving the Role (not set_value) also changes its users back to Website Users
	doc.desk_access = 0
	if role == APPLICANT_ROLE and not doc.home_page:
		# where login sends applicants; the portal then picks the intakes or their applications
		doc.home_page = APPLICANT_HOME_PAGE
		changed = True
	if changed:
		doc.save(ignore_permissions=True)


def add_applicant_role(user):
	"""Give a portal user the applicant role. Accounts made by Sign Up or by staff have no roles,
	and without this role the applicant cannot read or print their own application."""
	if APPLICANT_ROLE in frappe.get_roles(user):
		return
	doc = frappe.get_doc("User", user)
	doc.flags.ignore_permissions = True
	doc.add_roles(APPLICANT_ROLE)


def create_kanban_board():
	"""Create the board, or add columns for statuses added since it was created."""
	if not frappe.db.exists("Kanban Board", KANBAN_BOARD):
		from frappe.desk.doctype.kanban_board.kanban_board import quick_kanban_board

		quick_kanban_board("Student Applicant", KANBAN_BOARD, KANBAN_FIELD)
		return

	board = frappe.get_doc("Kanban Board", KANBAN_BOARD)
	columns = {column.column_name for column in board.columns}
	options = frappe.get_meta("Student Applicant").get_options(KANBAN_FIELD).split("\n")
	for option in options:
		if option and option not in columns:
			board.append("columns", {"column_name": option, "status": "Active"})
	board.save(ignore_permissions=True)


def create_email_templates():
	for name, (subject, response) in EMAIL_TEMPLATES.items():
		if frappe.db.exists("Email Template", name):
			continue
		frappe.get_doc(
			{
				"doctype": "Email Template",
				"name": name,
				"subject": subject,
				"response": response,
				"reference_doctype": "Student Applicant",
			}
		).insert(ignore_permissions=True)
