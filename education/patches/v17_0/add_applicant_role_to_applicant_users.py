import frappe

from education.education.admissions_setup import add_applicant_role


def execute():
	"""Portal users linked to an application need the applicant role to read and print it."""
	users = frappe.get_all(
		"Student Applicant", filters={"applicant_user": ("is", "set")}, pluck="applicant_user", distinct=True
	)
	for user in users:
		if frappe.db.get_value("User", user, "user_type") == "Website User":
			add_applicant_role(user)
