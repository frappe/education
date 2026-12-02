# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, cstr, flt, get_link_to_form, getdate, today
from frappe.utils.background_jobs import is_job_enqueued

from education.education.doctype.admission_register.admission_register import (
	ENROLLMENT_ALLOWED_STATUSES,
	REGISTER_TYPE_CONTINUING,
)
from education.education.doctype.course_enrollment.course_enrollment import (
	STATUS_FINISHED,
	STATUS_RUNNING,
	get_register_courses,
)
from education.education.doctype.student_batch_name.student_batch_name import get_batch_occupancy
from education.education.utils import get_student_outstanding

PROMOTE = "Promote"
REPEAT = "Repeat"
LEAVE = "Leave"
GRADUATE = "Graduate"
ENROLLING_OUTCOMES = (PROMOTE, REPEAT)
LEAVING_OUTCOMES = (LEAVE, GRADUATE)

ROW_PENDING = "Pending"
ROW_DONE = "Done"
ROW_FAILED = "Failed"

PROGRESS_EVENT = "student_promotion_progress"


class StudentPromotion(Document):
	"""Moves the students of one batch into next year's enrollments at the end of the year.

	Each student is promoted to the next course, repeats the course, leaves or graduates.
	Their enrollment for the year ends (status Finished). New enrollments go into a
	Continuing Admission Register for the next year, which also sets their fees. Unpaid
	invoices stay on the student's account and are not moved.
	"""

	def validate(self):
		self.validate_source()
		self.set_defaults()
		self.validate_target_register()
		self.validate_students()
		self.validate_targets()
		self.validate_capacity()

	def before_submit(self):
		if not self.students:
			frappe.throw(_("Add students to promote. Use Get Students."))
		self.status = "Queued"

	def on_submit(self):
		self.enqueue_processing()

	def before_cancel(self):
		if self.status in ("Queued", "In Progress"):
			frappe.throw(_("Wait for the promotion to finish before cancelling it."))
		self.ignore_linked_doctypes = ("Course Enrollment",)
		self.validate_no_payments()

	def on_cancel(self):
		self.reverse()
		self.db_set("status", "Cancelled")

	# ------------------------------------------------------------ validation

	def validate_source(self):
		batch_course = frappe.db.get_value("Student Batch Name", self.from_student_batch, "course")
		if batch_course != self.from_course:
			frappe.throw(
				_("Batch {0} belongs to Course {1}, not to Course {2}.").format(
					frappe.bold(self.from_student_batch),
					frappe.bold(batch_course),
					frappe.bold(self.from_course),
				)
			)

	def set_defaults(self):
		if not self.to_course and self.has_outcome(PROMOTE):
			self.to_course = frappe.db.get_value("Course", self.from_course, "next_course")
		if self.to_course and not self.to_fee_term:
			self.to_fee_term = frappe.db.get_value("Course", self.to_course, "fee_term")
		if not self.leaving_date and self.has_outcome(*LEAVING_OUTCOMES):
			self.leaving_date = self.enrollment_date or today()

	def validate_target_register(self):
		register = frappe.db.get_value(
			"Admission Register",
			self.to_admission_register,
			["docstatus", "register_type", "status", "company", "academic_year"],
			as_dict=True,
		)
		if not register or register.docstatus != 1:
			frappe.throw(_("Admission Register {0} must be submitted.").format(self.to_admission_register))
		if register.register_type != REGISTER_TYPE_CONTINUING:
			frappe.throw(
				_("Admission Register {0} must be of type Continuing.").format(
					frappe.bold(self.to_admission_register)
				)
			)
		if register.status not in ENROLLMENT_ALLOWED_STATUSES:
			frappe.throw(
				_("Open Admission Register {0} for enrollment first.").format(
					frappe.bold(self.to_admission_register)
				)
			)
		if register.company != self.company:
			frappe.throw(
				_("Admission Register {0} belongs to another company.").format(self.to_admission_register)
			)

		from_year = frappe.db.get_value("Academic Term", self.from_academic_term, "academic_year")
		from_start, to_start = (
			frappe.db.get_value("Academic Year", year, "year_start_date")
			for year in (from_year, register.academic_year)
		)
		if getdate(to_start) <= getdate(from_start):
			frappe.throw(
				_("Admission Register {0} must be for an academic year after {1}.").format(
					frappe.bold(self.to_admission_register), frappe.bold(from_year)
				)
			)

	def validate_students(self):
		seen = set()
		for row in self.students:
			if row.student in seen:
				frappe.throw(_("Row {0}: Student {1} is listed twice.").format(row.idx, row.student))
			seen.add(row.student)

			if not row.from_enrollment:
				row.from_enrollment = self.get_running_enrollment(row.student)
			if not row.from_enrollment:
				frappe.throw(
					_("Row {0}: {1} has no running enrollment in batch {2} for term {3}.").format(
						row.idx,
						row.student_name or row.student,
						self.from_student_batch,
						self.from_academic_term,
					)
				)

	def validate_targets(self):
		register_courses = get_register_courses(self.to_admission_register)

		if self.has_outcome(PROMOTE):
			if not self.to_course:
				frappe.throw(
					_("Set Promote To Course, or a Next Course on Course {0}.").format(self.from_course)
				)
			if not self.to_student_batch:
				frappe.throw(_("Promote To Batch is required for students who are promoted."))
			self.validate_batch_course(self.to_student_batch, self.to_course)
			self.validate_course_offered(self.to_course, register_courses)

		if self.has_outcome(REPEAT):
			if not self.repeat_student_batch:
				frappe.throw(_("Repeat In Batch is required for students who repeat the year."))
			self.validate_batch_course(self.repeat_student_batch, self.from_course)
			self.validate_course_offered(self.from_course, register_courses)

	def validate_batch_course(self, batch, course):
		batch_course, disabled = frappe.db.get_value("Student Batch Name", batch, ["course", "disabled"])
		if batch_course != course:
			frappe.throw(
				_("Batch {0} belongs to Course {1}, not to Course {2}.").format(
					frappe.bold(batch), frappe.bold(batch_course), frappe.bold(course)
				)
			)
		if disabled:
			frappe.throw(_("Batch {0} is disabled.").format(frappe.bold(batch)))

	def validate_course_offered(self, course, register_courses):
		if course not in register_courses:
			frappe.throw(
				_("Course {0} is not offered in Admission Register {1}.").format(
					frappe.bold(course), frappe.bold(self.to_admission_register)
				)
			)

	def validate_capacity(self):
		needed = {}
		for row in self.students:
			batch = self.get_target_batch(row)
			if batch:
				needed[batch] = needed.get(batch, 0) + 1

		for batch, count in needed.items():
			max_strength = cint(frappe.db.get_value("Student Batch Name", batch, "max_strength"))
			if not max_strength:
				continue
			free = max_strength - get_batch_occupancy(batch)
			if count > free:
				frappe.throw(
					_("Batch {0} has {1} free places, but {2} students are going into it.").format(
						frappe.bold(batch), max(free, 0), count
					),
					title=_("Batch Full"),
				)

	def validate_no_payments(self):
		"""Cancelling the new enrollments cancels their fee invoices, which fails once they are paid."""
		paid = []
		for row in self.students:
			if not row.new_enrollment:
				continue
			fee_plan = frappe.db.get_value("Course Enrollment", row.new_enrollment, "fee_plan")
			if not fee_plan:
				continue
			for invoice in frappe.get_all(
				"Sales Invoice",
				filters={"fee_plan": fee_plan, "docstatus": 1},
				fields=["name", "grand_total", "outstanding_amount"],
			):
				if flt(invoice.outstanding_amount) < flt(invoice.grand_total):
					paid.append(get_link_to_form("Sales Invoice", invoice.name))

		if paid:
			frappe.throw(
				_(
					"These invoices of the new enrollments have payments. Cancel the payments first: {0}"
				).format(", ".join(paid)),
				title=_("Cannot Cancel"),
			)

	# ------------------------------------------------------------ helpers

	def has_outcome(self, *outcomes):
		return any(row.outcome in outcomes for row in self.students)

	def get_target_batch(self, row):
		if row.outcome == PROMOTE:
			return self.to_student_batch
		if row.outcome == REPEAT:
			return self.repeat_student_batch
		return None

	def get_running_enrollment(self, student):
		return frappe.db.get_value(
			"Course Enrollment",
			{
				"student": student,
				"course": self.from_course,
				"student_batch": self.from_student_batch,
				"academic_term": self.from_academic_term,
				"docstatus": 1,
				"status": ("!=", STATUS_FINISHED),
			},
			"name",
		)

	@frappe.whitelist(methods=["POST"])
	def get_students(self):
		"""Fill the table with the batch's running enrollments for the term."""
		if self.docstatus != 0:
			frappe.throw(_("Students can only be fetched for a draft promotion."))

		enrollment = frappe.qb.DocType("Course Enrollment")
		student = frappe.qb.DocType("Student")
		rows = (
			frappe.qb.from_(enrollment)
			.inner_join(student)
			.on(enrollment.student == student.name)
			.select(enrollment.name, enrollment.student, enrollment.student_name)
			.where(enrollment.student_batch == self.from_student_batch)
			.where(enrollment.course == self.from_course)
			.where(enrollment.academic_term == self.from_academic_term)
			.where(enrollment.docstatus == 1)
			.where(enrollment.status != STATUS_FINISHED)
			.where(student.enabled == 1)
			.orderby(enrollment.roll_number)
			.orderby(enrollment.student_name)
		).run(as_dict=True)

		default_outcome = (
			GRADUATE if cint(frappe.db.get_value("Course", self.from_course, "is_final_level")) else PROMOTE
		)
		grades = self.get_overall_grades()

		self.set("students", [])
		for row in rows:
			self.append(
				"students",
				{
					"student": row.student,
					"student_name": row.student_name,
					"from_enrollment": row.name,
					"outcome": default_outcome,
					"overall_grade": grades.get(row.student),
					"outstanding_amount": get_student_outstanding(row.student),
				},
			)
		return len(rows)

	def get_overall_grades(self):
		grades = {}
		for row in frappe.get_all(
			"Grade Book",
			filters={
				"course": self.from_course,
				"student_batch": self.from_student_batch,
				"status": "Computed",
			},
			fields=["student", "overall_grade"],
			order_by="modified desc",
		):
			grades.setdefault(row.student, row.overall_grade)
		return grades

	# ------------------------------------------------------------ processing

	def enqueue_processing(self, only_failed=False):
		job_id = f"student_promotion::{self.name}"
		if is_job_enqueued(job_id):
			frappe.throw(_("This promotion is already being processed."))

		frappe.enqueue(
			process_promotion,
			queue="long",
			timeout=3600,
			job_id=job_id,
			enqueue_after_commit=True,
			now=frappe.flags.in_test,
			name=self.name,
			only_failed=only_failed,
		)

	@frappe.whitelist(methods=["POST"])
	def retry_failed(self):
		if self.docstatus != 1:
			frappe.throw(_("Submit the promotion first."))
		if not any(row.row_status == ROW_FAILED for row in self.students):
			frappe.throw(_("There are no failed rows to retry."))
		self.check_permission("submit")
		self.db_set("status", "Queued")
		self.enqueue_processing(only_failed=True)

	def process(self, only_failed=False):
		self.db_set("status", "In Progress", notify=True)
		rows = [
			row
			for row in self.students
			if row.row_status != ROW_DONE and (not only_failed or row.row_status == ROW_FAILED)
		]

		for count, row in enumerate(rows, start=1):
			frappe.db.savepoint("promotion_row")
			try:
				new_enrollment = self.process_row(row)
				row.db_set({"row_status": ROW_DONE, "error": None, "new_enrollment": new_enrollment})
			except Exception as e:
				frappe.db.rollback(save_point="promotion_row")
				frappe.clear_messages()
				frappe.log_error(
					title=_("Student Promotion {0} failed for {1}").format(self.name, row.student),
					message=frappe.get_traceback(),
				)
				row.db_set({"row_status": ROW_FAILED, "error": cstr(e)[:500]})

			frappe.publish_realtime(
				PROGRESS_EVENT,
				{"name": self.name, "progress": count, "total": len(rows)},
				doctype=self.doctype,
				docname=self.name,
			)
			if not frappe.flags.in_test:
				# keep each finished student even if a later one stops the job
				frappe.db.commit()  # nosemgrep

		failed = any(row.row_status == ROW_FAILED for row in self.students)
		self.db_set("status", "Partly Failed" if failed else "Completed", notify=True)

	def process_row(self, row):
		# finish the year first, so a student who repeats is not a duplicate of themself;
		# the caller's savepoint undoes this if the new enrollment fails
		frappe.db.set_value("Course Enrollment", row.from_enrollment, "status", STATUS_FINISHED)

		new_enrollment = None
		if row.outcome in ENROLLING_OUTCOMES:
			new_enrollment = self.make_enrollment(row).name

		if row.outcome in LEAVING_OUTCOMES:
			values = {
				"enabled": 0,
				"date_of_leaving": self.leaving_date,
				"reason_for_leaving": row.reason_for_leaving
				or (_("Graduated") if row.outcome == GRADUATE else None),
			}
			if row.outcome == GRADUATE:
				values["alumni"] = 1
			frappe.db.set_value("Student", row.student, values)

		return new_enrollment

	def make_enrollment(self, row):
		promoted = row.outcome == PROMOTE
		enrollment = frappe.get_doc(
			{
				"doctype": "Course Enrollment",
				"student": row.student,
				"course": self.to_course if promoted else self.from_course,
				"company": self.company,
				"admission_register": self.to_admission_register,
				"enrollment_date": self.enrollment_date,
				"fee_term": self.to_fee_term if promoted else None,
				"student_batch": self.to_student_batch if promoted else self.repeat_student_batch,
				"student_promotion": self.name,
				"previous_enrollment": row.from_enrollment,
				"status": STATUS_RUNNING,
			}
		)
		enrollment.insert(ignore_permissions=True)
		enrollment.submit()
		return enrollment

	def reverse(self):
		for row in self.students:
			if row.new_enrollment:
				enrollment = frappe.get_doc("Course Enrollment", row.new_enrollment)
				if enrollment.docstatus == 1:
					enrollment.flags.ignore_permissions = True
					enrollment.cancel()

			if row.row_status == ROW_DONE:
				frappe.db.set_value("Course Enrollment", row.from_enrollment, "status", STATUS_RUNNING)
				if row.outcome in LEAVING_OUTCOMES:
					frappe.db.set_value(
						"Student",
						row.student,
						{"enabled": 1, "date_of_leaving": None, "reason_for_leaving": None, "alumni": 0},
					)


def process_promotion(name, only_failed=False):
	frappe.get_doc("Student Promotion", name).process(only_failed=only_failed)
