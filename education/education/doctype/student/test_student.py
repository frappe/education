# Copyright (c) 2015, Frappe Technologies and Contributors
# See license.txt

import frappe
from frappe.utils import add_days, getdate, today

from education.education.doctype.student.student import validate_active_student
from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	ProfileTestCase,
	make_institution_settings,
	make_student,
	make_user,
	set_institution_profile,
)

# The tests make their own records; these test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company", "Customer", "Customer Group", "Contact", "User", "Guardian"]


class TestStudent(ProfileTestCase):
	# numbering and Company

	def test_numbered_per_company(self):
		year = getdate().year
		self.assertTrue(make_student("amina@example.com").name.startswith(f"STU-_TC-{year}-"))
		self.assertTrue(make_student("brian@example.com", OTHER_COMPANY).name.startswith(f"STU-_TC1-{year}-"))

	def test_company_comes_from_the_user_default(self):
		make_user("student-default@example.com", ["Academics User"])
		frappe.defaults.set_user_default("company", OTHER_COMPANY, "student-default@example.com")

		frappe.set_user("student-default@example.com")
		self.assertEqual(make_student("chen@example.com", company=None).company, OTHER_COMPANY)

	def test_company_never_changes(self):
		student = make_student("dana@example.com")
		student.company = OTHER_COMPANY
		self.assertRaises(frappe.CannotChangeConstantError, student.save)

	# details

	def test_full_name_is_built_from_its_parts(self):
		student = make_student(
			"eve@example.com", first_name=" Eve ", middle_name="Wanjiru", last_name="Otieno"
		)
		self.assertEqual(student.student_name, "Eve Wanjiru Otieno")

	def test_dates_must_be_in_order(self):
		tomorrow = add_days(today(), 1)
		for values in (
			{"date_of_birth": tomorrow},
			{"date_of_birth": "2010-01-01", "joining_date": "2009-01-01"},
			{"joining_date": "2026-01-01", "date_of_leaving": "2025-12-31"},
		):
			with self.subTest(values=values):
				self.assertRaises(frappe.ValidationError, make_student, "dates@example.com", **values)

	def test_a_guardian_is_added_once(self):
		guardian = frappe.get_doc({"doctype": "Guardian", "guardian_name": "Grace"}).insert().name
		rows = [{"guardian": guardian, "relation": "Mother"}] * 2
		self.assertRaises(frappe.ValidationError, make_student, "twice@example.com", guardians=rows)

	# person, portal user and customer

	def test_a_contact_is_created_for_the_person(self):
		student = make_student("faith@example.com", mobile_no="+254700000001")
		contact = frappe.get_doc("Contact", student.contact)
		self.assertTrue(contact.has_link("Student", student.name))
		self.assertEqual((contact.email_id, contact.mobile_no), ("faith@example.com", "+254700000001"))
		self.assertEqual(contact.user, student.user)

	def test_portal_user_is_created_by_default(self):
		student = make_student("george@example.com")
		user = frappe.get_doc("User", student.user)
		self.assertEqual((user.name, user.user_type), ("george@example.com", "Website User"))
		self.assertIn("Student", frappe.get_roles(user.name))

	def test_email_is_mandatory_when_portal_users_are_created(self):
		self.assertRaises(frappe.MandatoryError, make_student, None)

	def test_no_portal_user_when_the_institution_says_no(self):
		set_institution_profile(create_student_user="No")
		student = make_student(None)
		self.assertFalse(student.user)

	def test_company_setting_overrides_the_site(self):
		set_institution_profile(create_student_user="No")
		make_institution_settings(company=COMPANY, create_student_user="Yes")
		self.assertTrue(make_student("hawa@example.com").user)
		self.assertFalse(make_student("hawa@example.com", OTHER_COMPANY).user)

	def test_email_of_another_user_is_rejected(self):
		make_user("staff-member@example.com", ["Academics User"])
		self.assertRaisesRegex(
			frappe.ValidationError, "already has Email Address", make_student, "staff-member@example.com"
		)

	def test_email_is_used_once_per_company(self):
		set_institution_profile(create_student_user="No")
		make_student("ian@example.com")
		self.assertRaisesRegex(
			frappe.ValidationError, "already used by Student", make_student, "ian@example.com"
		)

	def test_same_person_at_two_institutions_shares_contact_and_user(self):
		first = make_student("joy@example.com")
		second = make_student("joy@example.com", OTHER_COMPANY, contact=first.contact)

		self.assertEqual((second.contact, second.user), (first.contact, first.user))
		contact = frappe.get_doc("Contact", first.contact)
		self.assertTrue(contact.has_link("Student", first.name))
		self.assertTrue(contact.has_link("Student", second.name))
		# each institution bills the student separately
		self.assertNotEqual(first.customer, second.customer)

	def test_a_person_is_one_student_per_company(self):
		first = make_student("kim@example.com")
		self.assertRaisesRegex(
			frappe.ValidationError,
			"is already Student",
			make_student,
			"kim2@example.com",
			contact=first.contact,
		)

	def test_customer_is_created_and_follows_the_student(self):
		student = make_student("lena@example.com")
		self.assertEqual(student.customer_group, "Student")
		self.assertEqual(frappe.db.get_value("Customer", student.customer, "customer_name"), "Test Student")

		student.first_name = "Lena"
		student.enabled = 0
		student.save()
		self.assertEqual(
			frappe.db.get_value("Customer", student.customer, ["customer_name", "disabled"]),
			("Lena Student", 1),
		)

	def test_disabled_student_is_stopped(self):
		student = make_student("mo@example.com")
		validate_active_student(student.name)
		student.db_set("enabled", 0)
		self.assertRaises(frappe.ValidationError, validate_active_student, student.name)

	def test_address_shows_on_the_form(self):
		student = make_student("nia@example.com")
		frappe.get_doc(
			{
				"doctype": "Address",
				"address_title": "Nia",
				"address_line1": "Moi Avenue",
				"city": "Nairobi",
				"country": "Kenya",
				"links": [{"link_doctype": "Student", "link_name": student.name}],
			}
		).insert()

		student.run_method("onload")
		self.assertEqual([a.address_line1 for a in student.get_onload().addr_list], ["Moi Avenue"])
