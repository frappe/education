# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.profile_testing import ProfileTestCase, make_study_mode, make_user

# The tests make their own records; these test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company"]


def insert_study_mode(name):
	return frappe.get_doc({"doctype": "Study Mode", "study_mode_name": name}).insert()


class TestStudyMode(ProfileTestCase):
	def test_named_after_the_study_mode(self):
		self.assertEqual(insert_study_mode("Weekend Test").name, "Weekend Test")

	def test_name_is_unique(self):
		insert_study_mode("Evening Test")
		self.assertRaises(frappe.DuplicateEntryError, insert_study_mode, "Evening Test")

	def test_one_list_for_every_company(self):
		self.assertIsNone(frappe.get_meta("Study Mode").get_field("company"))

	def test_academics_user_may_only_read(self):
		study_mode = make_study_mode("Online Test").name
		make_user("study-mode-academics@example.com", ["Academics User"])

		frappe.set_user("study-mode-academics@example.com")
		self.assertTrue(frappe.has_permission("Study Mode", "read", study_mode))
		self.assertRaises(frappe.PermissionError, insert_study_mode, "Academics Study Mode")
