from education.education.admissions_setup import setup_portal_roles


def execute():
	"""The doctype sync may have created the applicant role with desk access, which made
	applicants System Users. Turn desk access off and change those users back."""
	setup_portal_roles()
