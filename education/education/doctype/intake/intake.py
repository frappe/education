# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from education.education.academic_calendar import validate_dates, validate_start_within_year
from education.education.company import append_company_abbr


class Intake(Document):
	"""When students join, for every program of the Company. The Company comes from the
	academic year."""

	def autoname(self):
		# Companies may use the same intake name
		self.name = append_company_abbr(self.intake_name, self.company)

	def validate(self):
		validate_dates(self)
		validate_start_within_year(self)
