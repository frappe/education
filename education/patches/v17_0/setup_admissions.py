from education.education.admissions_setup import setup_admissions


def execute():
	"""Give existing sites the admissions Kanban board and email templates that new installs get."""
	setup_admissions()
