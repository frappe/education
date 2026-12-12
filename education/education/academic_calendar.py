# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Academic years, periods and intakes of each Company, and the periods a Program uses.

A Program uses the periods of its own period type, read through `get_profile()`, so a
Program that overrides the period type gets other periods than its Company's default.
"""

import frappe
from frappe import _
from frappe.utils import getdate

from education.education.profile import get_profile

# Periods of these types may overlap, because continuous intakes run modules side by side.
OVERLAPPING_PERIOD_TYPES = ("Module", "Rolling")


def validate_dates(doc):
	if getdate(doc.end_date) < getdate(doc.start_date):
		frappe.throw(
			_("End Date {0} cannot be before Start Date {1}.").format(
				frappe.bold(frappe.format(doc.end_date, "Date")),
				frappe.bold(frappe.format(doc.start_date, "Date")),
			),
			title=_("Invalid Dates"),
		)


def validate_start_within_year(doc):
	"""The start date must fall within the academic year. The end date may be later,
	so a module or an intake that starts late in the year can finish in the next one."""
	year = frappe.db.get_value("Academic Year", doc.academic_year, ["start_date", "end_date"], as_dict=True)
	if not year.start_date <= getdate(doc.start_date) <= year.end_date:
		frappe.throw(
			_("Start Date {0} must fall within Academic Year {1}, from {2} to {3}.").format(
				frappe.bold(frappe.format(doc.start_date, "Date")),
				frappe.bold(doc.academic_year),
				frappe.format(year.start_date, "Date"),
				frappe.format(year.end_date, "Date"),
			),
			title=_("Invalid Dates"),
		)


def get_current_period(program: str, date=None) -> str | None:
	"""The period of the Program's type that the date falls in, today by default.

	Where periods of the type may overlap, the one that started last.
	"""
	profile = get_profile(program)
	if not profile.period_type:
		return None
	date = getdate(date)
	periods = frappe.get_all(
		"Academic Period",
		filters={
			"company": profile.company,
			"period_type": profile.period_type,
			"start_date": ("<=", date),
			"end_date": (">=", date),
		},
		order_by="start_date desc",
		pluck="name",
		limit=1,
	)
	return periods[0] if periods else None


def get_program_periods(program: str, academic_year: str) -> list[str]:
	"""The periods of the Program's type in an academic year, in sequence order."""
	profile = get_profile(program)
	if not profile.period_type:
		return []
	return frappe.get_all(
		"Academic Period",
		filters={
			"company": profile.company,
			"academic_year": academic_year,
			"period_type": profile.period_type,
		},
		order_by="sequence asc, start_date asc",
		pluck="name",
	)
