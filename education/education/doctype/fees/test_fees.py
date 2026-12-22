# Copyright (c) 2015, Frappe Technologies and Contributors
# See license.txt


import frappe
from frappe.tests.utils import FrappeTestCase


class TestFees(FrappeTestCase):
	def test_fee_structure_fetch_sources_exist(self):
		fees_meta = frappe.get_meta("Fees")
		fs_fields = {df.fieldname for df in frappe.get_meta("Fee Structure").fields}
		sources = [df.fetch_from.split(".")[-1] for df in fees_meta.get_fields_to_fetch("fee_structure")]
		for source in sources:
			self.assertIn(source, fs_fields)
		# this is the bulk read _validate_links runs on save; a missing column raises 1054
		frappe.db.get_value("Fee Structure", "x", sorted(set(sources)), as_dict=True)
