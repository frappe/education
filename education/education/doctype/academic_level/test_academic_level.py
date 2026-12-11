# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase


class TestAcademicLevel(IntegrationTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def test_levels_form_a_ladder(self):
		year_2 = make_academic_level("Level Test Year 2", 2)
		year_1 = make_academic_level("Level Test Year 1", 1, next_level=year_2.name)
		self.assertEqual(year_1.next_level, year_2.name)

	def test_last_level_has_no_next_level(self):
		self.assertIsNone(make_academic_level("Level Test Year 4", 4).next_level)

	def test_level_cannot_be_its_own_next_level(self):
		level = make_academic_level("Level Test Grade 7", 7)
		level.next_level = level.name
		self.assertRaises(frappe.ValidationError, level.save)

	def test_next_level_must_have_a_higher_sequence(self):
		year_1 = make_academic_level("Level Test Year 1", 1)
		self.assertRaises(
			frappe.ValidationError, make_academic_level, "Level Test Year 2", 2, next_level=year_1.name
		)
		# an equal sequence could loop too
		self.assertRaises(
			frappe.ValidationError, make_academic_level, "Level Test Year 1b", 1, next_level=year_1.name
		)

	def test_sequence_cannot_drop_below_a_previous_level(self):
		year_2 = make_academic_level("Level Test Year 2", 2)
		make_academic_level("Level Test Year 1", 1, next_level=year_2.name)
		year_2.sequence = 1
		self.assertRaises(frappe.ValidationError, year_2.save)

	def test_sequence_cannot_rise_to_its_next_level(self):
		year_2 = make_academic_level("Level Test Year 2", 2)
		year_1 = make_academic_level("Level Test Year 1", 1, next_level=year_2.name)
		year_1.sequence = 3
		self.assertRaises(frappe.ValidationError, year_1.save)

	def test_sequence_cannot_be_negative(self):
		self.assertRaises(frappe.ValidationError, make_academic_level, "Level Test Minus", -1)

	def test_level_that_leads_to_another_cannot_be_deleted(self):
		year_2 = make_academic_level("Level Test Year 2", 2)
		make_academic_level("Level Test Year 1", 1, next_level=year_2.name)
		self.assertRaises(frappe.LinkExistsError, year_2.delete)

	def test_rename_updates_the_ladder(self):
		year_2 = make_academic_level("Level Test Year 2", 2)
		year_1 = make_academic_level("Level Test Year 1", 1, next_level=year_2.name)
		frappe.rename_doc("Academic Level", year_2.name, "Level Test Second Year")
		self.assertEqual(
			frappe.db.get_value("Academic Level", year_1.name, "next_level"), "Level Test Second Year"
		)


def make_academic_level(name, sequence, **values):
	return frappe.get_doc(
		{"doctype": "Academic Level", "academic_level_name": name, "sequence": sequence, **values}
	).insert()
