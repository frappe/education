# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr, flt

NUMERIC_CRITERIA = ("Age", "Previous Score")
NUMERIC_OPERATORS = (">", ">=", "<", "<=")


class AdmissionTemplate(Document):
	"""What an Admission Register asks of applicants: documents, eligibility rules and the
	steps of the admission process."""

	def validate(self):
		self.validate_documents()
		self.validate_rules()
		self.validate_deposit()

	def validate_documents(self):
		seen = set()
		for row in self.required_documents:
			if row.document_type in seen:
				frappe.throw(
					_("Row {0}: {1} is listed more than once.").format(
						row.idx, frappe.bold(row.document_type)
					)
				)
			seen.add(row.document_type)

	def validate_rules(self):
		for row in self.eligibility_rules:
			value = cstr(row.value).strip()
			if row.criterion in NUMERIC_CRITERIA and row.operator not in ("in", "not in"):
				try:
					float(value)
				except ValueError:
					frappe.throw(
						_("Row {0}: the value for {1} must be a number.").format(row.idx, _(row.criterion))
					)
			elif row.operator in NUMERIC_OPERATORS:
				frappe.throw(
					_("Row {0}: {1} can only be compared with =, !=, in or not in.").format(
						row.idx, _(row.criterion)
					)
				)
			row.value = value

	def validate_deposit(self):
		if flt(self.deposit_amount) > 0 and not self.deposit_item:
			frappe.throw(_("Deposit Item is required when there is a deposit."))
		if self.deposit_before_enrolment and flt(self.deposit_amount) <= 0:
			frappe.throw(_("Set a Deposit Amount, or untick Deposit Must Be Paid Before Enrolment."))
