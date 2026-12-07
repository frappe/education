# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Copying data between a Student Applicant and its Student."""

import frappe
from frappe.model.mapper import get_mapped_doc

STUDENT_FIELDS = (
	"first_name",
	"middle_name",
	"last_name",
	"email_address",
	"image",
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
)
GUARDIAN_FIELDS = ("guardian", "guardian_name", "relation")
SIBLING_FIELDS = (
	"studying_in_same_institute",
	"full_name",
	"gender",
	"student",
	"institution",
	"program",
	"date_of_birth",
)
STUDENT_ROLE = "Student"


class ApplicantStudentRecord:
	"""Student details for Student Applicant."""

	def populate_from_student(self):
		if not self.is_already_a_student or not self.student:
			return

		if not (
			self.is_new()
			or self.has_value_changed("student")
			or (self.has_value_changed("is_already_a_student") and self.is_already_a_student)
		):
			return

		details = get_student_details(self.student)
		for field in STUDENT_FIELDS:
			self.set(field, details[field])
		self.set("guardians", details["guardians"])
		self.set("siblings", details["siblings"])

	def save_student(self):
		student = self.update_student() if self.is_already_a_student else self.create_student()
		self.link_applicant_user(student)
		return student

	def update_student(self):
		student = frappe.get_doc("Student", self.student)
		for field in STUDENT_FIELDS:
			if self.get(field):
				student.set(field, self.get(field))
		student.save(ignore_permissions=True)
		return student

	def create_student(self):
		student = get_mapped_doc(
			"Student Applicant",
			self.name,
			{"Student Applicant": {"doctype": "Student", "field_map": {"name": "student_applicant"}}},
			ignore_permissions=True,
		)
		if self.applicant_user:
			student.user = self.applicant_user
		student.save(ignore_permissions=True)
		return student

	def link_applicant_user(self, student):
		"""The applicant's portal account becomes the student's account."""
		if not self.applicant_user or student.user not in (None, self.applicant_user):
			return
		if not student.user:
			student.db_set("user", self.applicant_user)
		user = frappe.get_doc("User", self.applicant_user)
		if STUDENT_ROLE not in frappe.get_roles(user.name):
			# the applicant may accept the offer themselves, without rights to edit users
			user.flags.ignore_permissions = True
			user.add_roles(STUDENT_ROLE)


def get_student_details(student_name):
	student = frappe.get_doc("Student", student_name)
	return {
		**{field: student.get(field) for field in STUDENT_FIELDS},
		"guardians": [{field: row.get(field) for field in GUARDIAN_FIELDS} for row in student.guardians],
		"siblings": [{field: row.get(field) for field in SIBLING_FIELDS} for row in student.siblings],
	}
