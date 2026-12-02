# Copyright (c) 2015, Frappe Technologies and contributors
# For license information, please see license.txt


import frappe
from erpnext import get_default_currency
from frappe import _
from frappe.desk.form.linked_with import get_linked_doctypes
from frappe.model.document import Document
from frappe.utils import getdate, today
from frappe.utils.nestedset import get_root_of

from education.education.utils import check_content_completion, check_quiz_completion


class Student(Document):
	def validate(self):
		self.set_title()
		self.validate_dates()
		self.validate_user()

		if self.student_applicant:
			self.check_unique()
			self.update_applicant_status()

	def on_update(self):
		# for each student check whether a customer exists or not if it does not exist then create a customer with customer group student
		# This prevents from polluting users data
		self.set_missing_customer_details()

	def set_missing_customer_details(self):
		self.set_customer_group()
		if self.customer:
			self.update_linked_customer()
		else:
			self.create_customer()

	def set_customer_group(self):
		if not self.customer_group:
			self.customer_group = "Student"
			frappe.db.set_value("Student", self.name, "customer_group", "Student")

	# Validate Functions
	def set_title(self):
		self.student_name = " ".join(
			name for name in (self.first_name, self.middle_name, self.last_name) if name
		)

	def validate_dates(self):
		for sibling in self.siblings:
			if sibling.date_of_birth and getdate(sibling.date_of_birth) > getdate():
				frappe.throw(
					_("Row {0}:Sibling Date of Birth cannot be greater than today.").format(sibling.idx)
				)

		if self.date_of_birth and getdate(self.date_of_birth) >= getdate():
			frappe.throw(_("Date of Birth cannot be greater than today."))

		if self.date_of_birth and getdate(self.date_of_birth) >= getdate(self.joining_date):
			frappe.throw(_("Date of Birth cannot be greater than Joining Date."))

		if (
			self.joining_date
			and self.date_of_leaving
			and getdate(self.joining_date) > getdate(self.date_of_leaving)
		):
			frappe.throw(_("Joining Date can not be greater than Leaving Date"))

	def validate_user(self):
		"""Link the student's user, creating a website user if none exists for the email."""
		if frappe.db.get_single_value("Education Settings", "user_creation_skip") or self.user:
			return

		if frappe.db.exists("User", self.email_address):
			# such as an applicant who signed up on the website before being admitted
			self.link_existing_user()
			return

		student_user = frappe.get_doc(
			{
				"doctype": "User",
				"first_name": self.first_name,
				"last_name": self.last_name,
				"email": self.email_address,
				"gender": self.gender,
				"send_welcome_email": 1,
				"user_type": "Website User",
				"roles": [{"role": "Student"}],
			}
		)
		# the student may be created by an applicant accepting an offer on the website
		student_user.insert(ignore_permissions=True)
		self.user = student_user.name

	def link_existing_user(self):
		user = frappe.get_doc("User", self.email_address)
		if "Student" not in {row.role for row in user.roles}:
			user.append("roles", {"role": "Student"})
			user.save(ignore_permissions=True)
		self.user = user.name

	def check_unique(self):
		"""Validates if the Student Applicant is Unique"""
		student = frappe.get_all(
			"Student",
			{"student_applicant": self.student_applicant, "name": ["!=", self.name]},
			pluck="name",
		)
		if len(student):
			frappe.throw(
				_("Student {0} exist against student applicant {1}").format(
					student[0], self.student_applicant
				)
			)

	def update_applicant_status(self):
		"""Applicant status is managed on Student Applicant (Approve / Enroll)."""
		return

	# End of Validate Functions

	# On Update Functions
	def update_linked_customer(self):
		customer = frappe.get_doc("Customer", self.customer)
		if self.customer_group:
			customer.customer_group = self.customer_group
		customer.customer_name = self.student_name
		customer.image = self.image
		# the customer follows the student, whoever was allowed to save the student
		customer.save(ignore_permissions=True)

		frappe.msgprint(_("Customer {0} updated").format(customer.name), alert=True)

	def create_customer(self):
		customer = frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": self.student_name,
				"customer_group": self.customer_group
				or frappe.db.get_single_value("Selling Settings", "customer_group"),
				"customer_type": "Individual",
				"image": self.image,
			}
		).insert(ignore_permissions=True)

		frappe.db.set_value("Student", self.name, "customer", customer.name)
		frappe.msgprint(
			_("Customer {0} created and linked to Student").format(customer.name),
			alert=True,
		)

	def get_all_course_enrollments(self):
		"""Returns a list of course enrollments linked with the current student"""
		course_enrollments = frappe.get_all(
			"Course Enrollment",
			filters={"student": self.name},
			fields=["course", "name"],
		)
		if not course_enrollments:
			return None
		else:
			enrollments = {item["course"]: item["name"] for item in course_enrollments}
			return enrollments

	def get_program_enrollments(self):
		"""Returns the programs the student is enrolled in via Course Enrollment."""
		programs = [
			program
			for program in frappe.get_all(
				"Course Enrollment",
				filters={"student": self.name, "docstatus": 1},
				pluck="program",
				distinct=True,
			)
			if program
		]
		return programs or None

	def get_topic_progress(self, course_enrollment_name, topic):
		"""
		Get Progress Dictionary of a student for a particular topic
		        :param self: Student Object
		        :param course_enrollment_name: Name of the Course Enrollment
		        :param topic: Topic DocType Object
		"""
		contents = topic.get_contents()
		progress = []
		if contents:
			for content in contents:
				if content.doctype in ("Article", "Video"):
					status = check_content_completion(content.name, content.doctype, course_enrollment_name)
					progress.append(
						{
							"content": content.name,
							"content_type": content.doctype,
							"is_complete": status,
						}
					)
				elif content.doctype == "Quiz":
					status, score, result, _time_taken = check_quiz_completion(
						content, course_enrollment_name
					)
					progress.append(
						{
							"content": content.name,
							"content_type": content.doctype,
							"is_complete": status,
							"score": score,
							"result": result,
						}
					)
		return progress

	def enroll_in_course(self, course_name, program_enrollment=None, enrollment_date=None):
		"""Return an existing Course Enrollment for the student and course.

		Creating Course Enrollments requires an Admission Register and Fee Term, so this
		helper only looks up enrollments that already exist.
		"""
		enrollment_name = frappe.db.exists(
			"Course Enrollment",
			{"student": self.name, "course": course_name, "docstatus": ("<", 2)},
		)
		if not enrollment_name:
			frappe.throw(
				_(
					"No Course Enrollment found for Student {0} and Course {1}. "
					"Enroll the student through Admission instead."
				).format(frappe.bold(self.name), frappe.bold(course_name))
			)
		return frappe.get_doc("Course Enrollment", enrollment_name)


def get_timeline_data(doctype, name):
	"""Return timeline for attendance"""
	return dict(
		frappe.db.sql(
			"""select unix_timestamp(`date`), count(*)
		from `tabStudent Attendance` where
			student=%s
			and `date` > date_sub(curdate(), interval 1 year)
			and docstatus = 1 and status = 'Present'
			group by date""",
			name,
		)
	)
