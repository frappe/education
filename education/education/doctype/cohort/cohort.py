# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Students of one program who joined together, such as BSc Computer Science - September 2026.

A cohort lasts for the whole program and never changes for a student who repeats or defers,
so it serves retention and completion figures. It also fixes the curriculum version its
students follow. What groups students into a cohort, besides the program, is the profile's
cohort key: the intake (the default) or the academic year, optionally split by campus and
study mode.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from education.education.company import append_company_abbr
from education.education.doctype.program_curriculum.program_curriculum import (
	get_program_curriculum,
	lock_program_curriculum,
)
from education.education.profile import get_profile

INTAKE_KEY = "Intake"
ACADEMIC_YEAR_KEY = "Academic Year"


class Cohort(Document):
	def before_insert(self):
		self.set_academic_year()
		if not self.cohort_name:
			self.cohort_name = self.get_default_name()

	def autoname(self):
		# each Company may have a cohort of the same name
		self.name = append_company_abbr(self.cohort_name, self.company)

	def validate(self):
		self.set_academic_year()
		self.validate_key()
		self.validate_unique_key()
		self.set_curriculum_version()
		self.validate_curriculum_version()
		self.validate_expected_completion()

	def on_update(self):
		lock_program_curriculum(self.curriculum_version)

	def set_academic_year(self):
		if self.intake:
			self.academic_year = frappe.db.get_value("Intake", self.intake, "academic_year")

	def get_default_name(self) -> str:
		"""Program, intake (or year), and the campus and study mode when they are set."""
		parts = [
			frappe.db.get_value("Program", self.program, "program_name"),
			frappe.db.get_value("Intake", self.intake, "intake_name")
			if self.intake
			else frappe.db.get_value("Academic Year", self.academic_year, "academic_year_name"),
		]
		if self.campus:
			parts.append(frappe.db.get_value("Campus", self.campus, "campus_name"))
		if self.study_mode:
			parts.append(self.study_mode)
		return " - ".join(part for part in parts if part)

	def validate_key(self):
		if get_cohort_key(self.program) == ACADEMIC_YEAR_KEY:
			if self.intake:
				frappe.throw(
					_(
						"Cohorts are grouped by academic year, so a cohort holds every intake of the year. Leave Intake blank."
					)
				)
		elif not self.intake:
			frappe.throw(_("Cohorts are grouped by intake, so Intake is mandatory."))

	def validate_unique_key(self):
		filters = get_key_filters(self.program, self.intake, self.academic_year, self.campus, self.study_mode)
		filters["name"] = ("!=", self.name)
		existing = frappe.get_all("Cohort", filters=filters, pluck="name", limit=1)
		if existing:
			frappe.throw(
				_(
					"Cohort {0} already groups the students of this program, {1}, campus and study mode."
				).format(frappe.bold(existing[0]), _("intake") if self.intake else _("academic year")),
				frappe.DuplicateEntryError,
			)

	def set_curriculum_version(self):
		start_date = self.get_start_date()
		# without an intake or year the mandatory check speaks first
		if self.curriculum_version or not start_date:
			return
		self.curriculum_version = get_program_curriculum(self.program, start_date)
		if not self.curriculum_version:
			frappe.throw(
				_(
					"Program {0} has no curriculum in effect on {1}, when this cohort starts. Create a Program Curriculum for it first."
				).format(frappe.bold(self.program), frappe.format(start_date, "Date")),
				title=_("No Curriculum"),
			)

	def validate_curriculum_version(self):
		if not self.has_value_changed("curriculum_version"):
			return
		program, disabled = frappe.db.get_value(
			"Program Curriculum", self.curriculum_version, ["program", "disabled"]
		)
		if program != self.program:
			frappe.throw(
				_("Program Curriculum {0} belongs to Program {1}, not to Program {2}.").format(
					frappe.bold(self.curriculum_version), frappe.bold(program), frappe.bold(self.program)
				)
			)
		if disabled:
			frappe.throw(
				_("Program Curriculum {0} is disabled.").format(frappe.bold(self.curriculum_version))
			)

	def validate_expected_completion(self):
		start_date = self.get_start_date()
		if self.expected_completion and start_date and getdate(self.expected_completion) <= start_date:
			frappe.throw(
				_("The Expected Completion must be after {0}, when the cohort starts.").format(
					frappe.format(start_date, "Date")
				)
			)

	def get_start_date(self):
		"""The start of the intake, or of the academic year when cohorts are grouped by year."""
		if self.intake:
			start_date = frappe.db.get_value("Intake", self.intake, "start_date")
		elif self.academic_year:
			start_date = frappe.db.get_value("Academic Year", self.academic_year, "start_date")
		else:
			return None
		return getdate(start_date) if start_date else None


def get_cohort_key(program: str) -> str:
	"""What groups the students of a program into cohorts besides the program. An unsaved
	profile groups them by intake. Admission Round groups them by intake until admission
	rounds exist."""
	key = get_profile(program).cohort_key or INTAKE_KEY
	return ACADEMIC_YEAR_KEY if key == ACADEMIC_YEAR_KEY else INTAKE_KEY


def get_key_filters(program, intake=None, academic_year=None, campus=None, study_mode=None) -> dict:
	"""Filters for the cohort with this key. A blank campus or study mode is a value of its own."""
	filters = {"program": program}
	if intake:
		filters["intake"] = intake
	else:
		filters.update(intake=("is", "not set"), academic_year=academic_year)
	filters["campus"] = campus or ("is", "not set")
	filters["study_mode"] = study_mode or ("is", "not set")
	return filters


def get_or_create_cohort(
	program: str,
	intake: str | None = None,
	academic_year: str | None = None,
	campus: str | None = None,
	study_mode: str | None = None,
) -> str:
	"""The cohort a student admitted to the program joins, created when it is the first.

	The campus and study mode count only when the profile separates cohorts by them. Under the
	academic year key the intake gives the year. Admission creates the cohort whatever the
	permissions of the user who admits.
	"""
	profile = get_profile(program)
	if not profile.separate_cohorts_by_campus:
		campus = None
	if not profile.separate_cohorts_by_study_mode:
		study_mode = None
	if get_cohort_key(program) == ACADEMIC_YEAR_KEY:
		if intake and not academic_year:
			academic_year = frappe.db.get_value("Intake", intake, "academic_year")
		intake = None

	filters = get_key_filters(program, intake, academic_year, campus, study_mode)
	if existing := find_cohort(filters):
		return existing

	cohort = frappe.get_doc(
		{
			"doctype": "Cohort",
			"program": program,
			"intake": intake,
			"academic_year": academic_year,
			"campus": campus,
			"study_mode": study_mode,
		}
	)
	try:
		cohort.insert(ignore_permissions=True)
	except frappe.DuplicateEntryError:
		# another admission created it at the same time
		if existing := find_cohort(filters):
			return existing
		raise
	return cohort.name


def find_cohort(filters) -> str | None:
	return frappe.db.get_value("Cohort", filters, "name")


@frappe.whitelist(methods=["GET"])
def get_default_curriculum(program: str, intake: str | None = None, academic_year: str | None = None):
	"""The curriculum version in effect when a cohort of the program starts, for the form."""
	frappe.has_permission("Program", "read", program, throw=True)
	if intake:
		frappe.has_permission("Intake", "read", intake, throw=True)
		start_date = frappe.db.get_value("Intake", intake, "start_date")
	elif academic_year:
		frappe.has_permission("Academic Year", "read", academic_year, throw=True)
		start_date = frappe.db.get_value("Academic Year", academic_year, "start_date")
	else:
		return None
	return get_program_curriculum(program, start_date)
