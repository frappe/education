# Copyright (c) 2015, Frappe Technologies and Contributors
# See license.txt

import frappe

from education.education.doctype.guardian.guardian import invite_guardian
from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	ProfileTestCase,
	make_student,
	make_user,
)

# The tests make their own records; these test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company", "Customer", "Customer Group", "Contact", "User", "Student"]


def make_guardian(name="Grace Wanjiru", **values):
	return frappe.get_doc({"doctype": "Guardian", "guardian_name": name, **values}).insert()


def add_child(guardian, email, company, relation="Mother"):
	return make_student(email, company, guardians=[{"guardian": guardian, "relation": relation}])


class TestGuardian(ProfileTestCase):
	def test_guardian_has_no_company(self):
		self.assertIsNone(frappe.get_meta("Guardian").get_field("company"))

	def test_children_of_every_company_are_listed(self):
		guardian = make_guardian().name
		first = add_child(guardian, "child-one@example.com", COMPANY)
		second = add_child(guardian, "child-two@example.com", OTHER_COMPANY, relation="Guardian")

		doc = frappe.get_doc("Guardian", guardian)
		doc.run_method("onload")
		self.assertEqual(
			{(row.student, row.company, row.relation) for row in doc.students},
			{(first.name, COMPANY, "Mother"), (second.name, OTHER_COMPANY, "Guardian")},
		)

	def test_children_are_not_stored_on_the_guardian(self):
		guardian = make_guardian().name
		add_child(guardian, "child-three@example.com", COMPANY)
		doc = frappe.get_doc("Guardian", guardian)
		doc.run_method("onload")
		doc.save()
		self.assertFalse(frappe.db.exists("Guardian Student", {"parent": guardian}))

	# portal invitation

	def test_invite_creates_a_portal_user(self):
		guardian = make_guardian(email_id="grace@example.com")
		user = invite_guardian(guardian.name)

		self.assertEqual(frappe.db.get_value("Guardian", guardian.name, "user"), user)
		self.assertEqual(frappe.db.get_value("User", user, "user_type"), "Website User")
		self.assertIn("Guardian", frappe.get_roles(user))
		self.assertFalse(frappe.db.get_value("Role", "Guardian", "desk_access"))

	def test_invite_links_the_user_with_that_email(self):
		existing = make_user("parent-staff@example.com", ["Academics User"]).name
		guardian = make_guardian(email_id="parent-staff@example.com")
		self.assertEqual(invite_guardian(guardian.name), existing)
		self.assertIn("Guardian", frappe.get_roles(existing))

	def test_invite_needs_an_email(self):
		guardian = make_guardian()
		self.assertRaises(frappe.ValidationError, invite_guardian, guardian.name)

	# visibility across Companies

	def test_staff_see_the_guardians_of_their_company(self):
		own = make_guardian("Own Guardian").name
		other = make_guardian("Other Guardian").name
		new = make_guardian("New Guardian").name
		add_child(own, "own-child@example.com", COMPANY)
		add_child(other, "other-child@example.com", OTHER_COMPANY)
		make_user("guardian-staff@example.com", ["Academics User"], company=COMPANY)

		frappe.set_user("guardian-staff@example.com")
		visible = frappe.get_list("Guardian", pluck="name", limit=0)
		self.assertIn(own, visible)
		self.assertIn(new, visible)
		self.assertNotIn(other, visible)
		self.assertFalse(frappe.has_permission("Guardian", "read", other))
		self.assertTrue(frappe.has_permission("Guardian", "read", own))

	def test_group_staff_see_every_guardian(self):
		guardians = [make_guardian(f"Guardian {i}").name for i in range(2)]
		add_child(guardians[0], "group-one@example.com", COMPANY)
		add_child(guardians[1], "group-two@example.com", OTHER_COMPANY)
		make_user("guardian-group@example.com", ["Academics User"])

		frappe.set_user("guardian-group@example.com")
		self.assertTrue(set(guardians) <= set(frappe.get_list("Guardian", pluck="name", limit=0)))
