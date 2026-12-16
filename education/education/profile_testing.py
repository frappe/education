# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Test helpers for the Institution Profile, Institution Settings, Program, its levels, the
academic calendar, the core masters (Student, Campus, Building, Room) and grading scales."""

import copy

import frappe
from frappe.tests import IntegrationTestCase

from education.education.profile import clear_profile_cache, get_institution_type
from education.presets.grading_scales import GRADING_SCALE_PRESETS

COMPANY = "_Test Company"
OTHER_COMPANY = "_Test Company 1"
QUALIFICATION_LEVEL = "Profile Test Bachelor"

SITE_VALUES = {
	"institution_type": "University",
	"period_type": "Semester",
	"cohort_key": "Intake",
	"class_groups": "Optional",
	"guardian_mode": "Optional",
	"create_student_user": "Yes",
	"registration_mode": "Self-registration",
	"first_period_lapse_rule": "Allow late registration",
	"assessment_engine": "GPA",
	"billing_basis": "Per credit",
	"timetable_mode": "Section-based",
	"attendance_mode": "Per-session with exam threshold",
	"exam_min_attendance": 75,
	"exam_requires_fee_clearance": 1,
}

PROFILE_DOCTYPES = ("Institution Profile", "Institution Settings", "Program")


class ProfileTestCase(IntegrationTestCase):
	"""Starts each test from the SITE_VALUES profile and rolls back after it."""

	def setUp(self):
		super().setUp()
		ensure_company(OTHER_COMPANY, "_TC1")
		set_institution_profile()
		# made here, because the users that tests switch to may only read levels
		make_qualification_level()

	def tearDown(self):
		# tests switch users; the next test starts as Administrator
		frappe.set_user("Administrator")  # nosemgrep
		frappe.db.rollback()
		# rollback leaves cached documents behind
		for doctype in PROFILE_DOCTYPES:
			frappe.clear_document_cache(doctype)
		clear_profile_cache()
		super().tearDown()


def set_institution_profile(**values):
	doc = frappe.get_doc("Institution Profile")
	# keep a saved type, so tests run on sites where the type is already locked
	if saved_type := get_institution_type():
		values.setdefault("institution_type", saved_type)
	doc.update({**SITE_VALUES, **values})
	doc.save()
	return doc


def forget_institution_profile():
	"""Make the Institution Profile look never saved, until the test rolls back."""
	frappe.db.delete("Singles", {"doctype": "Institution Profile"})
	frappe.clear_document_cache("Institution Profile")
	clear_profile_cache()


def make_program(program_name="Test Program", company=COMPANY, **values):
	values.setdefault("qualification_level", QUALIFICATION_LEVEL)
	return frappe.get_doc(
		{"doctype": "Program", "program_name": program_name, "company": company, **values}
	).insert()


def make_academic_year(
	name="Calendar Test 2026/27", company=COMPANY, start_date="2026-09-01", end_date="2027-08-31"
):
	return frappe.get_doc(
		{
			"doctype": "Academic Year",
			"academic_year_name": name,
			"company": company,
			"start_date": start_date,
			"end_date": end_date,
		}
	).insert()


def make_academic_period(academic_year, name, start_date, end_date, period_type="Semester", sequence=1):
	return frappe.get_doc(
		{
			"doctype": "Academic Period",
			"academic_year": academic_year,
			"academic_period_name": name,
			"period_type": period_type,
			"sequence": sequence,
			"start_date": start_date,
			"end_date": end_date,
		}
	).insert()


def make_intake(academic_year, name="September 2026", start_date="2026-09-01", end_date="2026-09-30"):
	return frappe.get_doc(
		{
			"doctype": "Intake",
			"academic_year": academic_year,
			"intake_name": name,
			"start_date": start_date,
			"end_date": end_date,
		}
	).insert()


def make_qualification_level(name=QUALIFICATION_LEVEL, sequence=6):
	if frappe.db.exists("Qualification Level", name):
		return frappe.get_doc("Qualification Level", name)
	return frappe.get_doc(
		{"doctype": "Qualification Level", "qualification_level_name": name, "sequence": sequence}
	).insert()


def make_institution_settings(company=COMPANY, **values):
	return frappe.get_doc({"doctype": "Institution Settings", "company": company, **values}).insert()


def make_user(email, roles=(), company=None):
	"""A desk user with the given roles, limited to one Company when one is given."""
	user = frappe.get_doc(
		{"doctype": "User", "email": email, "first_name": "Profile Test", "send_welcome_email": 0}
	).insert()
	user.add_roles(*roles)
	if company:
		frappe.get_doc(
			{"doctype": "User Permission", "user": email, "allow": "Company", "for_value": company}
		).insert()
	return user


def ensure_company(company, abbr):
	if frappe.db.exists("Company", company):
		return
	template = frappe.get_doc("Company", COMPANY)
	frappe.get_doc(
		{
			"doctype": "Company",
			"company_name": company,
			"abbr": abbr,
			"default_currency": template.default_currency,
			"country": template.country,
			"chart_of_accounts": "Standard",
		}
	).insert()


def make_student(email=None, company=COMPANY, first_name="Test", last_name="Student", **values):
	return frappe.get_doc(
		{
			"doctype": "Student",
			"first_name": first_name,
			"last_name": last_name,
			"email_id": email,
			"company": company,
			**values,
		}
	).insert()


def make_campus(name="Main Campus", company=COMPANY, **values):
	return frappe.get_doc({"doctype": "Campus", "campus_name": name, "company": company, **values}).insert()


def make_building(campus, name="Science Block", **values):
	return frappe.get_doc({"doctype": "Building", "building_name": name, "campus": campus, **values}).insert()


def make_room(name="Lab 1", **values):
	return frappe.get_doc({"doctype": "Room", "room_name": name, **values}).insert()


def make_unit(code="CSC 201", company=COMPANY, **values):
	return frappe.get_doc(
		{"doctype": "Unit", "unit_name": "Data Structures", "unit_code": code, "company": company, **values}
	).insert()


def make_grading_scale(name="Test Scale", company=COMPANY, scale_type="Marks to grade points", **values):
	"""A scale with the example range and bands of its type, unless others are given."""
	example = copy.deepcopy(GRADING_SCALE_PRESETS[scale_type])
	return frappe.get_doc(
		{
			"doctype": "Grading Scale",
			"scale_name": name,
			"scale_type": scale_type,
			"company": company,
			**example,
			**values,
		}
	).insert()
