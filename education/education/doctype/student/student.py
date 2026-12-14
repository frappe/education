# Copyright (c) 2015, Frappe Technologies and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.contacts.address_and_contact import load_address_and_contact
from frappe.model.document import Document
from frappe.utils import getdate, today

from education.education.company import set_company
from education.education.profile import get_profile

STUDENT_ROLE = "Student"
CUSTOMER_GROUP = "Student"


class Student(Document):
	"""A student of one Company. A person at two institutions of the group has a Student in each,
	both linked to the same Contact."""

	def onload(self):
		load_address_and_contact(self)

	def before_insert(self):
		set_company(self)

	def validate(self):
		self.set_student_name()
		self.validate_dates()
		self.validate_guardians()
		self.validate_unique_person()
		self.validate_unique_email()
		if self.is_new():
			self.validate_user_email()

	def after_insert(self):
		self.link_contact()
		self.set_user()
		self.create_customer()

	def on_update(self):
		self.update_customer()

	def set_student_name(self):
		self.student_name = " ".join(
			part.strip()
			for part in (self.first_name, self.middle_name, self.last_name)
			if part and part.strip()
		)

	def validate_dates(self):
		if self.date_of_birth and getdate(self.date_of_birth) > getdate(today()):
			frappe.throw(_("Date of Birth cannot be in the future."))
		if (
			self.date_of_birth
			and self.joining_date
			and getdate(self.date_of_birth) >= getdate(self.joining_date)
		):
			frappe.throw(_("Date of Birth must be before the Joining Date."))
		if (
			self.joining_date
			and self.date_of_leaving
			and getdate(self.joining_date) > getdate(self.date_of_leaving)
		):
			frappe.throw(_("Date of Leaving cannot be before the Joining Date."))

	def validate_guardians(self):
		seen = set()
		for row in self.guardians:
			if row.guardian in seen:
				frappe.throw(
					_("Row {0}: Guardian {1} is added more than once.").format(
						row.idx, frappe.bold(row.guardian)
					)
				)
			seen.add(row.guardian)

	def validate_unique_person(self):
		"""A person has at most one Student in each Company."""
		if not self.contact:
			return
		other = self.get_other_student({"contact": self.contact})
		if other:
			frappe.throw(
				_("Contact {0} is already Student {1} of Company {2}.").format(
					frappe.bold(self.contact),
					frappe.get_desk_link("Student", other),
					frappe.bold(self.company),
				),
				title=_("Duplicate Student"),
			)

	def validate_unique_email(self):
		if not self.email_id:
			return
		other = self.get_other_student({"email_id": self.email_id})
		if other:
			frappe.throw(
				_("Email Address {0} is already used by Student {1} of Company {2}.").format(
					frappe.bold(self.email_id),
					frappe.get_desk_link("Student", other),
					frappe.bold(self.company),
				),
				title=_("Duplicate Student"),
			)

	def get_other_student(self, filters):
		return frappe.db.get_value(
			"Student", {**filters, "company": self.company, "name": ("!=", self.name or "")}, "name"
		)

	def validate_user_email(self):
		"""The email address becomes the login of a new portal user, so another user may not hold it.

		Only the person's own user is allowed: the user of the Contact they already have as a
		student of another institution of the group."""
		if self.user or not creates_student_user(self.company):
			return
		if not self.email_id:
			frappe.throw(
				_("Email Address is mandatory, because a portal user is created for each student."),
				frappe.MandatoryError,
				title=_("Missing Email Address"),
			)
		existing_user = frappe.db.get_value("User", {"email": self.email_id})
		if existing_user and existing_user != self.get_contact_user():
			frappe.throw(
				_(
					"User {0} already has Email Address {1}. Enter another email address, or pick the "
					"person's Contact if they already study at another institution of the group."
				).format(frappe.bold(existing_user), frappe.bold(self.email_id)),
				title=_("Email Address in Use"),
			)

	def get_contact_user(self):
		return self.contact and frappe.db.get_value("Contact", self.contact, "user")

	def link_contact(self):
		"""Link the person's Contact to this Student, or create the Contact."""
		if self.contact:
			contact = frappe.get_doc("Contact", self.contact)
			if not contact.has_link(self.doctype, self.name):
				contact.append("links", {"link_doctype": self.doctype, "link_name": self.name})
				contact.save(ignore_permissions=True)
			return

		contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": self.first_name,
				"middle_name": self.middle_name,
				"last_name": self.last_name,
				"gender": self.gender,
				"image": self.image,
				"links": [{"link_doctype": self.doctype, "link_name": self.name}],
			}
		)
		if self.email_id:
			contact.add_email(self.email_id, is_primary=1)
		if self.mobile_no:
			contact.add_phone(self.mobile_no, is_primary_mobile_no=1)
		contact.insert(ignore_permissions=True)
		self.db_set("contact", contact.name)

	def set_user(self):
		"""Give the student a portal user, when the institution creates them.

		A person who already has a user, as a student of another institution of the group, keeps
		that user."""
		if self.user or not creates_student_user(self.company):
			return

		user = self.get_contact_user()
		if user:
			user_doc = frappe.get_doc("User", user)
			user_doc.flags.ignore_permissions = True
			user_doc.add_roles(STUDENT_ROLE)
		else:
			user = (
				frappe.get_doc(
					{
						"doctype": "User",
						"email": self.email_id,
						"first_name": self.first_name,
						"middle_name": self.middle_name,
						"last_name": self.last_name,
						"gender": self.gender,
						"user_type": "Website User",
						"send_welcome_email": 1,
						"roles": [{"role": STUDENT_ROLE}],
					}
				)
				.insert(ignore_permissions=True)
				.name
			)
			frappe.db.set_value("Contact", self.contact, "user", user)
		self.db_set("user", user)

	def create_customer(self):
		"""Each Student record has its own Customer, so the ledgers of two institutions never mix."""
		if self.customer:
			return
		customer_group = self.customer_group or get_default_customer_group()
		customer = frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": self.student_name,
				"customer_group": customer_group,
				"customer_type": "Individual",
				"image": self.image,
				"disabled": 0 if self.enabled else 1,
			}
		).insert(ignore_permissions=True)
		self.db_set({"customer": customer.name, "customer_group": customer_group})

	def update_customer(self):
		before = self.get_doc_before_save()
		if not before or not self.customer:
			return
		if self.student_name != before.student_name or self.enabled != before.enabled:
			frappe.db.set_value(
				"Customer",
				self.customer,
				{"customer_name": self.student_name, "disabled": 0 if self.enabled else 1},
			)


def creates_student_user(company):
	"""Whether a new student of the Company gets a portal user. On until the institution says No."""
	return get_profile(company=company).create_student_user != "No"


def get_default_customer_group():
	if frappe.db.exists("Customer Group", CUSTOMER_GROUP):
		return CUSTOMER_GROUP
	return frappe.db.get_single_value("Selling Settings", "customer_group")


def validate_active_student(student):
	"""Stop a transaction for a disabled student. Call it wherever a student is picked."""
	if not frappe.db.get_value("Student", student, "enabled"):
		frappe.throw(
			_("Student {0} is disabled and cannot be used in new transactions.").format(frappe.bold(student)),
			title=_("Disabled Student"),
		)
