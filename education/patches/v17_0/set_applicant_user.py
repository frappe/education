import frappe


def execute():
	"""Link existing applications to the portal account with the same email, and set submitted_on."""
	applicant = frappe.qb.DocType("Student Applicant")
	user = frappe.qb.DocType("User")
	(
		frappe.qb.update(applicant)
		.join(user)
		.on(user.name == applicant.email_address)
		.set(applicant.applicant_user, user.name)
		.where(applicant.applicant_user.isnull())
		.where(user.user_type == "Website User")
		.run()
	)
	(
		frappe.qb.update(applicant)
		.set(applicant.submitted_on, applicant.creation)
		.where(applicant.submitted_on.isnull())
		.where(applicant.application_status != "Draft")
		.run()
	)
