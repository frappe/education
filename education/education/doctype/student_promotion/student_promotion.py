# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Year-end promotion: move the students of a course to the next course, or let them repeat,
leave or graduate. Rows are processed in a background job (see processing.py)."""

from collections import Counter

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt
from frappe.utils.background_jobs import is_job_enqueued

from education.education.doctype.admission_register.admission_register import (
	ENROLLMENT_ALLOWED_STATUSES,
	REGISTER_TYPE_CONTINUING,
)
from education.education.doctype.course_enrollment.course_enrollment import (
	STATUS_FINISHED,
	get_register_courses,
)
from education.education.doctype.student_batch_name.student_batch_name import (
	get_batch_occupancy,
)

OUTCOME_PROMOTE = "Promote"
OUTCOME_REPEAT = "Repeat"
OUTCOME_LEAVE = "Leave"
OUTCOME_GRADUATE = "Graduate"
NEW_ENROLLMENT_OUTCOMES = (OUTCOME_PROMOTE, OUTCOME_REPEAT)

STATUS_DRAFT = "Draft"
STATUS_QUEUED = "Queued"
STATUS_IN_PROGRESS = "In Progress"
STATUS_COMPLETED = "Completed"
STATUS_PARTLY_FAILED = "Partly Failed"
STATUS_CANCELLED = "Cancelled"

ROW_PENDING = "Pending"
ROW_DONE = "Done"
ROW_FAILED = "Failed"

PROCESS_METHOD = "education.education.doctype.student_promotion.processing.process_promotion"


class StudentPromotion(Document):
	# this document cancels the enrollments it created itself, in on_cancel
	ignore_linked_doctypes = ("Course Enrollment",)

	def validate(self):
		if self.docstatus == 0:
			self.status = STATUS_DRAFT
		self.set_defaults()
		self.validate_target_register()
		self.validate_students()
		self.validate_targets()

	def before_submit(self):
		self.validate_capacity()
		self.status = STATUS_QUEUED
		for row in self.students:
			row.row_status = ROW_PENDING
			row.new_enrollment = row.error = None

	def on_submit(self):
		self.enqueue_processing()

	def before_cancel(self):
		if self.status in (STATUS_QUEUED, STATUS_IN_PROGRESS):
			frappe.throw(_("Wait for the promotion to finish before you cancel it."))
		self.validate_no_payments()

	def on_cancel(self):
		from education.education.doctype.student_promotion.processing import PromotionRunner

		PromotionRunner(self).revert()
		self.db_set("status", STATUS_CANCELLED)

	@frappe.whitelist(methods=["POST"])
	def get_students(self):
		"""Fill the table with the running enrollments of the course."""
		self.check_permission("write")
		if self.docstatus != 0:
			frappe.throw(_("Students can only be loaded into a draft promotion."))

		is_final_level = cint(frappe.db.get_value("Course", self.from_course, "is_final_level"))
		self.set("students", [])
		for enrollment in self.get_running_enrollments():
			self.append(
				"students",
				{
					"student": enrollment.student,
					"student_name": enrollment.student_name,
					"from_enrollment": enrollment.name,
					"outcome": OUTCOME_GRADUATE if is_final_level else OUTCOME_PROMOTE,
					"overall_grade": get_overall_grade(enrollment),
					"outstanding_amount": get_student_outstanding(enrollment.student, self.company),
				},
			)
		if not self.students:
			frappe.msgprint(_("No running enrollments found for these filters."))

	@frappe.whitelist(methods=["POST"])
	def retry_failed(self):
		self.check_permission("write")
		if self.docstatus != 1 or self.status != STATUS_PARTLY_FAILED:
			frappe.throw(_("Only a submitted promotion with failed rows can be retried."))
		self.db_set("status", STATUS_QUEUED)
		self.enqueue_processing(only_failed=True)

	def enqueue_processing(self, only_failed=False):
		job_id = f"student_promotion::{self.name}"
		if is_job_enqueued(job_id):
			frappe.throw(_("This promotion is already being processed."))

		frappe.enqueue(
			PROCESS_METHOD,
			queue="long",
			timeout=3600,
			job_id=job_id,
			enqueue_after_commit=True,
			now=frappe.flags.in_test,
			name=self.name,
			only_failed=only_failed,
		)

	def get_running_enrollments(self):
		filters = {"course": self.from_course, "docstatus": 1, "status": ("!=", STATUS_FINISHED)}
		if self.from_academic_term:
			filters["academic_term"] = self.from_academic_term
		if self.from_student_batch:
			filters["student_batch"] = self.from_student_batch
		return frappe.get_all(
			"Course Enrollment",
			filters=filters,
			fields=["name", "student", "student_name", "student_batch", "course", "academic_term"],
			order_by="student_batch asc, roll_number asc",
		)

	# Validation

	def set_defaults(self):
		if self.from_course and not self.to_course:
			self.to_course = frappe.db.get_value("Course", self.from_course, "next_course")

	def validate_target_register(self):
		register = frappe.db.get_value(
			"Admission Register",
			self.to_admission_register,
			["docstatus", "register_type", "status", "company"],
			as_dict=True,
		)
		if not register or register.docstatus != 1:
			frappe.throw(_("Admission Register {0} must be submitted.").format(self.to_admission_register))
		if register.register_type != REGISTER_TYPE_CONTINUING:
			frappe.throw(_("Use an Admission Register of type Continuing for promotions."))
		if register.status not in ENROLLMENT_ALLOWED_STATUSES:
			frappe.throw(
				_("Admission Register {0} is not open for enrollment.").format(self.to_admission_register)
			)
		if register.company != self.company:
			frappe.throw(
				_("Admission Register {0} belongs to another company.").format(self.to_admission_register)
			)

	def validate_students(self):
		seen = set()
		for row in self.students:
			if row.student in seen:
				frappe.throw(
					_("Row {0}: Student {1} is added twice.").format(row.idx, frappe.bold(row.student))
				)
			seen.add(row.student)

			if not row.from_enrollment:
				row.from_enrollment = self.find_running_enrollment(row.student)
			if not row.from_enrollment:
				frappe.throw(
					_("Row {0}: Student {1} has no running enrollment in Course {2}.").format(
						row.idx, frappe.bold(row.student), frappe.bold(self.from_course)
					)
				)

	def find_running_enrollment(self, student):
		return frappe.db.get_value(
			"Course Enrollment",
			{
				"student": student,
				"course": self.from_course,
				"docstatus": 1,
				"status": ("!=", STATUS_FINISHED),
			},
		)

	def validate_targets(self):
		outcomes = {row.outcome for row in self.students}
		offered = set(get_register_courses(self.to_admission_register))

		if OUTCOME_PROMOTE in outcomes:
			if not self.to_course or not self.to_student_batch:
				frappe.throw(_("Set the Next Course and Next Student Batch to promote students."))
			self.validate_course_offered(self.to_course, offered)
			self.validate_batch_course(self.to_student_batch, self.to_course)

		if OUTCOME_REPEAT in outcomes:
			self.validate_course_offered(self.from_course, offered)
			if self.repeat_student_batch:
				self.validate_batch_course(self.repeat_student_batch, self.from_course)

	def validate_course_offered(self, course, offered):
		if course not in offered:
			frappe.throw(
				_("Course {0} is not offered in Admission Register {1}.").format(
					frappe.bold(course), frappe.bold(self.to_admission_register)
				)
			)

	def validate_batch_course(self, batch, course):
		if frappe.db.get_value("Student Batch Name", batch, "course") != course:
			frappe.throw(
				_("Student Batch {0} does not belong to Course {1}.").format(
					frappe.bold(batch), frappe.bold(course)
				)
			)

	def validate_capacity(self):
		"""Every batch must have room for the students moving into it."""
		current_batches = dict(
			frappe.get_all(
				"Course Enrollment",
				filters={"name": ("in", [row.from_enrollment for row in self.students])},
				fields=["name", "student_batch"],
				as_list=True,
			)
		)
		needed = Counter(self.get_target_batch(row, current_batches) for row in self.students)
		needed.pop(None, None)
		# every row finishes its current enrollment, which frees its seat
		freed = Counter(current_batches.get(row.from_enrollment) for row in self.students)

		for batch, count in needed.items():
			max_strength = cint(frappe.db.get_value("Student Batch Name", batch, "max_strength"))
			if not max_strength:
				continue
			free = max_strength - get_batch_occupancy(batch) + freed.get(batch, 0)
			if count > free:
				frappe.throw(
					_("Student Batch {0} has {1} free places, but {2} students are moving into it.").format(
						frappe.bold(batch), max(free, 0), count
					)
				)

	def get_target_batch(self, row, current_batches):
		if row.outcome == OUTCOME_PROMOTE:
			return self.to_student_batch
		if row.outcome == OUTCOME_REPEAT:
			return self.repeat_student_batch or current_batches.get(row.from_enrollment)
		return None

	def validate_no_payments(self):
		"""Cancelling would cancel the new Fee Plans. Paid invoices cannot be cancelled that way."""
		new_enrollments = [row.new_enrollment for row in self.students if row.new_enrollment]
		fee_plans = frappe.get_all(
			"Course Enrollment",
			filters={"name": ("in", new_enrollments), "fee_plan": ("is", "set")},
			pluck="fee_plan",
		)
		if not fee_plans:
			return
		paid = frappe.get_all(
			"Sales Invoice",
			filters={"fee_plan": ("in", fee_plans), "docstatus": 1},
			fields=["name", "grand_total", "outstanding_amount"],
		)
		paid = [inv.name for inv in paid if flt(inv.outstanding_amount) < flt(inv.grand_total)]
		if paid:
			frappe.throw(
				_("Payments were received against {0}. Cancel the payments first.").format(", ".join(paid))
			)


def get_overall_grade(enrollment):
	filters = {"student": enrollment.student, "course": enrollment.course, "status": "Computed"}
	if enrollment.academic_term:
		filters["academic_term"] = enrollment.academic_term
	return frappe.db.get_value("Grade Book", filters, "overall_grade", order_by="modified desc")


def get_student_outstanding(student, company):
	"""Outstanding stays on the student's Customer ledger. Promotion only shows it."""
	customer = frappe.db.get_value("Student", student, "customer")
	if not customer:
		return 0
	invoice = frappe.qb.DocType("Sales Invoice")
	total = (
		frappe.qb.from_(invoice)
		.select(frappe.query_builder.functions.Sum(invoice.outstanding_amount))
		.where(invoice.customer == customer)
		.where(invoice.company == company)
		.where(invoice.docstatus == 1)
	).run()
	return flt(total[0][0]) if total else 0
