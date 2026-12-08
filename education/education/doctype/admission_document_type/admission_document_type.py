# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

from frappe.model.document import Document
from frappe.utils import flt

DEFAULT_FILE_TYPES = ("pdf", "jpg", "jpeg", "png")
DEFAULT_MAX_FILE_SIZE_MB = 5


class AdmissionDocumentType(Document):
	def validate(self):
		if self.allowed_file_types:
			self.allowed_file_types = ",".join(parse_extensions(self.allowed_file_types))

	def get_allowed_extensions(self):
		return parse_extensions(self.allowed_file_types) or DEFAULT_FILE_TYPES

	def get_max_file_size(self):
		"""Max upload size in bytes."""
		return int((flt(self.max_file_size_mb) or DEFAULT_MAX_FILE_SIZE_MB) * 1024 * 1024)


def parse_extensions(value):
	extensions = (ext.strip().lstrip(".").lower() for ext in (value or "").split(","))
	return tuple(dict.fromkeys(ext for ext in extensions if ext))
