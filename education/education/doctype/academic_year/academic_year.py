# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from education.education.academic_calendar import validate_dates
from education.education.company import append_company_abbr, set_default_company

# Records whose start date must fall within their academic year.
YEAR_RECORDS = ("Academic Period", "Intake")


class AcademicYear(Document):
	"""A Company's academic year. Years may overlap, so a Company can run programs on
	different calendars, such as a January to December year next to a September one."""

	def before_insert(self):
		set_default_company(self)

	def autoname(self):
		# Companies may use the same year name
		self.name = append_company_abbr(self.academic_year_name, self.company)

	def validate(self):
		validate_dates(self)
		self.validate_records_within_year()

	def validate_records_within_year(self):
		"""Changed dates must still hold the start of every period and intake of the year."""
		if self.is_new():
			return
		start, end = getdate(self.start_date), getdate(self.end_date)
		for doctype in YEAR_RECORDS:
			outside = [
				name
				for name, start_date in frappe.get_all(
					doctype, filters={"academic_year": self.name}, fields=["name", "start_date"], as_list=True
				)
				if not start <= start_date <= end
			]
			if outside:
				frappe.throw(
					_("These {0} records start outside the new dates of the year: {1}.").format(
						_(doctype), ", ".join(frappe.bold(name) for name in outside)
					),
					title=_("Invalid Dates"),
				)
