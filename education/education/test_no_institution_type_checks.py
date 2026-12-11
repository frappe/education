# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

"""Code never reads the institution type outside the profile, presets and labels."""

from pathlib import Path

from frappe.tests import UnitTestCase

APP_ROOT = Path(__file__).resolve().parents[2]
SEARCHED = ("education", "frontend/src")
EXTENSIONS = {".py", ".js", ".ts", ".vue", ".html", ".json"}
# education/public/frontend holds the built portal, searched as frontend/src instead
SKIPPED_DIRS = {"node_modules", "__pycache__", "dist", "frontend"}

# Paths, relative to the app root, that may read the institution type.
ALLOWED = (
	"education/education/profile.py",
	"education/education/profile_testing.py",
	"education/education/doctype/institution_profile/",
	"education/education/test_profile.py",
	"education/education/test_no_institution_type_checks.py",
	"education/presets/",  # presets per institution type
	"education/labels/",  # terminology labels
)


class TestNoInstitutionTypeChecks(UnitTestCase):
	def test_institution_type_is_read_only_by_the_profile_presets_and_labels(self):
		offenders = [path for path in get_source_files() if "institution_type" in read(path)]
		self.assertEqual(offenders, [], "Use get_profile(program) instead of the institution type.")


def get_source_files():
	for folder in SEARCHED:
		root = APP_ROOT / folder
		for path in root.rglob("*"):
			relative = path.relative_to(APP_ROOT).as_posix()
			parents = set(path.relative_to(root).parts[:-1])
			if (
				path.suffix in EXTENSIONS
				and path.is_file()
				and not parents & SKIPPED_DIRS
				and not relative.startswith(ALLOWED)
			):
				yield relative


def read(relative):
	return (APP_ROOT / relative).read_text(errors="ignore")
