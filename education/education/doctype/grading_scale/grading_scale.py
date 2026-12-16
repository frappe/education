# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Grading scales turn scores into grades, or hold ordered levels or outcomes.

A scale locks once a result uses it, so old results never change. Later changes go into a
new version: a new record with a name of its own, the next version number and a later
effective date, linked to the version before it.
"""

from itertools import pairwise

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, cstr, flt, getdate, today

from education.education.company import append_company_abbr, set_company
from education.education.profile import get_profile

# Scale types whose bands are score ranges. The others list levels or outcomes, best first.
SCORE_TYPES = ("Marks to grade", "Marks to grade points", "Classification")
POINTS_REQUIRED = ("Marks to grade points",)
WITHOUT_POINTS = ("Competence", "Pass/Fail")
NEEDS_FAILING_BAND = ("Competence", "Pass/Fail")

# Scores and band limits are compared at two decimals, as in 69.99 and 70.
PRECISION = 2

# What a locked scale keeps. Disabled and the description may still change.
LOCKED_FIELDS = ("scale_name", "scale_type", "minimum_score", "maximum_score", "effective_from")
BAND_FIELDS = ("grade", "from_score", "to_score", "grade_points", "is_passing", "description")


class GradingScaleLockedError(frappe.ValidationError):
	pass


class GradingScale(Document):
	def before_insert(self):
		set_company(self)
		self.locked = 0
		self.superseded_by = None
		if self.previous_version:
			self.follow_previous_version()
		else:
			self.version = 1

	def autoname(self):
		# each Company may have a scale of the same name
		self.name = append_company_abbr(self.scale_name, self.company)

	def validate(self):
		self.keep_locked_scale()
		self.validate_bands()

	def after_insert(self):
		if self.previous_version:
			frappe.db.set_value("Grading Scale", self.previous_version, "superseded_by", self.name)

	def on_trash(self):
		if self.locked:
			frappe.throw(
				_("Grading Scale {0} is locked because results use it, so it cannot be deleted.").format(
					frappe.bold(self.name)
				),
				GradingScaleLockedError,
			)
		if self.superseded_by:
			frappe.throw(
				_("Delete the newer version {0} first.").format(frappe.bold(self.superseded_by)),
				frappe.LinkExistsError,
			)
		if self.previous_version:
			# the previous version becomes the latest again
			frappe.db.set_value("Grading Scale", self.previous_version, "superseded_by", None)

	@frappe.whitelist(methods=["POST"])
	def create_new_version(self, scale_name: str, effective_from: str | None = None) -> str:
		"""Copy this scale into its next version, which starts unlocked under a name of its own."""
		new_version = frappe.copy_doc(self)
		new_version.scale_name = scale_name
		new_version.previous_version = self.name
		new_version.effective_from = effective_from or today()
		new_version.insert()
		return new_version.name

	def follow_previous_version(self):
		previous = frappe.db.get_value(
			"Grading Scale",
			self.previous_version,
			["scale_name", "company", "version", "effective_from", "superseded_by"],
			as_dict=True,
		)
		if previous.superseded_by:
			frappe.throw(
				_("{0} already has a newer version, {1}. Create the new version from the latest one.").format(
					frappe.bold(self.previous_version), frappe.bold(previous.superseded_by)
				)
			)
		if getdate(self.effective_from) <= getdate(previous.effective_from):
			frappe.throw(
				_("The new version must take effect after {0}, the date of {1}.").format(
					frappe.format(previous.effective_from, "Date"), frappe.bold(self.previous_version)
				)
			)
		if cstr(self.scale_name).strip().casefold() == cstr(previous.scale_name).strip().casefold():
			frappe.throw(
				_("Give the new version a name of its own, such as {0}.").format(
					frappe.bold(f"{previous.scale_name} {getdate(self.effective_from).year}")
				)
			)
		self.company = previous.company
		self.version = previous.version + 1

	def keep_locked_scale(self):
		before = self.get_doc_before_save()
		if not before or not before.locked:
			return
		self.locked = 1
		changed = [
			self.meta.get_label(fieldname)
			for fieldname in LOCKED_FIELDS
			if normalize(self, fieldname) != normalize(before, fieldname)
		]
		if get_band_values(self) != get_band_values(before):
			changed.append(_("Bands"))
		if changed:
			frappe.throw(
				_(
					"Grading Scale {0} is locked because results use it, so {1} cannot change. Create a new version instead."
				).format(frappe.bold(self.name), ", ".join(_(label) for label in changed)),
				GradingScaleLockedError,
			)

	def validate_bands(self):
		self.clear_unused_values()
		self.validate_unique_grades()
		if self.scale_type in SCORE_TYPES:
			self.validate_score_range()
			# list the bands from the highest score down
			self.bands.sort(key=lambda band: flt(band.from_score, PRECISION), reverse=True)
			for idx, band in enumerate(self.bands, start=1):
				band.idx = idx
			self.validate_coverage()
		self.validate_order()
		self.validate_passing_bands()

	def clear_unused_values(self):
		for band in self.bands:
			if self.scale_type not in SCORE_TYPES:
				band.from_score = band.to_score = None
			if self.scale_type in WITHOUT_POINTS:
				band.grade_points = None
			elif self.scale_type in POINTS_REQUIRED and band.grade_points is None:
				self.throw_for_band(
					band, _("Grade Points are required on a {0} scale.").format(_(self.scale_type))
				)

	def validate_unique_grades(self):
		seen = set()
		for band in self.bands:
			grade = cstr(band.grade).strip().casefold()
			if grade in seen:
				self.throw_for_band(
					band, _("Grade {0} appears more than once.").format(frappe.bold(band.grade))
				)
			seen.add(grade)

	def validate_score_range(self):
		minimum, maximum = flt(self.minimum_score, PRECISION), flt(self.maximum_score, PRECISION)
		if minimum >= maximum:
			frappe.throw(_("The Lowest Score must be below the Highest Score."))

		for band in self.bands:
			if band.from_score is None or band.to_score is None:
				self.throw_for_band(band, _("From and To are required."))
			low, high = flt(band.from_score, PRECISION), flt(band.to_score, PRECISION)
			if low > high:
				self.throw_for_band(band, _("From must not be above To."))
			if low < minimum or high > maximum:
				self.throw_for_band(
					band,
					_("The band must lie between {0} and {1}.").format(
						format_score(minimum), format_score(maximum)
					),
				)

	def validate_coverage(self):
		"""The bands, sorted from the highest, must cover the range without gaps or overlaps."""
		lowest, highest = self.bands[-1], self.bands[0]
		if flt(lowest.from_score, PRECISION) != flt(self.minimum_score, PRECISION):
			self.throw_for_band(
				lowest,
				_("The lowest band must start at the Lowest Score, {0}.").format(
					format_score(self.minimum_score)
				),
			)
		if flt(highest.to_score, PRECISION) != flt(self.maximum_score, PRECISION):
			self.throw_for_band(
				highest,
				_("The highest band must end at the Highest Score, {0}.").format(
					format_score(self.maximum_score)
				),
			)

		for higher, lower in pairwise(self.bands):
			gap = flt(flt(higher.from_score) - flt(lower.to_score), PRECISION)
			if gap <= 0:
				frappe.throw(
					_("Bands {0} and {1} overlap.").format(
						frappe.bold(lower.grade), frappe.bold(higher.grade)
					),
					title=_("Overlapping Bands"),
				)
			if gap > get_step(lower.to_score, higher.from_score):
				frappe.throw(
					_(
						"Scores between {0} and {1} have no band. Band {2} must start where band {3} ends."
					).format(
						format_score(lower.to_score),
						format_score(higher.from_score),
						frappe.bold(higher.grade),
						frappe.bold(lower.grade),
					),
					title=_("Gap Between Bands"),
				)

	def validate_order(self):
		"""Better bands may not have fewer points, and a failing band may not sit above a passing one."""
		for better, worse in pairwise(self.bands):
			if flt(better.grade_points) < flt(worse.grade_points):
				frappe.throw(
					_("Band {0} is better than band {1}, so it may not have fewer Grade Points.").format(
						frappe.bold(better.grade), frappe.bold(worse.grade)
					)
				)
			if worse.is_passing and not better.is_passing:
				frappe.throw(
					_("Band {0} fails, so it may not be better than band {1}, which passes.").format(
						frappe.bold(better.grade), frappe.bold(worse.grade)
					)
				)

	def validate_passing_bands(self):
		if not any(band.is_passing for band in self.bands):
			frappe.throw(_("At least one band must pass."))
		if self.scale_type in NEEDS_FAILING_BAND and all(band.is_passing for band in self.bands):
			frappe.throw(_("A {0} scale needs a band that does not pass.").format(_(self.scale_type)))

	def throw_for_band(self, band, message):
		frappe.throw(_("Row {0} ({1}): {2}").format(band.idx, frappe.bold(band.grade), message))


def get_band(grading_scale: str, score: float) -> frappe._dict:
	"""The band a score falls in: the one with the highest From that the score reaches."""
	scale = frappe.get_cached_doc("Grading Scale", grading_scale)
	if scale.scale_type not in SCORE_TYPES:
		frappe.throw(
			_("Grading Scale {0} lists levels, not score bands.").format(frappe.bold(grading_scale)),
			title=_("Wrong Scale Type"),
		)
	score = flt(score)
	if score < flt(scale.minimum_score) or score > flt(scale.maximum_score):
		frappe.throw(
			_("Score {0} is outside the range of Grading Scale {1}, {2} to {3}.").format(
				format_score(score),
				frappe.bold(grading_scale),
				format_score(scale.minimum_score),
				format_score(scale.maximum_score),
			)
		)
	for band in sorted(scale.bands, key=lambda band: flt(band.from_score), reverse=True):
		if score >= flt(band.from_score):
			return get_band_details(band)


def get_level(grading_scale: str, grade: str) -> frappe._dict:
	"""The band of a level or outcome chosen by grade, such as EE or Competent."""
	scale = frappe.get_cached_doc("Grading Scale", grading_scale)
	wanted = cstr(grade).strip().casefold()
	for band in scale.bands:
		if cstr(band.grade).strip().casefold() == wanted:
			return get_band_details(band)
	frappe.throw(
		_("Grading Scale {0} has no grade {1}.").format(frappe.bold(grading_scale), frappe.bold(grade))
	)


def lock_grading_scale(grading_scale: str):
	"""Called when a result first uses the scale. A locked scale never changes again."""
	if not frappe.db.get_value("Grading Scale", grading_scale, "locked"):
		frappe.db.set_value("Grading Scale", grading_scale, "locked", 1)
		frappe.clear_document_cache("Grading Scale", grading_scale)


def get_effective_version(grading_scale: str, date=None) -> str:
	"""The version of a scale in effect on a date: the latest one that started by then.

	Before the first version starts, the first version.
	"""
	versions = get_versions(grading_scale)
	date = getdate(date)
	for version in versions:
		if getdate(version.effective_from) <= date:
			return version.name
	return versions[-1].name


def get_versions(grading_scale: str) -> list[frappe._dict]:
	"""Every version of a scale, newest first, following the links between versions."""
	name = grading_scale
	while newer := frappe.db.get_value("Grading Scale", name, "superseded_by"):
		name = newer

	versions = []
	while name:
		version = frappe.db.get_value(
			"Grading Scale", name, ["name", "effective_from", "previous_version"], as_dict=True
		)
		versions.append(version)
		name = version.previous_version
	return versions


def get_default_grading_scale(
	program: str | None = None, company: str | None = None, date=None
) -> str | None:
	"""The Company's default scale, in the version in effect on the date."""
	grading_scale = get_profile(program, company).grading_scale
	return get_effective_version(grading_scale, date) if grading_scale else None


def get_band_details(band) -> frappe._dict:
	return frappe._dict(
		grade=band.grade,
		grade_points=flt(band.grade_points),
		is_passing=cint(band.is_passing),
		description=band.description,
	)


def get_step(*values) -> float:
	"""The smallest gap that still lets two bands touch: 1 for 59 and 60, 0.01 for 59.99 and 60."""
	return 10 ** -max(count_decimals(value) for value in values)


def count_decimals(value) -> int:
	value = flt(value, PRECISION)
	for decimals in range(PRECISION):
		scaled = value * 10**decimals
		if abs(scaled - round(scaled)) < 1e-9:
			return decimals
	return PRECISION


def get_band_values(doc) -> list[tuple]:
	return [tuple(normalize(band, fieldname) for fieldname in BAND_FIELDS) for band in doc.bands]


def normalize(doc, fieldname):
	"""A value comparable between a saved document and one sent from a form."""
	value = doc.get(fieldname)
	fieldtype = doc.meta.get_field(fieldname).fieldtype
	if fieldtype == "Date":
		return getdate(value) if value else None
	if fieldtype in ("Float", "Check"):
		return flt(value, PRECISION)
	return cstr(value).strip()


def format_score(value) -> str:
	return frappe.format(flt(value, PRECISION), {"fieldtype": "Float", "precision": PRECISION})
