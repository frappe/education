# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Names of the pluggable engines, registered through the `education_engines` hook.

Each hook key is a setting fieldname, such as `assessment_engine`, and holds a list of
engine names. Another app adds an engine by listing its name under the same key.
Engine classes are not attached to these names yet.
"""

import frappe
from frappe import _


def get_engine_options() -> dict[str, list[str]]:
	"""Registered engine names by setting, without duplicates."""
	options = frappe.get_hooks("education_engines") or {}
	return {setting: list(dict.fromkeys(names)) for setting, names in options.items()}


def validate_engine_fields(doc):
	"""Throw if an engine setting on the document names an engine that no app registers."""
	for setting, names in get_engine_options().items():
		value = doc.get(setting)
		if value and value not in names:
			frappe.throw(
				_("{0} {1} is not a registered engine. Choose one of: {2}").format(
					_(doc.meta.get_label(setting)), frappe.bold(value), ", ".join(names)
				),
				title=_("Unknown Engine"),
			)
