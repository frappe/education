# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt


import frappe
from erpnext import get_default_company
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_months, getdate

BATCH = "_Test Leave Batch"
OTHER_BATCH = "_Test Leave Batch 2"
DUPLICATE = "Leave application .* already exists"


class TestStudentLeaveApplication(FrappeTestCase):
	def setUp(self):
		create_holiday_list()
		self.student = create_student("test.leave@example.com")
		create_batch(BATCH)
		enroll(self.student, BATCH)

	def tearDown(self):
		frappe.db.rollback()

	def test_attendance_record_creation(self):
		leave_application = create_leave_application()
		attendance_record = frappe.db.exists(
			"Student Attendance",
			{"leave_application": leave_application.name, "status": "Leave"},
		)
		self.assertTrue(attendance_record)

		# mark as present
		date = add_days(getdate(), -1)
		leave_application = create_leave_application(date, date, 1)
		attendance_record = frappe.db.exists(
			"Student Attendance",
			{"leave_application": leave_application.name, "status": "Present"},
		)
		self.assertTrue(attendance_record)

	def test_attendance_record_updated(self):
		attendance = create_student_attendance()
		create_leave_application()
		self.assertEqual(
			frappe.db.get_value("Student Attendance", attendance.name, "status"),
			"Leave",
		)

	def test_attendance_record_cancellation(self):
		leave_application = create_leave_application()
		leave_application.cancel()
		attendance_status = frappe.db.get_value(
			"Student Attendance",
			{"leave_application": leave_application.name},
			"docstatus",
		)
		self.assertEqual(attendance_status, 2)

	def test_leave_for_two_classes_on_the_same_day(self):
		classes = [create_subject_schedule(hour) for hour in (9, 10, 11)]
		attended = create_student_attendance(subject_schedule=classes[2])

		for subject_schedule in classes[:2]:
			create_leave_application(subject_schedule=subject_schedule)

		self.assertEqual(
			self.get_status_of_classes(), {classes[0]: "Leave", classes[1]: "Leave", classes[2]: "Present"}
		)
		self.assertIsNone(frappe.db.get_value("Student Attendance", attended.name, "leave_application"))

	def test_duplicate_leave(self):
		first, second = create_subject_schedule(9), create_subject_schedule(10)
		create_leave_application(subject_schedule=first)

		# same class again, and the whole batch on the day of that class
		self.assertRaisesRegex(
			frappe.ValidationError, DUPLICATE, create_leave_application, subject_schedule=first
		)
		self.assertRaisesRegex(frappe.ValidationError, DUPLICATE, create_leave_application)

		# a class on a day the whole batch is already on leave
		yesterday = add_days(getdate(), -1)
		create_leave_application(add_days(yesterday, -2), yesterday)
		self.assertRaisesRegex(
			frappe.ValidationError,
			DUPLICATE,
			create_leave_application,
			yesterday,
			yesterday,
			subject_schedule=create_subject_schedule(9, yesterday),
		)

		# leave periods that share only their first or last day
		self.assertRaisesRegex(
			frappe.ValidationError, DUPLICATE, create_leave_application, yesterday, getdate()
		)
		create_leave_application(subject_schedule=second)

	def test_leave_for_two_batches_on_the_same_day(self):
		create_batch(OTHER_BATCH)
		enroll(self.student, OTHER_BATCH)
		other_class = create_subject_schedule(9, student_batch=OTHER_BATCH)
		attendance = create_student_attendance(subject_schedule=other_class)

		create_leave_application()
		self.assertEqual(frappe.db.get_value("Student Attendance", attendance.name, "status"), "Present")

		create_leave_application(student_batch=OTHER_BATCH)
		self.assertEqual(frappe.db.get_value("Student Attendance", attendance.name, "status"), "Leave")

	def test_batch_leave_covers_marked_classes(self):
		classes = [create_subject_schedule(hour) for hour in (9, 10)]
		create_student_attendance(subject_schedule=classes[0])
		create_student_attendance(subject_schedule=classes[1], status="Absent")

		leave_application = create_leave_application()
		self.assertEqual(self.get_status_of_classes(), {classes[0]: "Leave", classes[1]: "Leave"})
		self.assertEqual(frappe.db.count("Student Attendance", {"student": self.student}), 2)

		leave_application.cancel()
		self.assertEqual(self.get_status_of_classes(), {classes[0]: "Present", classes[1]: "Absent"})

	def test_class_leave_longer_than_a_day(self):
		subject_schedule = create_subject_schedule(9)
		leave_application = create_leave_application(
			add_days(getdate(), -2), getdate(), subject_schedule=subject_schedule
		)
		self.assertEqual(
			frappe.get_all(
				"Student Attendance", {"leave_application": leave_application.name}, pluck="subject_schedule"
			),
			[subject_schedule],
		)

		# the class is today, so the whole batch can still get leave for the day before
		create_leave_application(add_days(getdate(), -1))

	def test_class_outside_leave_period(self):
		yesterday = add_days(getdate(), -1)
		self.assertRaisesRegex(
			frappe.ValidationError,
			"outside the leave period",
			create_leave_application,
			yesterday,
			yesterday,
			subject_schedule=create_subject_schedule(9),
		)

	def test_cancellation_restores_marked_attendance(self):
		classes = [create_subject_schedule(hour) for hour in (9, 10, 11)]
		marked = create_student_attendance(subject_schedule=classes[0])
		create_student_attendance(subject_schedule=classes[2])

		create_leave_application(subject_schedule=classes[0]).cancel()
		attendance = frappe.get_doc("Student Attendance", marked.name)
		self.assertEqual((attendance.status, attendance.docstatus), ("Present", 1))
		self.assertFalse(attendance.leave_application)
		self.assertFalse(attendance.status_before_leave)

		# attendance made by the leave is cancelled, other classes of the day are not touched
		create_leave_application(subject_schedule=classes[1]).cancel()
		self.assertEqual(self.get_status_of_classes(), {classes[0]: "Present", classes[2]: "Present"})

	def test_cancellation_keeps_status_changed_after_leave(self):
		subject_schedule = create_subject_schedule(9)
		leave_application = create_leave_application(subject_schedule=subject_schedule)
		attendance = frappe.get_doc("Student Attendance", {"leave_application": leave_application.name})
		attendance.status = "Present"
		attendance.save()

		leave_application.cancel()
		self.assertEqual(self.get_status_of_classes(), {subject_schedule: "Present"})

	def test_holiday(self):
		today = getdate()
		leave_application = create_leave_application(from_date=today, to_date=add_days(today, 1), submit=0)

		# holiday list validation
		company = get_default_company() or frappe.get_all("Company")[0].name
		frappe.db.set_value("Company", company, "default_holiday_list", "")
		self.assertRaises(frappe.ValidationError, leave_application.save)

		frappe.db.set_value("Company", company, "default_holiday_list", "Test Holiday List for Student")
		leave_application.save()

		leave_application.reload()
		self.assertEqual(leave_application.total_leave_days, 1)

		# check no attendance record created for a holiday
		leave_application.submit()
		self.assertIsNone(
			frappe.db.exists(
				"Student Attendance",
				{
					"leave_application": leave_application.name,
					"date": add_days(today, 1),
				},
			)
		)

	def get_status_of_classes(self):
		return dict(
			frappe.get_all(
				"Student Attendance",
				filters={"student": self.student, "docstatus": 1},
				fields=["subject_schedule", "status"],
				as_list=True,
			)
		)


def create_leave_application(
	from_date=None, to_date=None, mark_as_present=0, submit=1, subject_schedule=None, student_batch=BATCH
):
	leave_application = frappe.new_doc("Student Leave Application")
	leave_application.student = get_student()
	if subject_schedule:
		leave_application.attendance_based_on = "Subject Schedule"
		leave_application.subject_schedule = subject_schedule
	else:
		leave_application.attendance_based_on = "Student Batch"
		leave_application.student_batch = student_batch
	leave_application.from_date = from_date or getdate()
	leave_application.to_date = to_date or leave_application.from_date
	leave_application.mark_as_present = mark_as_present

	if submit:
		leave_application.insert()
		leave_application.submit()

	return leave_application


def create_student_attendance(subject_schedule=None, status="Present"):
	attendance = frappe.get_doc(
		{
			"doctype": "Student Attendance",
			"student": get_student(),
			"status": status,
			"date": getdate(),
			"subject_schedule": subject_schedule,
			"student_batch": None if subject_schedule else BATCH,
		}
	).insert()
	attendance.submit()
	return attendance


def get_student():
	return frappe.db.get_value("Student", {"email_address": "test.leave@example.com"})


def create_student(email):
	frappe.db.set_single_value("Education Settings", "user_creation_skip", 1)
	student = frappe.new_doc("Student")
	student.update({"first_name": "Test", "email_address": email})
	return student.insert(ignore_mandatory=True).name


def create_batch(name):
	batch = frappe.new_doc("Student Batch Name")
	batch.update(
		{
			"batch_name": name,
			"start_date": add_months(getdate(), -1),
			"end_date": add_months(getdate(), 1),
		}
	)
	batch.insert(ignore_mandatory=True)


def enroll(student, student_batch):
	# only the link between student and batch matters here, not admission and billing
	enrollment = frappe.new_doc("Course Enrollment")
	enrollment.update({"student": student, "student_batch": student_batch, "docstatus": 1})
	enrollment.db_insert()


def create_subject_schedule(hour, date=None, student_batch=BATCH):
	subject_schedule = frappe.new_doc("Subject Schedule")
	subject_schedule.update(
		{
			"student_batch": student_batch,
			"schedule_date": date or getdate(),
			"from_time": f"{hour:02}:00:00",
			"to_time": f"{hour:02}:50:00",
		}
	)
	return subject_schedule.insert(ignore_mandatory=True).name


def create_holiday_list():
	holiday_list = "Test Holiday List for Student"
	today = getdate()
	if not frappe.db.exists("Holiday List", holiday_list):
		frappe.get_doc(
			doctype="Holiday List",
			holiday_list_name=holiday_list,
			from_date=add_months(today, -6),
			to_date=add_months(today, 6),
			holidays=[dict(holiday_date=add_days(today, 1), description="Test")],
		).insert()

	company = get_default_company() or frappe.get_all("Company")[0].name
	frappe.db.set_value("Company", company, "default_holiday_list", holiday_list)
	return holiday_list
