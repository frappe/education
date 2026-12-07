import frappe


def execute():
	"""The applicant web form was replaced by the student portal application flow."""
	frappe.delete_doc("Web Form", "student-applicant", ignore_missing=True, force=True)
