# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from education.education.academic_calendar import (
	OVERLAPPING_PERIOD_TYPES,
	validate_dates,
	validate_start_within_year,
)
from education.education.company import append_company_abbr
from education.education.profile import get_profile


class AcademicPeriod(Document):
	"""A term, semester, trimester, quarter or module of an academic year.

	The Company comes from the academic year.
	"""

	def before_insert(self):
		if not self.period_type:
			self.period_type = get_profile(company=self.company).period_type

	def autoname(self):
		# "Term 1" repeats every year, so the name carries the year: "2026/27 Term 1 - UON"
		year_name = frappe.db.get_value("Academic Year", self.academic_year, "academic_year_name")
		self.name = append_company_abbr(f"{year_name} {self.academic_period_name.strip()}", self.company)

	def validate(self):
		validate_dates(self)
		validate_start_within_year(self)
		self.validate_sequence()
		self.validate_overlap()

	def validate_sequence(self):
		duplicate = frappe.db.exists(
			"Academic Period",
			{
				"academic_year": self.academic_year,
				"period_type": self.period_type,
				"sequence": self.sequence,
				"name": ("!=", self.name),
			},
		)
		if duplicate:
			frappe.throw(
				_("{0} already has sequence {1} for the {2} periods of this year.").format(
					frappe.bold(duplicate), self.sequence, _(self.period_type)
				),
				title=_("Duplicate Sequence"),
			)

	def validate_overlap(self):
		"""Periods of one type and Company must not overlap, so a date has one period,
		except types whose periods run side by side."""
		if self.period_type in OVERLAPPING_PERIOD_TYPES:
			return
		overlap = frappe.db.exists(
			"Academic Period",
			{
				"company": self.company,
				"period_type": self.period_type,
				"start_date": ("<=", self.end_date),
				"end_date": (">=", self.start_date),
				"name": ("!=", self.name),
			},
		)
		if overlap:
			frappe.throw(
				_("The dates overlap {0}, another {1} period of this Company.").format(
					frappe.bold(overlap), _(self.period_type)
				),
				title=_("Overlapping Periods"),
			)
