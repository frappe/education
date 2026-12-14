from frappe import _

from . import __version__ as app_version

app_name = "education"
app_title = "Education"
app_publisher = "Frappe Technologies Pvt. Ltd."
app_description = "Education"
app_icon = "octicon octicon-file-directory"
app_color = "grey"
app_email = "hello@frappe.io"
app_license = "GNU GPL V3"

required_apps = ["erpnext"]

add_to_apps_screen = [
	{
		"name": "education",
		"logo": "/assets/education/edu-logo.svg",
		"title": "Education",
		"route": "/app/education",
		"has_permission": "education.api.permissions.has_app_permission",
	}
]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/education/css/education.css"
# app_include_js = "/assets/education/js/education.js"
app_include_js = ["education.bundle.js", "/assets/education/js/campus.js"]

# include js, css files in header of web template
# web_include_css = "/assets/education/css/education.css"
# web_include_js = "/assets/education/js/education.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "education/public/scss/website"

# website
update_website_context = []

website_generators = ["Student Admission", "Admission Register"]

website_route_rules = [
	{"from_route": "/admissions", "to_route": "Student Admission"},
	{"from_route": "/admission-registers", "to_route": "Admission Register"},
	{"from_route": "/student-portal/<path:app_path>", "to_route": "student-portal"},
]

treeviews = ["Assessment Group"]

calendars = [
	"Subject Schedule",
	"Admission Interview",
]

# the old applicant web form was replaced by the portal application flow
website_redirects = [
	{"source": r"/student-applicant(/.*)?", "target": "/student-portal/apply"},
]

standard_portal_menu_items = [
	{
		"title": "Admission",
		"route": "/admissions",
		"reference_doctype": "Student Admission",
		"role": "Student",
	},
	{
		"title": "Open Admissions",
		"route": "/admission-registers",
		"reference_doctype": "Admission Register",
		"role": "Student",
	},
]

default_roles = [
	{"role": "Student", "doctype": "Student", "email_field": "email_id"},
]

accounting_dimension_doctypes = ["Fees", "Fee Schedule", "Fee Structure", "Fee Term"]

# Institution rules
# ------------------

# Engine names by setting fieldname. Other apps add engines under the same keys.
education_engines = {
	"assessment_engine": ["Marks", "GPA", "CWA", "Competency-Rubric", "Competent-NYC"],
	"billing_basis": [
		"Flat per period",
		"Per credit",
		"Per unit / module",
		"Recurring",
		"Per attendance day",
		"Per session attended",
		"Per faculty session",
		"One-off",
	],
}

# The institution type is locked once any of these doctypes has a record.
# Later items add their academic records, such as Program Enrollment.
education_academic_record_doctypes = ["Program"]

global_search_doctypes = {
	"Education": [
		{"doctype": "Article", "index": 1},
		{"doctype": "Video", "index": 2},
		{"doctype": "Topic", "index": 3},
		{"doctype": "Course", "index": 4},
		{"doctype": "Program", "index": 5},
		{"doctype": "Quiz", "index": 6},
		{"doctype": "Question", "index": 7},
		{"doctype": "Fee Schedule", "index": 8},
		{"doctype": "Fee Structure", "index": 9},
		{"doctype": "Student Batch Name", "index": 10},
		{"doctype": "Student", "index": 11},
		{"doctype": "Faculty", "index": 12},
		{"doctype": "Course Activity", "index": 13},
		{"doctype": "Quiz Activity", "index": 14},
		{"doctype": "Course Enrollment", "index": 15},
		{"doctype": "Subject Registration", "index": 16},
		{"doctype": "Student Language", "index": 17},
		{"doctype": "Student Applicant", "index": 17},
		{"doctype": "Assessment Result", "index": 18},
		{"doctype": "Assessment Plan", "index": 19},
		{"doctype": "Grading Scale", "index": 21},
		{"doctype": "Guardian", "index": 20},
		{"doctype": "Student Leave Application", "index": 21},
		{"doctype": "Student Log", "index": 22},
		{"doctype": "Room", "index": 23},
		{"doctype": "Unit", "index": 24},
		{"doctype": "Subject Schedule", "index": 24},
		{"doctype": "Student Attendance", "index": 25},
		{"doctype": "Announcement", "index": 26},
		{"doctype": "Student Category", "index": 27},
		{"doctype": "Assessment Group", "index": 28},
		{"doctype": "Campus", "index": 29},
		{"doctype": "Academic Year", "index": 30},
		{"doctype": "Academic Term", "index": 31},
		{"doctype": "School House", "index": 31},
		{"doctype": "Student Admission", "index": 32},
		{"doctype": "Fee Category", "index": 33},
		{"doctype": "Assessment Code", "index": 34},
		{"doctype": "Discussion", "index": 35},
		{"doctype": "Grade Template", "index": 36},
		{"doctype": "Grade Book", "index": 37},
		{"doctype": "Admission Register", "index": 38},
		{"doctype": "Admission Interview", "index": 39},
		{"doctype": "Student Promotion", "index": 40},
	]
}

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "education.utils.jinja_methods",
# 	"filters": "education.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "education.install.before_install"
after_install = "education.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "education.uninstall.before_uninstall"
# after_uninstall = "education.uninstall.after_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "education.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
	"Guardian": "education.education.doctype.guardian.guardian.get_permission_query_conditions",
	"Student Applicant": "education.education.doctype.student_applicant.student_applicant.get_permission_query_conditions",
	"Admission Interview": "education.education.doctype.admission_interview.admission_interview.get_permission_query_conditions",
}

has_permission = {
	"Guardian": "education.education.doctype.guardian.guardian.has_permission",
	"Student Applicant": "education.education.doctype.student_applicant.student_applicant.has_permission",
	"Admission Interview": "education.education.doctype.admission_interview.admission_interview.has_permission",
}

# DocType Class
# ---------------
# Override standard doctype classes


# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }


# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	"*": {
		# returns at once for doctypes outside the Education module
		"validate": "education.education.company.validate_company_links",
	},
	"Payment Entry": {
		"on_submit": "education.overrides.payment_entry.on_payment_entry_submit",
		"on_cancel": "education.overrides.payment_entry.on_payment_entry_cancel",
		"on_update_after_submit": "education.overrides.payment_entry.on_payment_entry_update_after_submit",
	},
	"Unreconcile Payment": {
		"on_submit": "education.overrides.payment_entry.on_unreconcile_payment",
	},
}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"daily": [
		"education.education.doctype.admission_register.admission_register.process_admission_register_schedules",
		"education.education.doctype.hostel_allocation.hostel_allocation.process_hostel_allocations",
		"education.education.doctype.student_applicant.pipeline.expire_lapsed_offers",
	],
}

# Testing
# -------

before_tests = "education.education.test_utils.before_tests"

after_migrate = ["education.education.doctype.campus.campus.ensure_campus_accounting_dimension"]

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "education.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "education.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]


# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"education.auth.validate"
# ]

# Translation
# --------------------------------

# Make link fields search translated document names for these DocTypes
# Recommended only for DocTypes which have limited documents with untranslated names
# For example: Role, Gender, etc.
# translated_search_doctypes = []
