# Copyright (c) 2015, Frappe Technologies and contributors
# For license information, please see license.txt


import frappe
from frappe import _
from frappe.model import no_value_fields, table_fields
from frappe.model.document import Document
from frappe.model.mapper import get_mapped_doc
from frappe.utils import add_days, cint, cstr, flt, get_link_to_form, getdate, now_datetime, today

from education.education.doctype.admission_register.admission_register import (
	REGISTER_TYPE_CONTINUING,
	STATUS_ADMISSION_OPEN,
)
from education.education.doctype.student_batch_name.student_batch_name import (
	validate_batch_capacity,
)
from education.education.utils import as_administrator, is_admissions_staff, make_student_invoice

STUDENT_FIELDS = (
	"first_name",
	"middle_name",
	"last_name",
	"email_address",
	"image",
	"date_of_birth",
	"gender",
	"blood_group",
	"student_mobile_number",
	"nationality",
	"address_line_1",
	"address_line_2",
	"city",
	"state",
	"pincode",
	"country",
)

STATUS_DRAFT = "Draft"
STATUS_APPLIED = "Applied"
STATUS_UNDER_REVIEW = "Under Review"
STATUS_INTERVIEW = "Interview"
STATUS_WAITLISTED = "Waitlisted"
STATUS_OFFERED = "Offered"
STATUS_APPROVED = "Approved"
STATUS_ADMITTED = "Admitted"
STATUS_REJECTED = "Rejected"
STATUS_DECLINED = "Declined"
STATUS_WITHDRAWN = "Withdrawn"

# Statuses an application can move to from each status.
STATUS_TRANSITIONS = {
	STATUS_DRAFT: {STATUS_APPLIED, STATUS_WITHDRAWN},
	STATUS_APPLIED: {
		STATUS_UNDER_REVIEW,
		STATUS_INTERVIEW,
		STATUS_WAITLISTED,
		STATUS_OFFERED,
		STATUS_APPROVED,
		STATUS_REJECTED,
		STATUS_WITHDRAWN,
	},
	STATUS_UNDER_REVIEW: {
		STATUS_INTERVIEW,
		STATUS_WAITLISTED,
		STATUS_OFFERED,
		STATUS_APPROVED,
		STATUS_REJECTED,
		STATUS_WITHDRAWN,
	},
	STATUS_INTERVIEW: {
		STATUS_UNDER_REVIEW,
		STATUS_WAITLISTED,
		STATUS_OFFERED,
		STATUS_APPROVED,
		STATUS_REJECTED,
		STATUS_WITHDRAWN,
	},
	STATUS_WAITLISTED: {
		STATUS_UNDER_REVIEW,
		STATUS_INTERVIEW,
		STATUS_OFFERED,
		STATUS_APPROVED,
		STATUS_REJECTED,
		STATUS_WITHDRAWN,
	},
	STATUS_OFFERED: {STATUS_APPROVED, STATUS_DECLINED, STATUS_REJECTED, STATUS_WITHDRAWN},
	STATUS_APPROVED: {STATUS_ADMITTED, STATUS_REJECTED},
	STATUS_REJECTED: {STATUS_UNDER_REVIEW, STATUS_OFFERED, STATUS_APPROVED},
	STATUS_DECLINED: {STATUS_OFFERED},
	STATUS_WITHDRAWN: set(),
	STATUS_ADMITTED: set(),
}

# Statuses staff can set by editing the field, such as by moving a card on the Kanban board.
# The others have side effects and need their action button.
MANUAL_STATUSES = {STATUS_UNDER_REVIEW, STATUS_INTERVIEW, STATUS_WAITLISTED, STATUS_REJECTED}

# Statuses that use up a place in the Admission Register.
PLACE_TAKEN_STATUSES = (STATUS_OFFERED, STATUS_APPROVED, STATUS_ADMITTED)

# Statuses in which an applicant can still upload or replace documents.
DOCUMENT_UPLOAD_STATUSES = (
	STATUS_DRAFT,
	STATUS_APPLIED,
	STATUS_UNDER_REVIEW,
	STATUS_INTERVIEW,
	STATUS_WAITLISTED,
	STATUS_OFFERED,
)

# Fields an applicant may change on the website while the application is a Draft.
APPLICANT_FIELDS = {
	"admission_register",
	"course",
	"first_name",
	"middle_name",
	"last_name",
	"date_of_birth",
	"gender",
	"blood_group",
	"student_mobile_number",
	"nationality",
	"previous_school",
	"previous_qualification",
	"previous_score",
	"address_line_1",
	"address_line_2",
	"city",
	"state",
	"pincode",
	"country",
	"siblings",
}

DOCUMENT_PENDING = "Pending"
DOCUMENT_SUBMITTED = "Submitted"
DOCUMENT_VERIFIED = "Verified"
DOCUMENT_REJECTED = "Rejected"

ELIGIBLE = "Eligible"
NEEDS_REVIEW = "Needs Review"
NOT_ELIGIBLE = "Not Eligible"
ELIGIBILITY_RANK = {ELIGIBLE: 0, NEEDS_REVIEW: 1, NOT_ELIGIBLE: 2}

NUMERIC_CRITERIA = ("Age", "Previous Score")
APPLICANT_ROLE = "Admissions Applicant"
OFFER_LETTER_PRINT_FORMAT = "Admission Offer Letter"


class StudentApplicant(Document):
	def autoname(self):
		from frappe.model.naming import set_name_by_naming_series

		set_name_by_naming_series(self)

	def onload(self):
		deposit_amount = (
			frappe.db.get_value("Admission Register", self.admission_register, "deposit_amount")
			if self.admission_register
			else 0
		)
		self.set_onload("requires_offer_acceptance", self.requires_offer_acceptance())
		self.set_onload("has_deposit", flt(deposit_amount) > 0)

	def before_insert(self):
		self.set_initial_status()

	def validate(self):
		self.validate_applicant_changes()
		self.validate_manual_status_change()
		self.set_title()
		self.validate_dates()
		self.set_register_defaults()
		self.validate_term()
		self.populate_from_student()
		self.set_email_from_applicant_user()
		self.validate_one_application_per_register()
		self.validate_email_address()
		self.validate_admission_register()
		self.validate_student_batch()
		self.set_required_documents()
		self.update_document_statuses()
		self.check_eligibility()

		if self.course_fee_amount and self.course_fee_amount <= 0:
			frappe.throw(_("Course Fee Amount must be greater than 0."))

		if not self.fee_term:
			frappe.throw(_("Fee Term is required."))

	# ------------------------------------------------------------------ status

	def set_initial_status(self):
		"""Website applications start as Draft and belong to the user who made them."""
		if frappe.flags.in_import:
			return

		if not is_admissions_staff():
			self.application_status = STATUS_DRAFT
			self.applicant_user = frappe.session.user
			add_applicant_role(frappe.session.user)
		elif self.application_status not in (STATUS_DRAFT, STATUS_APPLIED):
			self.application_status = STATUS_APPLIED

	def set_email_from_applicant_user(self):
		"""A student applying on the website uses their own account, whose email becomes
		their student login after admission."""
		if self.applicant_user:
			self.email_address = (
				frappe.db.get_value("User", self.applicant_user, "email") or self.applicant_user
			)

	def validate_one_application_per_register(self):
		if not self.applicant_user or not self.admission_register:
			return
		if not (self.is_new() or self.has_value_changed("admission_register")):
			return

		existing = frappe.db.get_value(
			"Student Applicant",
			{
				"applicant_user": self.applicant_user,
				"admission_register": self.admission_register,
				"name": ("!=", self.name or ""),
			},
			"name",
		)
		if existing:
			frappe.throw(
				_("You have already applied for {0}. Open your application {1} instead.").format(
					frappe.bold(self.admission_register),
					f'<a href="/student-applicant/{existing}">{existing}</a>',
				),
				title=_("Already Applied"),
			)

	def validate_manual_status_change(self):
		"""Check a status changed by editing the field, such as from the Kanban board."""
		if self.is_new() or frappe.flags.in_import or not self.has_value_changed("application_status"):
			return

		old_status = self.get_doc_before_save().application_status
		new_status = self.application_status
		if new_status not in MANUAL_STATUSES:
			frappe.throw(
				_("Use the action buttons on the application to move it to {0}.").format(
					frappe.bold(_(new_status))
				),
				title=_("Not Allowed"),
			)
		validate_transition(old_status, new_status)

	def set_status(self, status, reason=None, values=None):
		"""Move the application to a status and record who did it."""
		old_status = self.application_status
		validate_transition(old_status, status)

		updates = {"application_status": status}
		if reason is not None:
			updates["status_reason"] = reason
		updates.update(values or {})
		self.db_set(updates, notify=True)

		comment = _("Status changed from {0} to {1}.").format(_(old_status), _(status))
		if reason:
			comment += " " + reason
		self.add_comment("Info", comment)

	def check_admissions_staff(self):
		if not is_admissions_staff():
			frappe.throw(_("Only admissions staff can do this."), frappe.PermissionError)
		self.check_permission("write")

	def get_template(self):
		if not self.admission_template:
			return frappe._dict()
		return frappe.get_cached_doc("Admission Template", self.admission_template)

	def requires_offer_acceptance(self):
		return bool(self.admission_template and cint(self.get_template().requires_offer_acceptance))

	# ------------------------------------------------------------ applicant edits

	def validate_applicant_changes(self):
		"""Applicants may edit their details only while the application is a Draft, and may
		only upload documents after that. Everything else is for admissions staff."""
		if self.is_new() or is_admissions_staff():
			return

		before = self.get_doc_before_save()
		if not before:
			return

		is_draft = before.application_status == STATUS_DRAFT
		for df in self.meta.fields:
			if df.fieldtype in no_value_fields or df.fetch_from or df.fieldname == "documents":
				continue
			if is_draft and df.fieldname in APPLICANT_FIELDS:
				continue
			if not field_changed(df, self, before):
				continue

			if df.fieldname in APPLICANT_FIELDS:
				frappe.throw(
					_("This application has been submitted and can no longer be edited."),
					frappe.PermissionError,
				)
			frappe.throw(
				_("You cannot change {0} on this application.").format(frappe.bold(_(df.label))),
				frappe.PermissionError,
			)

		self.validate_applicant_document_changes(before)

	def validate_applicant_document_changes(self, before):
		old_rows = {row.name: row for row in before.documents}
		if {row.name for row in self.documents} != set(old_rows):
			frappe.throw(_("You cannot add or remove required documents."), frappe.PermissionError)

		for row in self.documents:
			old = old_rows[row.name]
			for fieldname in (
				"document_type",
				"mandatory",
				"status",
				"remarks",
				"verified_by",
				"verified_on",
			):
				if cstr(row.get(fieldname)) != cstr(old.get(fieldname)):
					frappe.throw(
						_("You cannot change the {0} of a document.").format(
							_(row.meta.get_label(fieldname))
						),
						frappe.PermissionError,
					)

			if row.file != old.file:
				if self.application_status not in DOCUMENT_UPLOAD_STATUSES:
					frappe.throw(_("Documents can no longer be changed on this application."))
				if old.status == DOCUMENT_VERIFIED:
					frappe.throw(
						_("{0} has been verified and cannot be replaced.").format(
							frappe.bold(row.document_type)
						)
					)

	# ------------------------------------------------------------ basic details

	def set_title(self):
		self.title = " ".join(name for name in (self.first_name, self.middle_name, self.last_name) if name)

	def validate_dates(self):
		if self.date_of_birth and getdate(self.date_of_birth) >= getdate():
			frappe.throw(_("Date of Birth cannot be greater than today."))

	def set_register_defaults(self):
		"""Take the intake details from the Admission Register, so a website form only needs
		the register and the course."""
		if not self.admission_register:
			return

		register = frappe.db.get_value(
			"Admission Register",
			self.admission_register,
			[
				"admission_based_on",
				"academic_year",
				"academic_term",
				"company",
				"course",
				"registration_fee",
				"registration_fee_item",
				"registration_fee_amount",
			],
			as_dict=True,
		)
		if not register:
			return

		self.admission_based_on = register.admission_based_on
		self.academic_year = register.academic_year
		self.academic_term = register.academic_term
		self.company = register.company
		self.registration_fee = register.registration_fee
		self.registration_fee_item = register.registration_fee_item
		self.registration_fee_amount = register.registration_fee_amount

		if register.admission_based_on == "Course":
			self.course = register.course

		if not self.course:
			return

		if not self.fee_term or self.has_value_changed("course"):
			self.fee_term = frappe.db.get_value("Course", self.course, "fee_term")

		from education.education.doctype.course_enrollment.course_enrollment import get_course_fee

		self.course_fee_amount = get_course_fee(self.admission_register, self.course) or None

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
		linked_student = self.student if self.is_already_a_student else None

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
			(linked_student or self.student or "", email, email),
			as_dict=True,
		)
		if student_with_email:
			frappe.throw(
				_("Email Address {0} is already in use by Student {1}.").format(
					frappe.bold(self.email_address),
					frappe.bold(student_with_email[0].name),
				)
			)

		other_applicants = frappe.db.sql(
			"""
			SELECT name, student, application_status
			FROM `tabStudent Applicant`
			WHERE lower(trim(email_address)) = %s
				AND name != %s
			""",
			(email, self.name or ""),
			as_dict=True,
		)
		for other in other_applicants:
			if other.application_status in (STATUS_REJECTED, STATUS_DECLINED, STATUS_WITHDRAWN):
				continue
			if linked_student and other.student == linked_student:
				continue
			frappe.throw(
				_("Email Address {0} is already in use by Student Applicant {1}.").format(
					frappe.bold(self.email_address), frappe.bold(other.name)
				)
			)

	def populate_from_student(self):
		if not self.is_already_a_student or not self.student:
			return

		if not (
			self.is_new()
			or self.has_value_changed("student")
			or (self.has_value_changed("is_already_a_student") and self.is_already_a_student)
		):
			return

		self.set_student_details(frappe.get_doc("Student", self.student))

	def set_student_details(self, student):
		for field in STUDENT_FIELDS:
			self.set(field, student.get(field))

		self.set("guardians", [])
		for row in student.guardians or []:
			self.append(
				"guardians",
				{
					"guardian": row.guardian,
					"guardian_name": row.guardian_name,
					"relation": row.relation,
				},
			)

		self.set("siblings", [])
		for row in student.siblings or []:
			self.append(
				"siblings",
				{
					"studying_in_same_institute": row.studying_in_same_institute,
					"full_name": row.full_name,
					"gender": row.gender,
					"student": row.student,
					"institution": row.institution,
					"program": row.program,
					"date_of_birth": row.date_of_birth,
				},
			)

	@frappe.whitelist()
	def get_student_details(self):
		if not self.is_already_a_student or not self.student:
			return {}

		student = frappe.get_doc("Student", self.student)
		return {
			**{field: student.get(field) for field in STUDENT_FIELDS},
			"guardians": [
				{
					"guardian": row.guardian,
					"guardian_name": row.guardian_name,
					"relation": row.relation,
				}
				for row in student.guardians or []
			],
			"siblings": [
				{
					"studying_in_same_institute": row.studying_in_same_institute,
					"full_name": row.full_name,
					"gender": row.gender,
					"student": row.student,
					"institution": row.institution,
					"program": row.program,
					"date_of_birth": row.date_of_birth,
				}
				for row in student.siblings or []
			],
		}

	def validate_admission_register(self):
		if not self.admission_register:
			return

		register = frappe.db.get_value(
			"Admission Register",
			self.admission_register,
			["docstatus", "status", "end_date", "register_type"],
			as_dict=True,
		)
		if not register or register.docstatus != 1:
			frappe.throw(_("Admission Register {0} must be submitted.").format(self.admission_register))

		if register.register_type == REGISTER_TYPE_CONTINUING:
			frappe.throw(
				_(
					"Admission Register {0} is for continuing students. Use a Student Promotion to enroll them."
				).format(self.admission_register)
			)

		is_new_application = self.is_new() or self.has_value_changed("admission_register")
		if is_new_application:
			validate_register_open(self.admission_register, register)

		if self.admission_based_on == "Program" and self.course:
			allowed_courses = self.get_register_courses()
			if self.course not in allowed_courses:
				frappe.throw(
					_("Course {0} is not offered in Admission Register {1}.").format(
						self.course, self.admission_register
					)
				)

	def validate_student_batch(self):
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

	# ------------------------------------------------------------ documents

	def set_required_documents(self):
		"""Add a row for each document the Admission Template asks for."""
		if not self.admission_template:
			return
		if not (self.is_new() or self.has_value_changed("admission_template")):
			return

		existing = {row.document_type: row for row in self.documents}
		for required in self.get_template().required_documents:
			row = existing.get(required.document_type)
			if row:
				row.mandatory = required.mandatory
			else:
				self.append(
					"documents",
					{
						"document_type": required.document_type,
						"mandatory": required.mandatory,
						"status": DOCUMENT_PENDING,
					},
				)

	def update_document_statuses(self):
		"""An uploaded file needs verifying again; a removed one leaves the row Pending."""
		before = self.get_doc_before_save()
		old_files = {row.name: row.file for row in before.documents} if before else {}

		for row in self.documents:
			if row.name in old_files and old_files[row.name] != row.file:
				row.status = DOCUMENT_SUBMITTED if row.file else DOCUMENT_PENDING
				row.verified_by = None
				row.verified_on = None
			elif not row.file:
				row.status = DOCUMENT_PENDING
			elif row.status == DOCUMENT_PENDING:
				row.status = DOCUMENT_SUBMITTED

			if row.file:
				validate_file_type(row.document_type, row.file)

	@frappe.whitelist(methods=["POST"])
	def verify_document(self, row_name: str, status: str, remarks: str | None = None):
		"""Mark an uploaded document as Verified or Rejected."""
		self.check_admissions_staff()
		if status not in (DOCUMENT_VERIFIED, DOCUMENT_REJECTED):
			frappe.throw(_("Status must be Verified or Rejected."))

		row = next((row for row in self.documents if row.name == row_name), None)
		if not row:
			frappe.throw(_("Document row {0} was not found.").format(row_name))
		if not row.file:
			frappe.throw(_("No file has been uploaded for {0}.").format(frappe.bold(row.document_type)))
		if status == DOCUMENT_REJECTED and not remarks:
			frappe.throw(_("Give a reason, so the applicant knows what to upload instead."))

		row.status = status
		row.remarks = remarks
		row.verified_by = frappe.session.user
		row.verified_on = now_datetime()
		self.save()

	def get_documents_not_uploaded(self):
		return [row.document_type for row in self.documents if row.mandatory and not row.file]

	def validate_documents_verified(self):
		pending = [
			row.document_type for row in self.documents if row.mandatory and row.status != DOCUMENT_VERIFIED
		]
		if pending:
			frappe.throw(
				_("These mandatory documents are not verified yet: {0}").format(
					", ".join(frappe.bold(name) for name in pending)
				),
				title=_("Documents Not Verified"),
			)

	# ------------------------------------------------------------ eligibility

	def check_eligibility(self):
		"""Check the register's minimum age and the template's rules, and record the result."""
		if not self.admission_register:
			return

		register = frappe.db.get_value(
			"Admission Register",
			self.admission_register,
			["minimum_age", "age_as_of_date", "academic_year"],
			as_dict=True,
		)
		rules = []
		if cint(register.minimum_age):
			rules.append(
				frappe._dict(
					criterion="Age",
					operator=">=",
					value=cstr(register.minimum_age),
					on_fail="Reject",
					message=_("The applicant must be at least {0} years old.").format(register.minimum_age),
				)
			)
		rules.extend(self.get_template().get("eligibility_rules") or [])

		as_of = register.age_as_of_date or frappe.db.get_value(
			"Academic Year", register.academic_year, "year_start_date"
		)
		status = ELIGIBLE
		notes = []
		for rule in rules:
			actual = self.get_criterion_value(rule.criterion, as_of)
			if actual is None:
				notes.append(_("{0} is not given.").format(_(rule.criterion)))
				status = worse_eligibility(status, NEEDS_REVIEW)
				continue

			if evaluate_rule(actual, rule.operator, rule.value):
				continue

			notes.append(
				rule.message or _("{0} must be {1} {2}.").format(_(rule.criterion), rule.operator, rule.value)
			)
			status = worse_eligibility(status, NOT_ELIGIBLE if rule.on_fail == "Reject" else NEEDS_REVIEW)

		self.eligibility_status = status
		self.eligibility_notes = "\n".join(notes)

	def get_criterion_value(self, criterion, as_of=None):
		if criterion == "Age":
			if not self.date_of_birth:
				return None
			return get_age(self.date_of_birth, as_of or today())
		if criterion == "Previous Score":
			# 0 is what an empty number field holds, so treat it as not given
			return flt(self.previous_score) or None
		if criterion == "Is Already a Student":
			return "Yes" if cint(self.is_already_a_student) else "No"

		value = self.get(frappe.scrub(criterion))
		return value or None

	# ------------------------------------------------------------ applicant steps

	def submit_application(self):
		"""Send a Draft application to the school."""
		if self.application_status != STATUS_DRAFT:
			frappe.throw(_("This application has already been submitted."))

		validate_register_open(self.admission_register)

		missing = self.get_documents_not_uploaded()
		if missing:
			frappe.throw(
				_("Upload these documents first: {0}").format(", ".join(frappe.bold(d) for d in missing)),
				title=_("Documents Missing"),
			)

		if self.eligibility_status == NOT_ELIGIBLE:
			frappe.throw(
				_("This application does not meet the admission requirements:")
				+ "<br>"
				+ "<br>".join(cstr(self.eligibility_notes).splitlines()),
				title=_("Not Eligible"),
			)

		self.set_status(STATUS_APPLIED, values={"application_date": today()})

	def withdraw(self):
		if STATUS_WITHDRAWN not in STATUS_TRANSITIONS.get(self.application_status, set()):
			frappe.throw(_("This application can no longer be withdrawn."))
		self.set_status(STATUS_WITHDRAWN, reason=_("Withdrawn by the applicant."))

	def respond_to_offer(self, accept):
		"""Accept or decline the offer."""
		if self.application_status != STATUS_OFFERED:
			frappe.throw(_("There is no open offer on this application."))

		if self.offer_expiry_date and getdate(self.offer_expiry_date) < getdate(today()):
			frappe.throw(
				_("This offer expired on {0}.").format(frappe.format(self.offer_expiry_date, "Date"))
			)

		if not cint(accept):
			self.set_status(STATUS_DECLINED, reason=_("Offer declined by the applicant."))
			return

		return self._approve()

	# ------------------------------------------------------------ staff actions

	@frappe.whitelist(methods=["POST"])
	def start_review(self):
		self.check_admissions_staff()
		self.set_status(STATUS_UNDER_REVIEW)

	@frappe.whitelist(methods=["POST"])
	def waitlist(self):
		self.check_admissions_staff()
		self.set_status(STATUS_WAITLISTED)

	@frappe.whitelist(methods=["POST"])
	def make_offer(self, offer_expiry_date: str | None = None, ignore_eligibility: bool = False):
		"""Offer a place. The applicant accepts it on the website."""
		self.check_admissions_staff()
		if not self.requires_offer_acceptance():
			frappe.throw(_("This admission does not use offers. Approve the application instead."))

		validate_transition(self.application_status, STATUS_OFFERED)
		self.validate_ready_for_admission(ignore_eligibility)
		self.validate_interview_passed()
		self.validate_register_capacity()

		template = self.get_template()
		if offer_expiry_date:
			expiry = getdate(offer_expiry_date)
		elif cint(template.offer_validity_days):
			expiry = getdate(add_days(today(), cint(template.offer_validity_days)))
		else:
			expiry = None
		if expiry and expiry < getdate(today()):
			frappe.throw(_("The offer expiry date cannot be in the past."))

		self.set_status(
			STATUS_OFFERED,
			reason="",
			values={
				"offered_on": today(),
				"offer_expiry_date": expiry,
			},
		)
		self.send_offer_letter()

	@frappe.whitelist(methods=["POST"])
	def approve(self, ignore_eligibility: bool = False):
		"""Create or update the Student and mark the application as Approved."""
		self.check_admissions_staff()
		return self._approve(ignore_eligibility)

	def _approve(self, ignore_eligibility=True):
		if self.application_status != STATUS_OFFERED:
			if self.requires_offer_acceptance():
				frappe.throw(
					_("Make an offer first. The application is approved when the applicant accepts it.")
				)
			validate_transition(self.application_status, STATUS_APPROVED)
			self.validate_ready_for_admission(ignore_eligibility)
			self.validate_interview_passed()
			self.validate_register_capacity()
		else:
			# checked when the offer was made, but the batch may have filled up since
			if not self.student_batch:
				frappe.throw(_("Student Batch is required before the application can be approved."))
			self.validate_student_batch()

		if self.is_already_a_student:
			if not self.student:
				frappe.throw(_("Please select the Student record to update."))
			student = self.update_student()
		else:
			student = self.create_student()

		self.db_set("student", student.name)
		self.set_status(STATUS_APPROVED, reason="")
		self.create_deposit_invoice_after_approval()

		frappe.msgprint(
			(
				_("Student {0} has been updated.").format(student.name)
				if self.is_already_a_student
				else _("Student {0} has been created.").format(student.name)
			),
			alert=True,
		)
		return student.name

	@frappe.whitelist(methods=["POST"])
	def reject(self, reason: str | None = None):
		"""Mark the application as Rejected without running full form validation."""
		self.check_admissions_staff()
		self.set_status(STATUS_REJECTED, reason=reason or "")
		frappe.msgprint(_("Application has been rejected."), alert=True)

	def validate_ready_for_admission(self, ignore_eligibility=False):
		if not self.student_batch:
			frappe.throw(_("Student Batch is required before a place can be offered."))
		self.validate_student_batch()

		if self.eligibility_status == NOT_ELIGIBLE and not cint(ignore_eligibility):
			frappe.throw(
				_("The applicant does not meet the admission requirements:")
				+ "<br>"
				+ "<br>".join(cstr(self.eligibility_notes).splitlines()),
				title=_("Not Eligible"),
			)

		self.validate_documents_verified()

	def validate_interview_passed(self):
		if not cint(self.get_template().requires_interview):
			return

		passed = frappe.db.exists(
			"Admission Interview",
			{"student_applicant": self.name, "docstatus": 1, "result": "Pass"},
		)
		if not passed:
			frappe.throw(
				_("The applicant needs a submitted Admission Interview with the result Pass."),
				title=_("Interview Required"),
			)

	def validate_register_capacity(self):
		"""Lock the register so two staff cannot fill the last place at the same time."""
		max_admissions = frappe.db.get_value(
			"Admission Register", self.admission_register, "max_number_of_admissions", for_update=True
		)
		if not cint(max_admissions):
			return

		taken = frappe.db.count(
			"Student Applicant",
			{
				"admission_register": self.admission_register,
				"application_status": ("in", PLACE_TAKEN_STATUSES),
				"name": ("!=", self.name),
			},
		)
		if taken >= cint(max_admissions):
			frappe.throw(
				_(
					"All {0} places in Admission Register {1} are taken. Waitlist the application instead."
				).format(cint(max_admissions), frappe.bold(self.admission_register)),
				title=_("No Places Left"),
			)

	def send_offer_letter(self):
		recipient = self.applicant_user or self.email_address
		if not recipient:
			return

		attachments = []
		if frappe.db.exists("Print Format", OFFER_LETTER_PRINT_FORMAT):
			attachments.append(
				{
					"print_format_attachment": 1,
					"doctype": self.doctype,
					"name": self.name,
					"print_format": OFFER_LETTER_PRINT_FORMAT,
				}
			)

		link = frappe.utils.get_url(f"/student-applicant/{self.name}")
		frappe.sendmail(
			recipients=[recipient],
			subject=_("Offer of admission for {0}").format(self.title),
			message=_(
				"Dear {0},<br><br>We are pleased to offer {1} a place for {2}. "
				"Please accept or decline the offer here: <a href='{3}'>{3}</a>"
			).format(
				self.title,
				self.title,
				self.course or self.admission_register,
				link,
			)
			+ (
				"<br><br>"
				+ _("The offer is open until {0}.").format(frappe.format(self.offer_expiry_date, "Date"))
				if self.offer_expiry_date
				else ""
			),
			attachments=attachments,
			reference_doctype=self.doctype,
			reference_name=self.name,
		)

	def update_student(self):
		"""Update the existing Student record with the data in the application."""
		student = frappe.get_doc("Student", self.student)
		for field in STUDENT_FIELDS:
			if self.get(field):
				student.set(field, self.get(field))
		student.save(ignore_permissions=True)
		return student

	def create_student(self):
		student = get_mapped_doc(
			"Student Applicant",
			self.name,
			{
				"Student Applicant": {
					"doctype": "Student",
					"field_map": {
						"name": "student_applicant",
					},
				}
			},
			ignore_permissions=True,
		)
		student.save(ignore_permissions=True)
		return student

	# ------------------------------------------------------------ after approval

	def create_deposit_invoice_after_approval(self):
		"""Errors do not undo the approval: they are shown to staff, who can retry."""
		show_errors = is_admissions_staff()
		frappe.db.savepoint("deposit_invoice")
		try:
			self.make_deposit_invoice()
		except Exception as e:
			frappe.db.rollback(save_point="deposit_invoice")
			frappe.clear_last_message()
			frappe.log_error(title=_("Deposit invoice creation failed"), message=frappe.get_traceback())
			if show_errors:
				frappe.msgprint(
					_("The deposit invoice could not be created: {0}").format(cstr(e)),
					title=_("Deposit Invoice"),
					indicator="orange",
				)

	@frappe.whitelist(methods=["POST"])
	def create_deposit_invoice(self):
		"""Create the deposit invoice again if it failed when the application was approved."""
		self.check_admissions_staff()
		if self.application_status not in (STATUS_APPROVED, STATUS_ADMITTED) or not self.student:
			frappe.throw(_("Approve the application first."))
		self.make_deposit_invoice()

	def make_deposit_invoice(self):
		if self.deposit_invoice:
			return

		deposit_item, deposit_amount, campus = frappe.db.get_value(
			"Admission Register", self.admission_register, ["deposit_item", "deposit_amount", "campus"]
		)
		if not deposit_item or flt(deposit_amount) <= 0:
			return

		# also runs when an applicant accepts an offer on the website
		with as_administrator():
			invoice = make_student_invoice(self.student, deposit_item, deposit_amount, self.company, campus)
		self.db_set("deposit_invoice", invoice.name)

	def validate_deposit_paid(self):
		if not cint(self.get_template().deposit_before_enrolment):
			return

		deposit_amount = frappe.db.get_value("Admission Register", self.admission_register, "deposit_amount")
		if flt(deposit_amount) <= 0:
			return

		if not self.deposit_invoice:
			frappe.throw(_("The deposit invoice has not been created. Use Create Deposit Invoice first."))

		outstanding = frappe.db.get_value("Sales Invoice", self.deposit_invoice, "outstanding_amount")
		if flt(outstanding) > 0:
			frappe.throw(
				_("The deposit on {0} is not fully paid yet.").format(
					get_link_to_form("Sales Invoice", self.deposit_invoice)
				),
				title=_("Deposit Not Paid"),
			)

	# ------------------------------------------------------------ enrolment

	@frappe.whitelist(methods=["POST"])
	def enroll_in_course(self):
		"""Enroll the approved student in the selected course."""
		self.check_admissions_staff()
		if self.application_status != STATUS_APPROVED:
			frappe.throw(_("Only approved applications can be enrolled."))

		if not self.student:
			frappe.throw(_("No Student is linked to this application. Please approve it first."))

		if not self.student_batch:
			frappe.throw(_("Student Batch is required before the student can be enrolled."))

		self.validate_deposit_paid()

		try:
			enrollment_name = self.create_course_enrollment().name
		except Exception:
			frappe.db.rollback()
			frappe.log_error(frappe.get_traceback(), _("Student Applicant Enrollment Failed"))
			raise

		self.set_status(STATUS_ADMITTED)

		return enrollment_name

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

	def on_payment_authorized(self, *args, **kwargs):
		self.db_set("paid", 1)


# ---------------------------------------------------------------- helpers


def validate_transition(old_status, new_status):
	if new_status not in STATUS_TRANSITIONS.get(old_status, set()):
		frappe.throw(
			_("An application cannot move from {0} to {1}.").format(
				frappe.bold(_(old_status)), frappe.bold(_(new_status))
			),
			title=_("Not Allowed"),
		)


def validate_register_open(admission_register, register=None):
	register = register or frappe.db.get_value(
		"Admission Register", admission_register, ["status", "end_date"], as_dict=True
	)
	if register.status != STATUS_ADMISSION_OPEN:
		frappe.throw(_("Admission is not open for Admission Register {0}.").format(admission_register))

	if register.end_date and getdate(today()) > getdate(register.end_date):
		frappe.throw(
			_("The admission period for {0} ended on {1}.").format(
				admission_register, frappe.bold(register.end_date)
			)
		)


def validate_file_type(document_type, file_url):
	allowed = frappe.get_cached_value("Admission Document Type", document_type, "allowed_file_types")
	extensions = {ext.strip().lstrip(".").lower() for ext in cstr(allowed).split(",") if ext.strip()}
	if not extensions:
		return

	extension = cstr(file_url).split("?")[0].rsplit(".", 1)[-1].lower()
	if extension not in extensions:
		frappe.throw(
			_("{0} must be one of these file types: {1}").format(
				frappe.bold(document_type), ", ".join(sorted(extensions))
			)
		)


def field_changed(df, doc, before):
	if df.fieldtype in table_fields:
		return get_rows(doc, df.fieldname) != get_rows(before, df.fieldname)
	return comparable(df, doc.get(df.fieldname)) != comparable(df, before.get(df.fieldname))


def comparable(df, value):
	"""A value in a form that does not depend on how it was sent, such as 0 and 0.0."""
	if df.fieldtype in ("Int", "Check", "Float", "Currency", "Percent"):
		return flt(value)
	if df.fieldtype == "Date":
		return cstr(getdate(value)) if value else ""
	return cstr(value)


def get_rows(doc, fieldname):
	"""Child rows as comparable data, ignoring row metadata."""
	rows = []
	for row in doc.get(fieldname) or []:
		rows.append(
			{
				child_df.fieldname: comparable(child_df, row.get(child_df.fieldname))
				for child_df in row.meta.fields
				if child_df.fieldtype not in no_value_fields
			}
		)
	return rows


def get_age(date_of_birth, as_of):
	"""Age in whole years on a date."""
	date_of_birth, as_of = getdate(date_of_birth), getdate(as_of)
	before_birthday = (as_of.month, as_of.day) < (date_of_birth.month, date_of_birth.day)
	return as_of.year - date_of_birth.year - before_birthday


def evaluate_rule(actual, operator, target):
	"""Compare a value with a rule. Numbers compare as numbers, text without case."""
	if operator in ("in", "not in"):
		options = {normalize(value) for value in cstr(target).split(",") if cstr(value).strip()}
		found = normalize(actual) in options
		return found if operator == "in" else not found

	actual_number, target_number = to_number(actual), to_number(target)
	if actual_number is not None and target_number is not None:
		left, right = actual_number, target_number
	else:
		left, right = normalize(actual), normalize(target)

	if operator == "=":
		return left == right
	if operator == "!=":
		return left != right
	if operator == ">":
		return left > right
	if operator == ">=":
		return left >= right
	if operator == "<":
		return left < right
	if operator == "<=":
		return left <= right

	frappe.throw(_("Unknown operator {0}").format(operator))


def normalize(value):
	value = cstr(value).strip().lower()
	return {"1": "yes", "true": "yes", "0": "no", "false": "no"}.get(value, value)


def to_number(value):
	if isinstance(value, int | float):
		return float(value)
	try:
		return float(cstr(value).strip())
	except ValueError:
		return None


def worse_eligibility(current, new):
	return new if ELIGIBILITY_RANK[new] > ELIGIBILITY_RANK[current] else current


def add_applicant_role(user):
	"""Give a website user the role that lets them see their own applications."""
	if user in ("Guest", "Administrator"):
		return

	user_doc = frappe.get_doc("User", user)
	if APPLICANT_ROLE in {row.role for row in user_doc.roles}:
		return

	user_doc.append("roles", {"role": APPLICANT_ROLE})
	user_doc.save(ignore_permissions=True)


def expire_lapsed_offers():
	"""Daily job: decline offers that were not accepted by their expiry date."""
	names = frappe.get_all(
		"Student Applicant",
		filters={"application_status": STATUS_OFFERED, "offer_expiry_date": ("<", today())},
		pluck="name",
	)
	for name in names:
		try:
			applicant = frappe.get_doc("Student Applicant", name)
			applicant.set_status(
				STATUS_DECLINED,
				reason=_("The offer expired on {0}.").format(
					frappe.format(applicant.offer_expiry_date, "Date")
				),
			)
			if not frappe.flags.in_test:
				frappe.db.commit()  # nosemgrep: each expired offer is saved on its own
		except Exception:
			frappe.db.rollback()
			frappe.log_error(
				frappe.get_traceback(),
				_("Expiring the offer on Student Applicant {0} failed").format(name),
			)
