# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

from frappe.model.document import Document
from frappe.utils import cstr


class AdmissionDocumentType(Document):
	"""A kind of document applicants upload, such as a birth certificate."""

	def validate(self):
		extensions = [ext.strip().lstrip(".").lower() for ext in cstr(self.allowed_file_types).split(",")]
		self.allowed_file_types = ", ".join(ext for ext in extensions if ext)
