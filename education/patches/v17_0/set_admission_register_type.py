import frappe


def execute():
	"""Mark existing Admission Registers as new intakes, which is what they all were."""
	if not frappe.db.has_column("Admission Register", "register_type"):
		return

	register = frappe.qb.DocType("Admission Register")
	(
		frappe.qb.update(register)
		.set(register.register_type, "New Intake")
		.where(register.register_type.isnull() | (register.register_type == ""))
	).run()
