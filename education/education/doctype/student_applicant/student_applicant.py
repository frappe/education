# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt


import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, getdate, now_datetime, today

from education.education.doctype.admission_register.admission_register import (
	STATUS_ADMISSION_OPEN,
)
from education.education.doctype.admission_template.eligibility import (
	NOT_ELIGIBLE,
	EligibilityCheck,
)
from education.education.doctype.student_applicant.documents import (
	DOCUMENT_REJECTED,
	ApplicantDocuments,
)
from education.education.doctype.student_applicant.notifications import (
	TEMPLATE_DOCUMENT_REJECTED,
	send_applicant_email,
)
from education.education.doctype.student_applicant.pipeline import (
	ADMITTED,
	APPLIED,
	APPROVED,
	DECLINED,
	DRAFT,
	IN_REVIEW,
	OFFERED,
	REJECTED,
	SEAT_HOLDING_STATUSES,
	UNDER_REVIEW,
	WAITLISTED,
	WITHDRAWN,
	ApplicantPipeline,
)
from education.education.doctype.student_applicant.student_record import (
	ApplicantStudentRecord,
	get_student_details,
)
from education.education.doctype.student_batch_name.student_batch_name import (
	validate_batch_capacity,
)

APPLICANT_ROLE = "Admissions Applicant"
ADMISSIONS_MANAGER_ROLES = {"Education Manager", "System Manager"}
DEFAULT_OFFER_VALIDITY_DAYS = 14
FINAL_STATUSES = (ADMITTED, REJECTED, DECLINED, WITHDRAWN)
REGISTER_FIELDS = (
	"company",
	"academic_year",
	"academic_term",
	"admission_based_on",
	"registration_fee",
	"registration_fee_item",
	"registration_fee_amount",
	"admission_template",
)


class StudentApplicant(ApplicantPipeline, ApplicantDocuments, ApplicantStudentRecord, Document):
	def autoname(self):
		from frappe.model.naming import set_name_by_naming_series

		set_name_by_naming_series(self)

	def onload(self):
		self.set_onload("uses_offer", self.requires_offer_acceptance())
		if self.application_status in IN_REVIEW:
			self.set_onload("admission_blockers", self.get_admission_blockers())

	def validate(self):
		self.set_title()
		self.set_register_defaults()
		self.set_email_from_applicant_user()
		self.validate_dates()
		self.validate_term()
		self.populate_from_student()
		self.validate_email_address()
		self.validate_one_application_per_register()
		self.validate_admission_register()
		self.validate_student_batch(check_capacity=self.has_value_changed("student_batch"))
		self.set_template_rows()
		self.update_document_statuses()
		self.validate_answer_values()
		self.set_eligibility()
		self.validate_status_change()

		if self.course_fee_amount and self.course_fee_amount <= 0:
			frappe.throw(_("Course Fee Amount must be greater than 0."))

	def on_update(self):
		self.on_status_change()

	# Applicant actions. The portal API calls these after checking that the user owns the application.

	def submit_for_review(self):
		if self.application_status != DRAFT:
			frappe.throw(_("Only a Draft application can be submitted."))

		validate_register_open(self.admission_register)
		self.validate_submission_fields()
		self.validate_mandatory_answers()
		self.validate_documents_uploaded()
		result = EligibilityCheck(self).evaluate()
		if result.blocking:
			frappe.throw("<br>".join(result.blocking), title=_("Not Eligible"))

		self.submitted_on = now_datetime()
		self.set_status(APPLIED)

	def accept_offer(self):
		self.validate_offer_open()
		# eligibility was checked by staff when they made the offer
		return self.approve_application(check_eligibility=False)

	def decline_offer(self):
		self.validate_offer_open()
		self.responded_on = today()
		self.set_status(DECLINED, _("Declined by the applicant."))

	def withdraw(self):
		if self.application_status in FINAL_STATUSES:
			frappe.throw(
				_("An application with the status {0} cannot be withdrawn.").format(self.application_status)
			)
		self.set_status(WITHDRAWN, _("Withdrawn by the applicant."))

	# Staff actions

	@frappe.whitelist(methods=["POST"])
	def submit_application(self):
		self.check_permission("write")
		self.submit_for_review()

	@frappe.whitelist(methods=["POST"])
	def start_review(self):
		self.check_permission("write")
		self.set_status(UNDER_REVIEW)

	@frappe.whitelist(methods=["POST"])
	def waitlist(self, reason: str | None = None):
		self.check_permission("write")
		self.set_status(WAITLISTED, reason)

	@frappe.whitelist(methods=["POST"])
	def reopen(self):
		self.check_permission("write")
		if self.application_status not in (REJECTED, DECLINED):
			frappe.throw(_("Only Rejected or Declined applications can be reopened."))
		self.set_status(UNDER_REVIEW)

	@frappe.whitelist(methods=["POST"])
	def reject(self, reason: str | None = None):
		self.check_permission("write")
		self.set_status(REJECTED, reason)
		frappe.msgprint(_("Application has been rejected."), alert=True)

	@frappe.whitelist(methods=["POST"])
	def make_offer(self, offer_expiry_date: str | None = None, ignore_eligibility: bool = False):
		self.check_permission("write")
		if not self.requires_offer_acceptance():
			frappe.throw(_("The Admission Template does not use offers. Approve the application instead."))

		self.validate_ready_for_admission(self.get_eligibility_override(ignore_eligibility))
		self.offered_on = today()
		self.offer_expiry_date = offer_expiry_date or add_days(today(), self.get_offer_validity_days())
		if getdate(self.offer_expiry_date) < getdate(today()):
			frappe.throw(_("Offer Expiry Date cannot be in the past."))
		self.set_status(OFFERED)

	@frappe.whitelist(methods=["POST"])
	def approve(self, ignore_eligibility: bool = False):
		"""Create or update the Student and mark the application as Approved."""
		self.check_permission("write")
		if self.requires_offer_acceptance() and self.application_status != OFFERED:
			frappe.throw(_("Make an offer first. The application is approved when the offer is accepted."))

		student = self.approve_application(self.get_eligibility_override(ignore_eligibility))
		frappe.msgprint(
			_("Student {0} has been updated.").format(student)
			if self.is_already_a_student
			else _("Student {0} has been created.").format(student),
			alert=True,
		)
		return student

	@frappe.whitelist(methods=["POST"])
	def verify_document(self, row_name: str, status: str, remarks: str | None = None):
		self.check_permission("write")
		row = self.set_document_review(row_name, status, remarks)
		self.save()
		if row.status == DOCUMENT_REJECTED:
			send_applicant_email(
				self,
				TEMPLATE_DOCUMENT_REJECTED,
				context={"document_type": row.document_type, "remarks": row.remarks},
			)

	@frappe.whitelist(methods=["POST"])
	def enroll_in_course(self):
		"""Enroll the approved student in the selected course."""
		self.check_permission("write")
		if self.application_status != APPROVED:
			frappe.throw(_("Only approved applications can be enrolled."))
		if not self.student:
			frappe.throw(_("No Student is linked to this application. Please approve it first."))
		if not self.student_batch:
			frappe.throw(_("Student Batch is required before the student can be enrolled."))

		enrollment = self.create_course_enrollment()
		self.set_status(ADMITTED)
		return enrollment.name

	# Form helpers

	@frappe.whitelist()
	def get_student_details(self):
		if not self.is_already_a_student or not self.student:
			return {}
		return get_student_details(self.student)

	@frappe.whitelist()
	def get_admission_register_details(self):
		"""Return details of the linked Admission Register to populate the form."""
		if not self.admission_register:
			return {}

		register = frappe.get_doc("Admission Register", self.admission_register)
		return {
			"admission_based_on": register.admission_based_on,
			"academic_year": register.academic_year,
			"academic_term": register.academic_term,
			"course": register.course,
			"program": register.program,
			"registration_fee_item": register.registration_fee_item,
			"registration_fee": register.registration_fee,
			"registration_fee_amount": register.registration_fee_amount,
			"courses": [row.course for row in register.courses],
		}

	@frappe.whitelist()
	def get_course_fee_amount(self):
		if self.admission_based_on == "Course":
			return frappe.db.get_value("Admission Register", self.admission_register, "course_fee_amount")

		if self.admission_based_on == "Program":
			return frappe.db.get_value(
				"Admission Register Course",
				{"parent": self.admission_register, "course": self.course},
				"course_fee_amount",
			)

	def on_payment_authorized(self, *args, **kwargs):
		self.db_set("paid", 1)

	# Admission

	def approve_application(self, check_eligibility=True):
		self.validate_ready_for_admission(check_eligibility)
		student = self.save_student()
		self.student = student.name
		if self.application_status == OFFERED:
			self.responded_on = today()
		self.set_status(APPROVED)
		return student.name

	def validate_ready_for_admission(self, check_eligibility=True):
		if blockers := self.get_admission_blockers():
			frappe.throw("<br>".join(blockers), title=_("Not Ready for Admission"))

		self.validate_student_batch(check_capacity=True)
		if check_eligibility and self.eligibility_status == NOT_ELIGIBLE:
			frappe.throw(self.eligibility_notes, title=_("Not Eligible"))
		self.validate_register_capacity()

	def get_admission_blockers(self):
		"""What staff must finish before they can approve or make an offer. The form shows these too."""
		blockers = []
		labels = {"course": _("Course"), "fee_term": _("Fee Term"), "student_batch": _("Student Batch")}
		if missing := [label for field, label in labels.items() if not self.get(field)]:
			blockers.append(_("Set {0}.").format(", ".join(missing)))
		if unverified := self.get_unverified_documents():
			blockers.append(_("Verify {0}.").format(", ".join(unverified)))
		if self.requires_interview() and not self.has_passed_interview():
			blockers.append(_("Complete an Admission Interview with the result Pass."))
		return blockers

	def get_eligibility_override(self, ignore_eligibility):
		"""Return whether eligibility must be checked. Only managers may skip it."""
		if not ignore_eligibility:
			return True
		if not ADMISSIONS_MANAGER_ROLES & set(frappe.get_roles()):
			frappe.throw(_("Only an Education Manager can ignore the eligibility check."))
		self.add_comment(
			"Info", _("Eligibility check ignored. Notes: {0}").format(self.eligibility_notes or "-")
		)
		return False

	def requires_interview(self):
		template = self.get_template()
		return bool(template and template.requires_interview)

	def has_passed_interview(self):
		return bool(
			frappe.db.exists(
				"Admission Interview",
				{"student_applicant": self.name, "status": "Completed", "result": "Pass"},
			)
		)

	def validate_register_capacity(self):
		limit = cint(
			frappe.db.get_value("Admission Register", self.admission_register, "max_number_of_admissions")
		)
		if not limit:
			return
		taken = frappe.db.count(
			"Student Applicant",
			{
				"admission_register": self.admission_register,
				"application_status": ("in", SEAT_HOLDING_STATUSES),
				"name": ("!=", self.name),
			},
		)
		if taken >= limit:
			frappe.throw(
				_("Admission Register {0} is full: {1} places are offered or taken.").format(
					frappe.bold(self.admission_register), limit
				)
			)

	def validate_offer_open(self):
		if self.application_status != OFFERED:
			frappe.throw(_("There is no open offer on this application."))
		if self.offer_expiry_date and getdate(self.offer_expiry_date) < getdate(today()):
			frappe.throw(_("The offer expired on {0}.").format(frappe.format(self.offer_expiry_date, "Date")))

	def requires_offer_acceptance(self):
		template = self.get_template()
		return bool(template and template.requires_offer_acceptance)

	def get_offer_validity_days(self):
		template = self.get_template()
		return cint(template.offer_validity_days if template else 0) or DEFAULT_OFFER_VALIDITY_DAYS

	def create_course_enrollment(self):
		if not self.course:
			frappe.throw(_("Please select a Course to enroll the student in."))

		course_enrollment = frappe.get_doc(
			{
				"doctype": "Course Enrollment",
				"student": self.student,
				"course": self.course,
				"company": self.company,
				"admission_register": self.admission_register,
				"academic_term": self.academic_term,
				"enrollment_date": today(),
				"fee_term": self.fee_term,
				"student_applicant": self.name,
				"student_batch": self.student_batch,
			}
		)
		course_enrollment.insert(ignore_permissions=True)
		course_enrollment.submit()
		return course_enrollment

	# Validation

	def set_title(self):
		self.title = " ".join(name for name in (self.first_name, self.middle_name, self.last_name) if name)

	def set_register_defaults(self):
		if self.admission_register and (self.is_new() or self.has_value_changed("admission_register")):
			register = frappe.db.get_value(
				"Admission Register", self.admission_register, (*REGISTER_FIELDS, "course"), as_dict=True
			)
			for field in REGISTER_FIELDS:
				self.set(field, register.get(field))
			if register.admission_based_on == "Course":
				self.course = register.course
		self.set_course_defaults()

	def set_course_defaults(self):
		if not self.course:
			return
		if self.has_value_changed("course") or not self.course_fee_amount:
			self.course_fee_amount = self.get_course_fee_amount()
		if not self.fee_term:
			self.fee_term = frappe.db.get_value("Course", self.course, "fee_term")

	def set_email_from_applicant_user(self):
		if self.applicant_user:
			self.email_address = frappe.db.get_value("User", self.applicant_user, "email")

	def set_eligibility(self):
		if not self.admission_register:
			return
		result = EligibilityCheck(self).evaluate()
		self.eligibility_status = result.status
		self.eligibility_notes = result.notes

	def validate_submission_fields(self):
		labels = {"date_of_birth": _("Date of Birth"), "course": _("Course")}
		missing = [label for field, label in labels.items() if not self.get(field)]
		if missing:
			frappe.throw(_("Fill in these fields: {0}").format(", ".join(missing)))

	def validate_dates(self):
		if self.date_of_birth and getdate(self.date_of_birth) >= getdate():
			frappe.throw(_("Date of Birth cannot be greater than today."))

	def validate_term(self):
		if self.academic_year and self.academic_term:
			actual_academic_year = frappe.db.get_value("Academic Term", self.academic_term, "academic_year")
			if actual_academic_year != self.academic_year:
				frappe.throw(
					_("Academic Term {0} does not belong to Academic Year {1}").format(
						self.academic_term, self.academic_year
					)
				)

	def validate_email_address(self):
		"""Email is mandatory when a user has to be created for the student upon admission."""
		if not self.email_address and not frappe.db.get_single_value(
			"Education Settings", "user_creation_skip"
		):
			frappe.throw(
				_("Email Address is mandatory as a user will be created for the student upon admission.")
			)

		if not self.email_address:
			return

		email = self.email_address.strip().lower()
		# after approval the linked Student has the same email
		linked_student = self.student
		student_with_email = frappe.db.sql(
			"""
			SELECT name FROM `tabStudent`
			WHERE name != %s
				AND (
					lower(trim(ifnull(email_address, ''))) = %s
					OR lower(trim(ifnull(student_email_id, ''))) = %s
				)
			LIMIT 1
			""",
			(linked_student or "", email, email),
			as_dict=True,
		)
		if student_with_email:
			frappe.throw(
				_("Email Address {0} is already in use by Student {1}.").format(
					frappe.bold(self.email_address),
					frappe.bold(student_with_email[0].name),
				)
			)

	def validate_one_application_per_register(self):
		"""One application per person per register, whatever the status of the earlier one."""
		if not self.admission_register:
			return

		for field in ("email_address", "applicant_user"):
			if not self.get(field):
				continue
			other = frappe.db.get_value(
				"Student Applicant",
				{
					"admission_register": self.admission_register,
					field: self.get(field),
					"name": ("!=", self.name or ""),
				},
			)
			if other:
				frappe.throw(
					_("{0} already applied to {1} in Student Applicant {2}.").format(
						frappe.bold(self.get(field)), frappe.bold(self.admission_register), frappe.bold(other)
					)
				)

	def validate_admission_register(self):
		if not self.admission_register:
			return

		if frappe.db.get_value("Admission Register", self.admission_register, "docstatus") != 1:
			frappe.throw(_("Admission Register {0} must be submitted.").format(self.admission_register))

		if self.is_new() or self.has_value_changed("admission_register"):
			validate_register_open(self.admission_register)

		if self.admission_based_on == "Program" and self.course:
			if self.course not in self.get_register_courses():
				frappe.throw(
					_("Course {0} is not offered in Admission Register {1}.").format(
						self.course, self.admission_register
					)
				)

	def validate_student_batch(self, check_capacity=True):
		if not self.student_batch:
			return

		batch = frappe.db.get_value(
			"Student Batch Name",
			self.student_batch,
			["course", "disabled"],
			as_dict=True,
		)
		if not batch:
			frappe.throw(_("Student Batch {0} does not exist.").format(frappe.bold(self.student_batch)))

		if self.course and batch.course != self.course:
			frappe.throw(
				_("Batch {0} belongs to Course {1}, not to Course {2}.").format(
					frappe.bold(self.student_batch),
					frappe.bold(batch.course),
					frappe.bold(self.course),
				)
			)

		if batch.disabled:
			frappe.throw(_("Batch {0} is disabled.").format(frappe.bold(self.student_batch)))

		if check_capacity:
			validate_batch_capacity(self.student_batch, exclude_applicant=self.name)

	def get_register_courses(self):
		return frappe.get_all(
			"Admission Register Course",
			filters={
				"parenttype": "Admission Register",
				"parent": self.admission_register,
			},
			pluck="course",
		)


def validate_register_open(admission_register):
	register = frappe.db.get_value(
		"Admission Register",
		admission_register,
		["docstatus", "status", "end_date"],
		as_dict=True,
	)
	if not register or register.docstatus != 1 or register.status != STATUS_ADMISSION_OPEN:
		frappe.throw(_("Admission is not open for Admission Register {0}.").format(admission_register))

	if register.end_date and getdate(today()) > getdate(register.end_date):
		frappe.throw(
			_("The admission period for {0} ended on {1}.").format(
				admission_register, frappe.bold(frappe.format(register.end_date, "Date"))
			)
		)


def is_portal_user(user):
	return frappe.get_cached_value("User", user, "user_type") == "Website User"


def has_permission(doc, ptype=None, user=None):
	"""Portal users see only their own applications. Desk users are not restricted here."""
	user = user or frappe.session.user
	if not is_portal_user(user):
		return True
	return doc.applicant_user == user


def get_permission_query_conditions(user=None):
	user = user or frappe.session.user
	if not is_portal_user(user):
		return ""
	return f"`tabStudent Applicant`.`applicant_user` = {frappe.db.escape(user)}"
