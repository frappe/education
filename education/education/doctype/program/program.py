# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from education.education.company import set_default_company
from education.education.profile import PROGRAM_KEYS, clear_profile_cache
from education.engines.registry import get_engine_options, validate_engine_fields


class Program(Document):
	def onload(self):
		self.set_onload("engine_options", get_engine_options())

	def before_insert(self):
		set_default_company(self)

	def autoname(self):
		# Companies may run programs with the same name, as with ERPNext cost centers.
		# Without a Company the mandatory check stops the insert.
		name = self.program_name.strip()
		abbr = self.company and frappe.get_cached_value("Company", self.company, "abbr")
		self.name = f"{name} - {abbr}" if abbr else name

	def validate(self):
		validate_engine_fields(self)

	def on_update(self):
		clear_profile_cache()

	def on_trash(self):
		clear_profile_cache()

	def after_rename(self, old, new, merge=False):
		clear_profile_cache()

	def get_overrides(self) -> dict:
		"""The rules this Program overrides. Blank fields are not overrides."""
		return {key: self.get(key) for key in PROGRAM_KEYS if self.get(key)}
