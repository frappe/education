# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class AcademicLevel(Document):
	"""A stage within a program. Levels form ladders through next_level.

	A next level always has a higher sequence, so a ladder can never loop.
	"""

	def validate(self):
		self.validate_next_level()
		self.validate_previous_levels()

	def validate_next_level(self):
		if not self.next_level:
			return
		if self.next_level == self.name:
			frappe.throw(_("An Academic Level cannot be its own next level."), title=_("Invalid Next Level"))

		next_sequence = frappe.db.get_value("Academic Level", self.next_level, "sequence")
		if next_sequence <= self.sequence:
			frappe.throw(
				_("Next Level {0} must have a sequence higher than {1}.").format(
					frappe.bold(self.next_level), self.sequence
				),
				title=_("Invalid Next Level"),
			)

	def validate_previous_levels(self):
		"""A changed sequence must stay above every level that leads to this one."""
		if self.is_new():
			return
		previous = frappe.get_all(
			"Academic Level",
			filters={"next_level": self.name, "sequence": (">=", self.sequence)},
			pluck="name",
		)
		if previous:
			frappe.throw(
				_(
					"Sequence {0} must be higher than the sequence of every level that leads to this one: {1}."
				).format(self.sequence, ", ".join(frappe.bold(name) for name in previous)),
				title=_("Invalid Sequence"),
			)
