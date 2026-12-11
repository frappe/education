# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	ProfileTestCase,
	make_program,
	make_qualification_level,
)

# The tests make their own records; the test records of Company pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company"]


class TestQualificationLevel(ProfileTestCase):
	def test_named_after_its_name(self):
		level = make_qualification_level("Level Test Diploma", 5)
		self.assertEqual(level.name, "Level Test Diploma")

	def test_names_are_unique(self):
		make_qualification_level("Level Test Diploma", 5)
		self.assertRaises(
			frappe.DuplicateEntryError,
			frappe.get_doc(
				{
					"doctype": "Qualification Level",
					"qualification_level_name": "Level Test Diploma",
					"sequence": 5,
				}
			).insert,
		)

	def test_sequence_cannot_be_negative(self):
		self.assertRaises(frappe.ValidationError, make_qualification_level, "Level Test Minus", -1)

	def test_shared_by_every_company(self):
		level = make_qualification_level("Level Test Bachelor", 6)
		first = make_program("Level Test BSc", COMPANY, qualification_level=level.name)
		second = make_program("Level Test BSc", OTHER_COMPANY, qualification_level=level.name)
		self.assertEqual(first.qualification_level, second.qualification_level)

	def test_level_used_by_a_program_cannot_be_deleted(self):
		level = make_qualification_level("Level Test Bachelor", 6)
		make_program(qualification_level=level.name)
		self.assertRaises(frappe.LinkExistsError, level.delete)

	def test_rename_updates_programs(self):
		level = make_qualification_level("Level Test Bachelor", 6)
		program = make_program(qualification_level=level.name)
		frappe.rename_doc("Qualification Level", level.name, "Level Test Degree")
		self.assertEqual(
			frappe.db.get_value("Program", program.name, "qualification_level"), "Level Test Degree"
		)
