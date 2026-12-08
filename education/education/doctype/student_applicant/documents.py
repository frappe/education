# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Template answers and the required-documents checklist of a Student Applicant."""

from datetime import date

import frappe
from frappe import _
from frappe.utils import now_datetime

from education.education.doctype.admission_template.admission_template import get_select_options

DOCUMENT_PENDING = "Pending"
DOCUMENT_SUBMITTED = "Submitted"
DOCUMENT_VERIFIED = "Verified"
DOCUMENT_REJECTED = "Rejected"
REVIEW_STATUSES = (DOCUMENT_VERIFIED, DOCUMENT_REJECTED)


class ApplicantDocuments:
	"""Answers and documents for Student Applicant."""

	def get_template(self):
		if not self.admission_template:
			return None
		return frappe.get_cached_doc("Admission Template", self.admission_template)

	def set_template_rows(self):
		"""Add an answer row per template question and a checklist row per required document."""
		template = self.get_template()
		if not template:
			return

		answered = {row.question for row in self.answers}
		for question in template.questions:
			if question.fieldname not in answered:
				self.append(
					"answers",
					{
						"question": question.fieldname,
						"label": question.label,
						"fieldtype": question.fieldtype,
					},
				)

		listed = {row.document_type for row in self.documents}
		for required in template.required_documents:
			if required.document_type not in listed:
				self.append(
					"documents",
					{
						"document_type": required.document_type,
						"mandatory": required.mandatory,
						"status": DOCUMENT_PENDING,
					},
				)

	def update_document_statuses(self):
		"""A new or replaced file needs review again. A removed file is pending."""
		before = self.get_doc_before_save()
		old_files = {row.name: row.file for row in before.documents} if before else {}
		for row in self.documents:
			if not row.file:
				row.status = DOCUMENT_PENDING
			elif old_files.get(row.name) != row.file:
				row.status = DOCUMENT_SUBMITTED
				row.verified_by = row.verified_on = None

	def validate_answer_values(self):
		template = self.get_template()
		for row in self.answers:
			if row.value in (None, ""):
				continue
			question = template.get_question(row.question) if template else None
			if not is_valid_answer(row.value, row.fieldtype, question):
				frappe.throw(_("{0}: {1} is not a valid answer.").format(frappe.bold(row.label), row.value))

	def validate_mandatory_answers(self):
		template = self.get_template()
		if not template:
			return
		answers = {row.question: row.value for row in self.answers}
		missing = [
			q.label for q in template.questions if q.mandatory and answers.get(q.fieldname) in (None, "")
		]
		if missing:
			frappe.throw(_("Answer these questions: {0}").format(", ".join(missing)))

	def get_missing_documents(self):
		return [row.document_type for row in self.documents if row.mandatory and not row.file]

	def validate_documents_uploaded(self):
		missing = self.get_missing_documents()
		if missing:
			frappe.throw(_("Upload these documents: {0}").format(", ".join(missing)))

	def get_unverified_documents(self):
		return [
			row.document_type for row in self.documents if row.mandatory and row.status != DOCUMENT_VERIFIED
		]

	def set_document_review(self, row_name, status, remarks=None):
		if status not in REVIEW_STATUSES:
			frappe.throw(_("Document status must be Verified or Rejected."))
		if status == DOCUMENT_REJECTED and not remarks:
			frappe.throw(_("Add remarks so the applicant knows what to change."))

		row = self.get_document_row(row_name)
		if not row.file:
			frappe.throw(_("No file was uploaded for {0}.").format(frappe.bold(row.document_type)))

		row.status = status
		row.remarks = remarks
		row.verified_by = frappe.session.user
		row.verified_on = now_datetime()
		return row

	def get_document_row(self, row_name):
		row = next((row for row in self.documents if row.name == row_name), None)
		if not row:
			frappe.throw(_("Document row {0} not found.").format(row_name))
		return row


def is_valid_answer(value, fieldtype, question=None):
	value = str(value).strip()
	try:
		if fieldtype == "Int":
			int(value)
		elif fieldtype == "Float":
			float(value)
		elif fieldtype == "Date":
			date.fromisoformat(value)
		elif fieldtype == "Check":
			return value in ("0", "1")
		elif fieldtype == "Select" and question:
			return value in get_select_options(question.options)
	except (TypeError, ValueError):
		return False
	return True
