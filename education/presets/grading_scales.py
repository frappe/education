# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Example bands for each grading scale type.

They fill a new Grading Scale from its form, and the user edits them to match the
institution's own rules.
"""

import frappe
from frappe import _


def band(grade, from_score=None, to_score=None, grade_points=None, is_passing=1, description=None):
	return {
		"grade": grade,
		"from_score": from_score,
		"to_score": to_score,
		"grade_points": grade_points,
		"is_passing": is_passing,
		"description": description,
	}


GRADING_SCALE_PRESETS = {
	"Marks to grade": {
		"minimum_score": 0,
		"maximum_score": 100,
		"bands": [
			band("A", 70, 100, description="Excellent"),
			band("B", 60, 69.99, description="Good"),
			band("C", 50, 59.99, description="Satisfactory"),
			band("D", 40, 49.99, description="Pass"),
			band("E", 0, 39.99, is_passing=0, description="Fail"),
		],
	},
	"Marks to grade points": {
		"minimum_score": 0,
		"maximum_score": 100,
		"bands": [
			band("A", 70, 100, 4.0, description="Excellent"),
			band("B", 60, 69.99, 3.0, description="Good"),
			band("C", 50, 59.99, 2.0, description="Satisfactory"),
			band("D", 40, 49.99, 1.0, description="Pass"),
			band("E", 0, 39.99, 0.0, is_passing=0, description="Fail"),
		],
	},
	"Levels": {
		"bands": [
			band("EE", grade_points=4, description="Exceeding Expectations"),
			band("ME", grade_points=3, description="Meeting Expectations"),
			band("AE", grade_points=2, description="Approaching Expectations"),
			band("BE", grade_points=1, is_passing=0, description="Below Expectations"),
		],
	},
	"Competence": {
		"bands": [
			band("Competent"),
			band("Not Yet Competent", is_passing=0),
		],
	},
	"Pass/Fail": {
		"bands": [
			band("Pass"),
			band("Fail", is_passing=0),
		],
	},
	"Classification": {
		"minimum_score": 0,
		"maximum_score": 4,
		"bands": [
			band("First Class", 3.6, 4),
			band("Second Class Upper", 3, 3.59),
			band("Second Class Lower", 2.5, 2.99),
			band("Pass", 2, 2.49),
			band("Fail", 0, 1.99, is_passing=0),
		],
	},
}


@frappe.whitelist(methods=["GET"])
def get_example_bands(scale_type: str) -> dict:
	"""The example range and bands for a scale type."""
	if scale_type not in GRADING_SCALE_PRESETS:
		frappe.throw(_("There are no example bands for scale type {0}.").format(frappe.bold(scale_type)))
	return GRADING_SCALE_PRESETS[scale_type]
