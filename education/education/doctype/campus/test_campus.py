# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.profile_testing import COMPANY, OTHER_COMPANY, ProfileTestCase, make_campus

# The tests make their own records; these test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company", "Cost Center"]


class TestCampus(ProfileTestCase):
	def test_named_per_company(self):
		self.assertEqual(make_campus("Main Campus", COMPANY).name, "Main Campus - _TC")
		self.assertEqual(make_campus("Main Campus", OTHER_COMPANY).name, "Main Campus - _TC1")

	def test_cost_center_must_share_the_company(self):
		own = frappe.db.get_value("Cost Center", {"company": COMPANY, "is_group": 0})
		other = frappe.db.get_value("Cost Center", {"company": OTHER_COMPANY, "is_group": 0})
		self.assertEqual(make_campus(cost_center=own).cost_center, own)
		self.assertRaisesRegex(
			frappe.ValidationError, "not to Company", make_campus, "Westlands", cost_center=other
		)

	def test_company_never_changes(self):
		campus = make_campus()
		campus.company = OTHER_COMPANY
		self.assertRaises(frappe.CannotChangeConstantError, campus.save)

	def test_address_and_contacts_show_on_the_form(self):
		campus = make_campus(email="westlands@example.com", phone="+254700000002")
		link = [{"link_doctype": "Campus", "link_name": campus.name}]
		frappe.get_doc(
			{
				"doctype": "Address",
				"address_title": "Westlands",
				"address_line1": "Waiyaki Way",
				"city": "Nairobi",
				"country": "Kenya",
				"links": link,
			}
		).insert()
		frappe.get_doc({"doctype": "Contact", "first_name": "Campus Principal", "links": link}).insert()

		campus.run_method("onload")
		onload = campus.get_onload()
		self.assertEqual([a.address_line1 for a in onload.addr_list], ["Waiyaki Way"])
		self.assertEqual([c.first_name for c in onload.contact_list], ["Campus Principal"])
