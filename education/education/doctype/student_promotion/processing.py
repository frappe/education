# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Background processing of a submitted Student Promotion, and its reversal on cancel."""

import frappe
from frappe import _
from frappe.utils import strip_html

from education.education.doctype.course_enrollment.course_enrollment import (
	STATUS_FINISHED,
	STATUS_RUNNING,
)
from education.education.doctype.student_promotion.student_promotion import (
	NEW_ENROLLMENT_OUTCOMES,
	OUTCOME_GRADUATE,
	OUTCOME_LEAVE,
	OUTCOME_PROMOTE,
	ROW_DONE,
	ROW_FAILED,
	STATUS_COMPLETED,
	STATUS_IN_PROGRESS,
	STATUS_PARTLY_FAILED,
)


def process_promotion(name, only_failed=False):
	PromotionRunner(frappe.get_doc("Student Promotion", name)).process(only_failed)


class PromotionRunner:
	def __init__(self, promotion):
		self.promotion = promotion

	def process(self, only_failed=False):
		promotion = self.promotion
		promotion.db_set("status", STATUS_IN_PROGRESS)
		self.commit()

		rows = [
			row
			for row in promotion.students
			if row.row_status != ROW_DONE and (not only_failed or row.row_status == ROW_FAILED)
		]
		for index, row in enumerate(rows, start=1):
			self.process_row(row)
			self.commit()
			frappe.publish_progress(
				index * 100 / len(rows),
				title=_("Promoting students"),
				doctype=promotion.doctype,
				docname=promotion.name,
			)

		failed = any(row.row_status == ROW_FAILED for row in promotion.students)
		promotion.db_set("status", STATUS_PARTLY_FAILED if failed else STATUS_COMPLETED)
		promotion.notify_update()
		self.commit()

	def process_row(self, row):
		frappe.db.savepoint("promotion_row")
		try:
			# finish first: a repeater's new enrollment must not clash with the current one
			frappe.db.set_value("Course Enrollment", row.from_enrollment, "status", STATUS_FINISHED)
			new_enrollment = self.create_enrollment(row) if row.outcome in NEW_ENROLLMENT_OUTCOMES else None
			self.update_student(row)
			row.db_set(
				{
					"row_status": ROW_DONE,
					"new_enrollment": new_enrollment,
					"error": None,
				}
			)
		except Exception as error:
			frappe.db.rollback(save_point="promotion_row")
			frappe.log_error(
				title=_("Student Promotion {0} failed for {1}").format(self.promotion.name, row.student)
			)
			frappe.local.message_log = []
			row.db_set({"row_status": ROW_FAILED, "error": strip_html(str(error))[:1000]})

	def create_enrollment(self, row):
		promotion = self.promotion
		current = frappe.db.get_value(
			"Course Enrollment",
			row.from_enrollment,
			["course", "student_batch"],
			as_dict=True,
		)
		promoted = row.outcome == OUTCOME_PROMOTE
		enrollment = frappe.get_doc(
			{
				"doctype": "Course Enrollment",
				"student": row.student,
				"course": promotion.to_course if promoted else current.course,
				"student_batch": (
					promotion.to_student_batch
					if promoted
					else promotion.repeat_student_batch or current.student_batch
				),
				"fee_term": promotion.to_fee_term if promoted else None,
				"company": promotion.company,
				"admission_register": promotion.to_admission_register,
				"enrollment_date": promotion.enrollment_date,
				"previous_enrollment": row.from_enrollment,
				"student_promotion": promotion.name,
			}
		)
		enrollment.insert(ignore_permissions=True)
		enrollment.submit()
		return enrollment.name

	def update_student(self, row):
		leaving_date = self.promotion.leaving_date
		if row.outcome == OUTCOME_LEAVE:
			frappe.db.set_value(
				"Student",
				row.student,
				{
					"enabled": 0,
					"date_of_leaving": leaving_date,
					"reason_for_leaving": row.reason_for_leaving,
				},
			)
		elif row.outcome == OUTCOME_GRADUATE:
			frappe.db.set_value("Student", row.student, {"alumni": 1, "date_of_leaving": leaving_date})

	def revert(self):
		for row in self.promotion.students:
			if row.row_status != ROW_DONE:
				continue
			if (
				row.new_enrollment
				and frappe.db.get_value("Course Enrollment", row.new_enrollment, "docstatus") == 1
			):
				frappe.get_doc("Course Enrollment", row.new_enrollment).cancel()
			frappe.db.set_value("Course Enrollment", row.from_enrollment, "status", STATUS_RUNNING)
			if row.outcome == OUTCOME_LEAVE:
				frappe.db.set_value(
					"Student",
					row.student,
					{"enabled": 1, "date_of_leaving": None, "reason_for_leaving": None},
				)
			elif row.outcome == OUTCOME_GRADUATE:
				frappe.db.set_value("Student", row.student, {"alumni": 0, "date_of_leaving": None})

	def commit(self):
		if not frappe.flags.in_test:
			# nosemgrep: frappe-semgrep-rules.rules.frappe-manual-commit
			frappe.db.commit()
