# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

from frappe.model.document import Document

from education.education.company import set_company
from education.education.profile import COMPANY_KEYS, EXAM_ELIGIBILITY_KEYS, clear_profile_cache


class InstitutionSettings(Document):
	def before_insert(self):
		set_company(self)

	def on_update(self):
		clear_profile_cache()

	def on_trash(self):
		clear_profile_cache()

	def get_overrides(self) -> dict:
		"""The rules this Company overrides. Blank fields are not overrides."""
		overrides = {key: self.get(key) for key in COMPANY_KEYS if self.get(key)}
		if self.override_exam_eligibility:
			overrides.update({key: self.get(key) for key in EXAM_ELIGIBILITY_KEYS})
		return overrides
