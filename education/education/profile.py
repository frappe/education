# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""The rules an institution runs by, resolved site -> Company -> Program.

Feature code reads every rule through `get_profile()`. It never reads or branches on
the institution type. Only presets and labels call `get_institution_type()`.
"""

import frappe
from frappe import _

CACHE_KEY = "education:institution_profile"

# Every rule of the site Institution Profile, in the order of the form.
SITE_KEYS = (
	"period_type",
	"cohort_key",
	"separate_cohorts_by_campus",
	"separate_cohorts_by_study_mode",
	"class_groups",
	"guardian_mode",
	"create_student_user",
	"registration_mode",
	"first_period_lapse_rule",
	"assessment_engine",
	"billing_basis",
	"timetable_mode",
	"attendance_mode",
	"exam_min_attendance",
	"exam_requires_fee_clearance",
)

# Rules set only per Company, because they link records of one Company.
COMPANY_ONLY_KEYS = ("grading_scale",)

# Rules that a Company's Institution Settings may override or set.
COMPANY_KEYS = (
	"registration_mode",
	"first_period_lapse_rule",
	"attendance_mode",
	"create_student_user",
	*COMPANY_ONLY_KEYS,
)

# Overridden together, and only when Institution Settings turns the override on,
# because a blank checkbox cannot mean "use the site value".
EXAM_ELIGIBILITY_KEYS = ("exam_min_attendance", "exam_requires_fee_clearance")

# Rules that a Program may override, including engines of other institution types.
PROGRAM_KEYS = ("period_type", "registration_mode", "attendance_mode", "assessment_engine", "billing_basis")


def get_profile(program: str | None = None, company: str | None = None) -> frappe._dict:
	"""The rules for a Program, or for a Company when no Program is given.

	Without either, the site's rules. The result is a copy: changing it changes nothing.
	"""
	key = f"program:{program}" if program else f"company:{company or ''}"
	profile = frappe.cache.hget(CACHE_KEY, key)
	if profile is None:
		profile = ProfileBuilder(program, company).build()
		frappe.cache.hset(CACHE_KEY, key, profile)

	if program and company and profile["company"] != company:
		frappe.throw(
			_("Program {0} belongs to Company {1}, not to Company {2}.").format(
				frappe.bold(program), frappe.bold(profile["company"]), frappe.bold(company)
			),
			title=_("Wrong Company"),
		)
	return frappe._dict(profile)


@frappe.whitelist(methods=["GET"])
def get_profile_for_client(program: str | None = None, company: str | None = None) -> dict:
	"""The rules for desk forms and portals.

	A Program needs read permission; a Company needs the select permission that its link
	fields need.
	"""
	if program:
		frappe.has_permission("Program", "read", program, throw=True)
	elif company:
		frappe.has_permission("Company", "select", company, throw=True)
	return get_profile(program, None if program else company)


def get_institution_type() -> str | None:
	"""Only for presets and labels. Feature code uses `get_profile()`.

	None until the Institution Profile is first saved. The value is read from the database,
	because an unsaved Single loads with the first option of every Select field.
	"""
	return frappe.db.get_single_value("Institution Profile", "institution_type") or None


def clear_profile_cache(doc=None, method=None):
	"""Called when any layer of the profile changes.

	Cleared again at commit or rollback, because a profile read before then may hold
	values that are never committed.
	"""
	delete_cache()
	frappe.db.after_commit.add(delete_cache)
	frappe.db.after_rollback.add(delete_cache)


def delete_cache():
	frappe.cache.delete_value(CACHE_KEY)


class ProfileBuilder:
	def __init__(self, program=None, company=None):
		self.program = frappe.get_cached_doc("Program", program) if program else None
		self.company = self.program.company if self.program else company

	def build(self) -> dict:
		# Until the Institution Profile is saved, the site sets no rules.
		site = frappe.get_cached_doc("Institution Profile") if get_institution_type() else {}
		profile = {key: site.get(key) for key in SITE_KEYS}
		profile.update(dict.fromkeys(COMPANY_ONLY_KEYS))
		profile.update(self.get_company_overrides())
		if self.program:
			profile.update(self.program.get_overrides())
		profile.update(company=self.company, program=self.program and self.program.name)
		return profile

	def get_company_overrides(self) -> dict:
		if not self.company or not frappe.db.exists("Institution Settings", self.company):
			return {}
		return frappe.get_cached_doc("Institution Settings", self.company).get_overrides()
