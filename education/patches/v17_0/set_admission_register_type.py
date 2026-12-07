import frappe


def execute():
	"""Registers made before register types existed were all intakes for new applicants."""
	frappe.db.set_value(
		"Admission Register",
		{"register_type": ("is", "not set")},
		"register_type",
		"New Intake",
		update_modified=False,
	)
