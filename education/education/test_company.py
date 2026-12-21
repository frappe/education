# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe

from education.education.company import (
	CompanyLinkCheck,
	company_filters,
	get_branding,
	has_company_field,
	set_company,
)
from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	ProfileTestCase,
	make_academic_period,
	make_academic_year,
	make_building,
	make_campus,
	make_cohort,
	make_grading_scale,
	make_institution_settings,
	make_intake,
	make_program,
	make_program_curriculum,
	make_room,
	make_student,
	make_unit,
	make_user,
)

# Doctypes whose records belong to one Company. Add each new one here.
COMPANY_RECORDS = (
	"Program",
	"Academic Year",
	"Academic Period",
	"Intake",
	"Institution Settings",
	"Student",
	"Campus",
	"Building",
	"Unit",
	"Room",
	"Grading Scale",
	"Program Curriculum",
	"Cohort",
)
# Company records that take the Company of their parent record.
CHILD_RECORDS = ("Academic Period", "Intake", "Program Curriculum", "Cohort")
# A built doctype with an optional Company that links a Department, standing in for a shared master.
SHARED_MASTER = "Faculty"
SHARED_DEPARTMENT = "All Departments"


class TestCompany(ProfileTestCase):
	def test_company_records_are_set_up_alike(self):
		for doctype in COMPANY_RECORDS:
			df = frappe.get_meta(doctype).get_field("company")
			with self.subTest(doctype=doctype):
				self.assertEqual((df.fieldtype, df.options), ("Link", "Company"))
				self.assertTrue(df.reqd)
				self.assertTrue(df.set_only_once)
				self.assertFalse(df.ignore_user_permissions)
				if doctype in CHILD_RECORDS:
					self.assertTrue(df.read_only)
					self.assertTrue(df.fetch_from.endswith(".company"))

	# auto-fill

	def test_top_level_record_takes_the_user_default(self):
		make_user("company-default@example.com", ["Education Manager"])
		frappe.defaults.set_user_default("company", OTHER_COMPANY, "company-default@example.com")

		frappe.set_user("company-default@example.com")
		self.assertEqual(make_institution_settings(company=None).company, OTHER_COMPANY)
		self.assertEqual(make_academic_year(company=None).company, OTHER_COMPANY)

	def test_top_level_record_takes_the_only_permitted_company(self):
		make_user("company-only@example.com", ["Education Manager"], company=OTHER_COMPANY)

		frappe.set_user("company-only@example.com")
		self.assertEqual(make_institution_settings(company=None).company, OTHER_COMPANY)

	def test_child_record_takes_the_company_of_its_parent(self):
		year = make_academic_year()
		intake = frappe.get_doc(
			{
				"doctype": "Intake",
				"academic_year": year.name,
				"intake_name": "September 2026",
				"company": OTHER_COMPANY,
				"start_date": "2026-09-01",
				"end_date": "2026-09-30",
			}
		).insert()
		self.assertEqual(intake.company, COMPANY)

	def test_shared_master_without_company_links_stays_shared(self):
		doc = make_shared_master(main_department=SHARED_DEPARTMENT)
		set_company(doc)
		self.assertFalse(doc.company)
		CompanyLinkCheck(doc).run()

	def test_new_shared_master_takes_the_company_of_its_links(self):
		doc = make_shared_master(main_department=make_department(OTHER_COMPANY))
		set_company(doc)
		self.assertEqual(doc.company, OTHER_COMPANY)
		CompanyLinkCheck(doc).run()

	# consistency

	def test_shared_record_cannot_link_a_company_record(self):
		# a saved shared master narrowed to one Company would break the others that use it
		doc = make_shared_master(main_department=make_department(OTHER_COMPANY))
		self.assertRaisesRegex(frappe.ValidationError, "shared by all Companies", CompanyLinkCheck(doc).run)

	def test_record_cannot_link_another_company(self):
		doc = make_shared_master(company=COMPANY, main_department=make_department(OTHER_COMPANY))
		self.assertRaisesRegex(frappe.ValidationError, "not to Company", CompanyLinkCheck(doc).run)

	def test_email_sender_must_share_the_company(self):
		if not has_company_field("Email Account"):
			self.skipTest("Email Account has no Company on this site")
		other = make_email_account("company-other@example.com", OTHER_COMPANY)
		shared = make_email_account("company-shared@example.com")
		self.assertRaises(frappe.ValidationError, make_institution_settings, email_account=other)
		self.assertEqual(make_institution_settings(email_account=shared).email_account, shared)

	# company never changes

	def test_child_record_keeps_the_company_of_its_parent(self):
		year = make_academic_year()
		period = make_academic_period(year.name, "Semester 1", "2026-09-07", "2026-12-18")
		intake = make_intake(year.name)
		for doc in (period, intake):
			with self.subTest(doctype=doc.doctype):
				doc.company = OTHER_COMPANY
				doc.save()
				self.assertEqual(frappe.db.get_value(doc.doctype, doc.name, "company"), COMPANY)

	def test_institution_settings_keep_their_company(self):
		# named after the Company, so the name puts it back
		settings = make_institution_settings()
		settings.company = OTHER_COMPANY
		settings.save()
		self.assertEqual(frappe.db.get_value("Institution Settings", settings.name, "company"), COMPANY)

	# link filters

	def test_filters_offer_own_and_shared_records(self):
		own = make_department(COMPANY)
		other = make_department(OTHER_COMPANY)
		departments = frappe.get_all("Department", filters=company_filters(COMPANY), pluck="name")
		self.assertIn(own, departments)
		self.assertIn(SHARED_DEPARTMENT, departments)
		self.assertNotIn(other, departments)

	def test_filters_keep_other_filters(self):
		self.assertEqual(
			company_filters(COMPANY, {"is_group": 0}), {"is_group": 0, "company": ["in", [COMPANY, ""]]}
		)
		self.assertEqual(company_filters(None, {"is_group": 0}), {"is_group": 0})

	# permissions

	def test_staff_see_only_their_own_company(self):
		records = make_records_of_both_companies()
		make_user("company-staff@example.com", ["Academics User"], company=COMPANY)

		frappe.set_user("company-staff@example.com")
		for doctype, (own, other) in records.items():
			with self.subTest(doctype=doctype):
				visible = frappe.get_list(doctype, pluck="name", limit=0)
				self.assertIn(own, visible)
				self.assertNotIn(other, visible)

	def test_staff_cannot_create_records_of_another_company(self):
		make_user("company-creator@example.com", ["Academics User"], company=COMPANY)

		frappe.set_user("company-creator@example.com")
		self.assertEqual(make_program("Own Program").company, COMPANY)
		self.assertRaises(frappe.PermissionError, make_program, "Other Program", OTHER_COMPANY)

	def test_group_staff_see_every_company(self):
		records = make_records_of_both_companies()
		make_user("company-group@example.com", ["Academics User"])

		frappe.set_user("company-group@example.com")
		for doctype, names in records.items():
			with self.subTest(doctype=doctype):
				self.assertTrue(set(names) <= set(frappe.get_list(doctype, pluck="name", limit=0)))

	# branding

	def test_branding_comes_from_the_company_and_its_settings(self):
		letter_head = frappe.get_doc(
			{
				"doctype": "Letter Head",
				"letter_head_name": "Company Test Letter Head",
				"source": "HTML",
				"content": "<p>UON</p>",
			}
		).insert()
		frappe.db.set_value(
			"Company", COMPANY, {"company_logo": "/files/uon.png", "default_letter_head": letter_head.name}
		)
		self.addCleanup(frappe.clear_document_cache, "Company", COMPANY)
		email_account = make_email_account("company-sender@example.com", COMPANY)
		make_institution_settings(email_account=email_account)

		self.assertEqual(
			get_branding(COMPANY),
			{"logo": "/files/uon.png", "letter_head": letter_head.name, "email_account": email_account},
		)

	def test_branding_is_blank_without_settings(self):
		self.assertIsNone(get_branding(OTHER_COMPANY).email_account)


def make_shared_master(**values):
	"""An unsaved record with an optional Company."""
	return frappe.get_doc({"doctype": SHARED_MASTER, "first_name": "Company Test", **values})


def make_department(company):
	return (
		frappe.get_doc(
			{
				"doctype": "Department",
				"department_name": f"Company Test Physics {company}",
				"company": company,
			}
		)
		.insert()
		.name
	)


def make_email_account(email_id, company=None):
	"""An Email Account of the Company, or shared when no Company is given."""
	name = (
		frappe.get_doc(
			{
				"doctype": "Email Account",
				"email_id": email_id,
				"email_account_name": email_id,
				"company": company,
			}
		)
		.insert()
		.name
	)
	if not company:
		# a new Email Account takes the site's default Company
		frappe.db.set_value("Email Account", name, "company", None)
	return name


def make_records_of_both_companies():
	"""{doctype: (record of COMPANY, record of OTHER_COMPANY)}"""
	records = {}
	for company in (COMPANY, OTHER_COMPANY):
		year = make_academic_year(company=company).name
		campus = make_campus(company=company).name
		program = make_program(company=company).name
		intake = make_intake(year).name
		curriculum = make_program_curriculum(program).name
		for doctype, name in (
			("Program", program),
			("Academic Year", year),
			("Academic Period", make_academic_period(year, "Semester 1", "2026-09-07", "2026-12-18").name),
			("Intake", intake),
			("Student", make_student(f"company-{company}@example.com".replace(" ", "-"), company).name),
			("Campus", campus),
			("Building", make_building(campus).name),
			("Unit", make_unit(company=company).name),
			("Room", make_room(company=company).name),
			("Grading Scale", make_grading_scale(company=company).name),
			("Program Curriculum", curriculum),
			("Cohort", make_cohort(program, intake).name),
		):
			records.setdefault(doctype, []).append(name)
	return records
