# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import re
from datetime import date

import frappe
from frappe import _
from frappe.model.document import Document

NUMERIC_OPERATORS = (">", ">=", "<", "<=")
NUMERIC_CRITERIA = ("Age",)
NUMERIC_QUESTION_TYPES = ("Int", "Float", "Date")


class AdmissionTemplate(Document):
	def validate(self):
		self.set_question_fieldnames()
		self.validate_questions()
		self.validate_documents()
		self.validate_rules()

	def set_question_fieldnames(self):
		taken = {row.fieldname for row in self.questions if row.fieldname}
		for row in self.questions:
			if row.fieldname:
				continue
			row.fieldname = make_unique(make_fieldname(row.label), taken)
			taken.add(row.fieldname)

	def validate_questions(self):
		seen = set()
		for row in self.questions:
			if row.fieldname in seen:
				frappe.throw(
					_("Row {0}: Question fieldname {1} is used twice.").format(
						row.idx, frappe.bold(row.fieldname)
					)
				)
			seen.add(row.fieldname)

			if row.fieldtype == "Select" and not get_select_options(row.options):
				frappe.throw(
					_("Row {0}: Add options for the question {1}.").format(row.idx, frappe.bold(row.label))
				)

	def validate_documents(self):
		seen = set()
		for row in self.required_documents:
			if row.document_type in seen:
				frappe.throw(
					_("Row {0}: Document Type {1} is added twice.").format(
						row.idx, frappe.bold(row.document_type)
					)
				)
			seen.add(row.document_type)

	def validate_rules(self):
		questions = {row.fieldname: row for row in self.questions}
		for rule in self.eligibility_rules:
			question = None
			if rule.criterion == "Question":
				question = questions.get(rule.question_fieldname)
				if not question:
					frappe.throw(
						_("Row {0}: No question has the fieldname {1}.").format(
							rule.idx, frappe.bold(rule.question_fieldname)
						)
					)
			else:
				rule.question_fieldname = None

			if rule.operator in NUMERIC_OPERATORS and not is_numeric_rule(rule, question):
				frappe.throw(
					_("Row {0}: Operator {1} needs a numeric or date criterion.").format(
						rule.idx, frappe.bold(rule.operator)
					)
				)

			if is_numeric_rule(rule, question) and rule.operator not in ("in", "not in"):
				validate_numeric_value(rule)

	def get_question(self, fieldname):
		return next((row for row in self.questions if row.fieldname == fieldname), None)


def is_numeric_rule(rule, question=None):
	if rule.criterion in NUMERIC_CRITERIA:
		return True
	return bool(question and question.fieldtype in NUMERIC_QUESTION_TYPES)


def validate_numeric_value(rule):
	try:
		float(rule.value)
	except (TypeError, ValueError):
		try:
			date.fromisoformat(str(rule.value).strip())
		except ValueError:
			frappe.throw(
				_("Row {0}: Value {1} must be a number or a date.").format(rule.idx, frappe.bold(rule.value))
			)


def get_select_options(options):
	return [option.strip() for option in (options or "").split("\n") if option.strip()]


def make_fieldname(label):
	fieldname = re.sub(r"[^a-z0-9]+", "_", (label or "").lower()).strip("_")
	return (fieldname or "question")[:60]


def make_unique(fieldname, taken):
	candidate, suffix = fieldname, 2
	while candidate in taken:
		candidate = f"{fieldname}_{suffix}"
		suffix += 1
	return candidate
