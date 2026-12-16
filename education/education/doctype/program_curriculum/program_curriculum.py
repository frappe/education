# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""A program's units, credits and completion totals, in versions.

Each cohort follows one version, so a later change goes into a new version and earlier
cohorts keep the rules they joined under. A version locks once a cohort or an enrollment
first follows it.
"""

from collections import defaultdict

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr, flt, getdate, today

from education.education.company import append_company_abbr

CLASSIFICATION = "Classification"

# What a locked curriculum keeps. Disabled and the description may still change.
LOCKED_FIELDS = (
	"program",
	"effective_from",
	"total_credits_required",
	"min_credits_per_period",
	"max_credits_per_period",
	"classification_scale",
)
LOCKED_TABLES = {
	"units": ("unit", "academic_level", "period", "unit_category", "credits"),
	"category_minimums": ("unit_category", "minimum_credits"),
}


class ProgramCurriculumLockedError(frappe.ValidationError):
	pass


class ProgramCurriculum(Document):
	def before_insert(self):
		self.locked = 0
		if self.previous_version:
			self.follow_previous_version()
		self.version = get_latest_version(self.program) + 1

	def autoname(self):
		# each Company may have a curriculum of the same name
		self.name = append_company_abbr(self.curriculum_name, self.company)

	def validate(self):
		self.keep_locked_curriculum()
		self.validate_classification_scale()
		self.validate_credit_load()
		self.validate_units()
		self.validate_category_minimums()
		self.warn_of_unreachable_credits()

	def on_trash(self):
		if self.locked:
			frappe.throw(
				_(
					"Program Curriculum {0} is locked because cohorts follow it, so it cannot be deleted."
				).format(frappe.bold(self.name)),
				ProgramCurriculumLockedError,
			)

	@frappe.whitelist(methods=["POST"])
	def create_new_version(self, curriculum_name: str, effective_from: str | None = None) -> str:
		"""Copy this curriculum into a new version, which starts unlocked under a name of its own."""
		new_version = frappe.copy_doc(self)
		new_version.curriculum_name = curriculum_name
		new_version.previous_version = self.name
		new_version.effective_from = effective_from or today()
		new_version.insert()
		return new_version.name

	def follow_previous_version(self):
		previous = frappe.db.get_value(
			"Program Curriculum",
			self.previous_version,
			["curriculum_name", "program", "effective_from"],
			as_dict=True,
		)
		if getdate(self.effective_from) <= getdate(previous.effective_from):
			frappe.throw(
				_("The new version must take effect after {0}, the date of {1}.").format(
					frappe.format(previous.effective_from, "Date"), frappe.bold(self.previous_version)
				)
			)
		if normalize_text(self.curriculum_name) == normalize_text(previous.curriculum_name):
			frappe.throw(
				_("Give the new version a name of its own, such as {0}.").format(
					frappe.bold(f"{previous.curriculum_name} {getdate(self.effective_from).year}")
				)
			)
		self.program = previous.program

	def keep_locked_curriculum(self):
		before = self.get_doc_before_save()
		if not before or not before.locked:
			return
		self.locked = 1
		changed = [
			self.meta.get_label(fieldname)
			for fieldname in LOCKED_FIELDS
			if normalize(self, fieldname) != normalize(before, fieldname)
		]
		changed.extend(
			self.meta.get_label(table)
			for table, fieldnames in LOCKED_TABLES.items()
			if get_rows(self, table, fieldnames) != get_rows(before, table, fieldnames)
		)
		if changed:
			frappe.throw(
				_(
					"Program Curriculum {0} is locked because cohorts follow it, so {1} cannot change. Create a new version instead."
				).format(frappe.bold(self.name), ", ".join(_(label) for label in changed)),
				ProgramCurriculumLockedError,
			)

	def validate_classification_scale(self):
		if not self.classification_scale or not self.has_value_changed("classification_scale"):
			return
		scale_type, disabled = frappe.db.get_value(
			"Grading Scale", self.classification_scale, ["scale_type", "disabled"]
		)
		if scale_type != CLASSIFICATION:
			frappe.throw(
				_("Classification Scale {0} is a {1} scale. Pick a scale of type {2}.").format(
					frappe.bold(self.classification_scale), _(scale_type), _(CLASSIFICATION)
				)
			)
		if disabled:
			frappe.throw(_("Grading Scale {0} is disabled.").format(frappe.bold(self.classification_scale)))

	def validate_credit_load(self):
		minimum, maximum = flt(self.min_credits_per_period), flt(self.max_credits_per_period)
		if maximum and minimum > maximum:
			frappe.throw(
				_("The Minimum Credits per Period must not be above the Maximum Credits per Period.")
			)

	def validate_units(self):
		self.set_default_credits()
		seen = set()
		for row in self.units:
			key = (row.unit, row.academic_level)
			if key in seen:
				frappe.throw(
					_("Row {0}: Unit {1} is already listed for Academic Level {2}.").format(
						row.idx, frappe.bold(row.unit), frappe.bold(row.academic_level)
					)
				)
			seen.add(key)

	def set_default_credits(self):
		"""A blank Credits cell takes the unit's default credits. A 0 entered by the user stays."""
		blank = [row for row in self.units if row.credits is None and row.unit]
		if not blank:
			return
		defaults = dict(
			frappe.get_all(
				"Unit",
				filters={"name": ("in", list({row.unit for row in blank}))},
				fields=["name", "credits"],
				as_list=True,
			)
		)
		for row in blank:
			row.credits = flt(defaults.get(row.unit))

	def validate_category_minimums(self):
		seen = set()
		for row in self.category_minimums:
			if row.unit_category in seen:
				frappe.throw(
					_("Row {0}: Category {1} is listed more than once.").format(
						row.idx, frappe.bold(row.unit_category)
					)
				)
			seen.add(row.unit_category)

		total_minimums = sum(flt(row.minimum_credits) for row in self.category_minimums)
		if self.total_credits_required and total_minimums > flt(self.total_credits_required):
			frappe.throw(
				_(
					"The category minimums add up to {0} credits, more than the {1} Total Credits Required."
				).format(format_credits(total_minimums), format_credits(self.total_credits_required))
			)

	def warn_of_unreachable_credits(self):
		"""Warn when the units listed cannot give the credits required. A curriculum may be saved
		while it is still being built."""
		credits = get_unit_credits(self.units)
		messages = []
		available = sum(credits.values())
		if self.total_credits_required and available < flt(self.total_credits_required):
			messages.append(
				_("The units listed give {0} credits, less than the {1} Total Credits Required.").format(
					format_credits(available), format_credits(self.total_credits_required)
				)
			)

		by_category = defaultdict(float)
		for (_unit, category), value in credits.items():
			by_category[category] += value
		for row in self.category_minimums:
			available = by_category[row.unit_category]
			if available < flt(row.minimum_credits):
				messages.append(
					_("The {0} units listed give {1} credits, less than the minimum of {2}.").format(
						frappe.bold(row.unit_category),
						format_credits(available),
						format_credits(row.minimum_credits),
					)
				)

		if messages:
			frappe.msgprint("<br>".join(messages), title=_("Not Enough Units Yet"), indicator="orange")


def get_program_curriculum(program: str, date=None) -> str | None:
	"""The curriculum version a cohort starting on the date follows: the enabled version of the
	program that took effect last by then. None before the first one."""
	curricula = frappe.get_all(
		"Program Curriculum",
		filters={"program": program, "disabled": 0, "effective_from": ("<=", getdate(date))},
		order_by="effective_from desc, version desc",
		pluck="name",
		limit=1,
	)
	return curricula[0] if curricula else None


def get_curriculum_levels(program_curriculum: str) -> list[str]:
	"""The program's levels, from the curriculum, lowest first. The last one is where it ends."""
	doc = frappe.get_cached_doc("Program Curriculum", program_curriculum)
	levels = list({row.academic_level for row in doc.units})
	if not levels:
		return []
	return frappe.get_all(
		"Academic Level",
		filters={"name": ("in", levels)},
		order_by="sequence asc, name asc",
		pluck="name",
	)


def get_curriculum_unit(
	program_curriculum: str, unit: str, academic_level: str | None = None
) -> frappe._dict | None:
	"""The level, period, category and credits of a unit in the curriculum. Without a level,
	the first row of the unit. None when the curriculum does not list it."""
	doc = frappe.get_cached_doc("Program Curriculum", program_curriculum)
	for row in doc.units:
		if row.unit == unit and (not academic_level or row.academic_level == academic_level):
			return frappe._dict(
				unit=row.unit,
				academic_level=row.academic_level,
				period=row.period,
				unit_category=row.unit_category,
				credits=flt(row.credits),
			)
	return None


def lock_program_curriculum(program_curriculum: str):
	"""Called when a cohort or an enrollment first follows the curriculum. It never changes again."""
	if not frappe.db.get_value("Program Curriculum", program_curriculum, "locked"):
		frappe.db.set_value("Program Curriculum", program_curriculum, "locked", 1)
		frappe.clear_document_cache("Program Curriculum", program_curriculum)


def get_latest_version(program: str) -> int:
	versions = frappe.get_all(
		"Program Curriculum", filters={"program": program}, pluck="version", order_by="version desc", limit=1
	)
	return versions[0] if versions else 0


def get_unit_credits(units) -> dict[tuple, float]:
	"""Credits per unit and category. A unit listed at two levels counts once."""
	credits = {}
	for row in units:
		key = (row.unit, row.unit_category)
		credits[key] = max(credits.get(key, 0), flt(row.credits))
	return credits


def get_rows(doc, table, fieldnames) -> list[tuple]:
	return [tuple(normalize(row, fieldname) for fieldname in fieldnames) for row in doc.get(table)]


def normalize(doc, fieldname):
	"""A value comparable between a saved document and one sent from a form."""
	value = doc.get(fieldname)
	fieldtype = doc.meta.get_field(fieldname).fieldtype
	if fieldtype == "Date":
		return getdate(value) if value else None
	if fieldtype in ("Float", "Int", "Check"):
		return flt(value)
	return cstr(value).strip()


def normalize_text(value) -> str:
	return cstr(value).strip().casefold()


def format_credits(value) -> str:
	"""3 and 2.5 rather than 3.000 and 2.500."""
	return f"{flt(value):g}"
