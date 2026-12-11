import frappe
from frappe import _

from education.education.doctype.student_admission.student_admission import get_admission_list

no_cache = 1


def get_context(context):
	context.title = _("Student Admissions")
	context.admissions = get_admission_list("Student Admission", None, None, 0, 100)
