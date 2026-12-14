# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from education.education.admissions_setup import GUARDIAN_ROLE, setup_portal_role
from education.education.company import get_permitted_companies


class Guardian(Document):
	"""A guardian has no Company: one guardian can have children at several institutions."""

	def onload(self):
		self.load_students()

	def validate(self):
		# the list comes from the students' records and is never stored here
		self.students = []

	def load_students(self):
		self.students = []
		for row in get_guardian_students(self.name):
			self.append("students", row)

	def invite(self):
		"""Give the guardian a portal user with the Guardian role, or link the user that has the
		guardian's email address."""
		if self.user:
			return self.user
		if not self.email_id:
			frappe.throw(_("Set the Email Address of Guardian {0} first.").format(frappe.bold(self.name)))

		setup_portal_role(GUARDIAN_ROLE)
		user = frappe.db.get_value("User", {"email": self.email_id})
		if user:
			user_doc = frappe.get_doc("User", user)
			user_doc.flags.ignore_permissions = True
			user_doc.add_roles(GUARDIAN_ROLE)
		else:
			user = (
				frappe.get_doc(
					{
						"doctype": "User",
						"email": self.email_id,
						"first_name": self.guardian_name,
						"user_type": "Website User",
						"send_welcome_email": 1,
						"roles": [{"role": GUARDIAN_ROLE}],
					}
				)
				.insert(ignore_permissions=True)
				.name
			)
		self.db_set("user", user)
		return user


@frappe.whitelist()
def invite_guardian(guardian: str) -> str:
	doc = frappe.get_doc("Guardian", guardian)
	doc.check_permission("write")
	return doc.invite()


def get_guardian_students(guardian):
	"""The guardian's children in every Company."""
	student_guardian = frappe.qb.DocType("Student Guardian")
	student = frappe.qb.DocType("Student")
	return (
		frappe.qb.from_(student_guardian)
		.join(student)
		.on(student.name == student_guardian.parent)
		.select(
			student.name.as_("student"),
			student.student_name,
			student.company,
			student_guardian.relation,
		)
		.where(student_guardian.parenttype == "Student")
		.where(student_guardian.guardian == guardian)
		.orderby(student.student_name)
		.run(as_dict=True)
	)


def get_permission_query_conditions(user=None):
	"""Staff limited to some Companies see the guardians of those Companies' students, and
	guardians not linked to any student yet."""
	companies = get_permitted_companies(user)
	if companies is None:
		return ""
	company_list = ", ".join(frappe.db.escape(company) for company in companies)
	return f"""(not exists (
			select 1 from `tabStudent Guardian` sg
			where sg.parenttype = 'Student' and sg.guardian = `tabGuardian`.name
		) or exists (
			select 1 from `tabStudent Guardian` sg
			inner join `tabStudent` s on s.name = sg.parent
			where sg.parenttype = 'Student' and sg.guardian = `tabGuardian`.name
			and s.company in ({company_list})
		))"""


def has_permission(doc, ptype=None, user=None):
	companies = get_permitted_companies(user)
	if companies is None or doc.is_new():
		return True
	linked = {row.company for row in get_guardian_students(doc.name)}
	return not linked or bool(linked & set(companies))
