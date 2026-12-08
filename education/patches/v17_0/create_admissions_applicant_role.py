from education.education.admissions_setup import setup_portal_roles


def execute():
	"""Student Applicant permissions name this role, so it must exist before the doctype syncs."""
	setup_portal_roles()
