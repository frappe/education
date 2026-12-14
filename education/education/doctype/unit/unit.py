# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from education.education.company import append_company_abbr, set_company


class Unit(Document):
	"""A unit taught and assessed by one Company."""

	def before_insert(self):
		set_company(self)

	def autoname(self):
		# Companies may each teach a unit with the same code
		self.name = append_company_abbr(self.unit_code, self.company)
