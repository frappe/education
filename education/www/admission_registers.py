import frappe
from frappe import _
from frappe.utils import today

no_cache = 1


def get_context(context):
	context.title = _("Admissions")
	context.registers = frappe.get_all(
		"Admission Register",
		filters={"docstatus": 1, "end_date": [">=", today()]},
		fields=["name", "title", "route", "status", "academic_year", "start_date", "end_date"],
		order_by="start_date asc",
	)
