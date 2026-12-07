# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Checks a Student Applicant against the eligibility rules of its Admission Template."""

import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate, today

ELIGIBLE = "Eligible"
NEEDS_REVIEW = "Needs Review"
NOT_ELIGIBLE = "Not Eligible"

ON_FAIL_BLOCK = "Block"
APPLICANT_CRITERIA = {"Gender": "gender", "Nationality": "nationality", "Country": "country"}


class EligibilityResult:
	def __init__(self):
		self.blocking = []
		self.flags = []

	@property
	def status(self):
		if self.blocking:
			return NOT_ELIGIBLE
		return NEEDS_REVIEW if self.flags else ELIGIBLE

	@property
	def notes(self):
		return "\n".join(self.blocking + self.flags)


class EligibilityCheck:
	def __init__(self, applicant):
		self.applicant = applicant
		self.register = (
			frappe.db.get_value(
				"Admission Register",
				applicant.admission_register,
				["minimum_age", "age_as_of_date", "start_date"],
				as_dict=True,
			)
			or frappe._dict()
		)
		self.template = (
			frappe.get_cached_doc("Admission Template", applicant.admission_template)
			if applicant.admission_template
			else None
		)

	def evaluate(self):
		result = EligibilityResult()
		self.check_minimum_age(result)
		for rule in self.template.eligibility_rules if self.template else []:
			if not self.passes(rule):
				message = rule.message or self.default_message(rule)
				target = result.blocking if rule.on_fail == ON_FAIL_BLOCK else result.flags
				target.append(message)
		return result

	def check_minimum_age(self, result):
		minimum_age = flt(self.register.minimum_age)
		if not minimum_age:
			return
		age = self.get_age()
		if age is None:
			# registers always have a minimum age, but older desk applications may lack a birth date
			result.flags.append(_("Date of Birth is missing, so the minimum age was not checked."))
		elif age < minimum_age:
			result.blocking.append(
				_("Applicants must be at least {0} years old on {1}.").format(
					frappe.format(minimum_age), frappe.format(self.get_age_as_of(), "Date")
				)
			)

	def passes(self, rule):
		value = self.get_value(rule)
		if value in (None, ""):
			return False
		return compare(value, rule.operator, rule.value, numeric=isinstance(value, float))

	def get_value(self, rule):
		if rule.criterion == "Age":
			return self.get_age()
		if rule.criterion in APPLICANT_CRITERIA:
			return self.applicant.get(APPLICANT_CRITERIA[rule.criterion])
		return self.get_answer(rule.question_fieldname)

	def get_answer(self, fieldname):
		row = next((row for row in self.applicant.answers if row.question == fieldname), None)
		if not row or row.value in (None, ""):
			return None
		if row.fieldtype in ("Int", "Float", "Check"):
			return flt(row.value)
		if row.fieldtype == "Date":
			return flt(date_diff(row.value, "1970-01-01"))
		return row.value

	def get_age(self):
		if not self.applicant.date_of_birth:
			return None
		return date_diff(self.get_age_as_of(), self.applicant.date_of_birth) / 365.25

	def get_age_as_of(self):
		return getdate(self.register.age_as_of_date or self.register.start_date or today())

	def default_message(self, rule):
		label = rule.criterion
		if rule.criterion == "Question" and self.template:
			question = self.template.get_question(rule.question_fieldname)
			label = question.label if question else rule.question_fieldname
		return _("{0} must be {1} {2}.").format(_(label), rule.operator, rule.value)


def compare(value, operator, expected, numeric=False):
	if operator in ("in", "not in"):
		options = {option.strip().lower() for option in (expected or "").split(",")}
		found = str(value).strip().lower() in options
		return found if operator == "in" else not found

	if numeric:
		value, expected = flt(value), to_number(expected)
	else:
		value, expected = str(value).strip().lower(), str(expected or "").strip().lower()

	return {
		"=": value == expected,
		"!=": value != expected,
		">": value > expected,
		">=": value >= expected,
		"<": value < expected,
		"<=": value <= expected,
	}[operator]


def to_number(expected):
	"""Rule values are numbers, or dates for date questions."""
	try:
		return flt(float(expected))
	except (TypeError, ValueError):
		return flt(date_diff(expected, "1970-01-01"))
