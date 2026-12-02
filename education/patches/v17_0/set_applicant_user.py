import frappe

from education.education.doctype.student_applicant.student_applicant import add_applicant_role


def execute():
	"""Link applications made on the website to the website user who made them."""
	if not frappe.db.has_column("Student Applicant", "applicant_user"):
		return

	applicant = frappe.qb.DocType("Student Applicant")
	user = frappe.qb.DocType("User")
	rows = (
		frappe.qb.from_(applicant)
		.inner_join(user)
		.on(applicant.owner == user.name)
		.select(applicant.name, applicant.owner)
		.where(user.user_type == "Website User")
		.where(applicant.applicant_user.isnull() | (applicant.applicant_user == ""))
	).run(as_dict=True)

	for row in rows:
		frappe.db.set_value("Student Applicant", row.name, "applicant_user", row.owner, update_modified=False)

	for owner in {row.owner for row in rows}:
		add_applicant_role(owner)
