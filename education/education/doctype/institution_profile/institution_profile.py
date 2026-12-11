# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from education.education.profile import clear_profile_cache, get_institution_type
from education.engines.registry import get_engine_options, validate_engine_fields


class InstitutionProfile(Document):
	def onload(self):
		self.set_onload("engine_options", get_engine_options())
		self.set_onload(
			"institution_type_locked", bool(get_institution_type()) and is_institution_type_locked()
		)

	def validate(self):
		validate_engine_fields(self)
		self.validate_institution_type_lock()

	def on_update(self):
		clear_profile_cache()

	def validate_institution_type_lock(self):
		# the saved type, not the one an unsaved Single loads with
		previous_type = get_institution_type()
		if previous_type and previous_type != self.institution_type and is_institution_type_locked():
			frappe.throw(
				_("Institution Type cannot change from {0} because academic records exist.").format(
					frappe.bold(previous_type)
				),
				title=_("Institution Type Locked"),
			)


def is_institution_type_locked() -> bool:
	"""True once any doctype in the `education_academic_record_doctypes` hook has a record."""
	return any(
		frappe.get_all(doctype, limit=1, pluck="name")
		for doctype in frappe.get_hooks("education_academic_record_doctypes")
	)
