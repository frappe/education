# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.profile_testing import ProfileTestCase, make_unit_category, make_user

# The tests make their own records; these test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company"]


def insert_category(name):
	return frappe.get_doc({"doctype": "Unit Category", "category_name": name}).insert()


class TestUnitCategory(ProfileTestCase):
	def test_named_after_the_category(self):
		self.assertEqual(insert_category("Core Test").name, "Core Test")

	def test_name_is_unique(self):
		insert_category("Elective Test")
		self.assertRaises(frappe.DuplicateEntryError, insert_category, "Elective Test")

	def test_one_list_for_every_company(self):
		self.assertIsNone(frappe.get_meta("Unit Category").get_field("company"))

	def test_academics_user_may_only_read(self):
		category = make_unit_category("General Test").name
		make_user("category-academics@example.com", ["Academics User"])

		frappe.set_user("category-academics@example.com")
		self.assertTrue(frappe.has_permission("Unit Category", "read", category))
		self.assertRaises(frappe.PermissionError, insert_category, "Academics Category")
