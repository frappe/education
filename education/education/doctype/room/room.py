# Copyright (c) 2015, Frappe Technologies and contributors
# For license information, please see license.txt

from typing import Any

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.query_builder.functions import IfNull

from education.education.company import set_company
from education.education.doctype.building.building import get_building_location, validate_building_type
from education.education.doctype.facility.facility import validate_facilities
from education.education.doctype.floor.floor import validate_floor_in_building


class Room(Document):
	"""A room of one Company. It is never used by another Company.

	A room in a building takes the building's campus. A room without a campus is virtual or
	off-site and may be used by every campus of its Company."""

	def before_insert(self):
		self.set_company_from_location()
		set_company(self)

	def validate(self):
		self.set_campus_from_building()
		self.validate_campus()
		self.validate_room_number()
		validate_facilities(self, self.campus)
		validate_floor_in_building(self)

	def set_company_from_location(self):
		"""A room in a building or on a campus belongs to that Company."""
		if self.building:
			self.company = frappe.db.get_value("Building", self.building, "company")
		elif self.campus:
			self.company = frappe.db.get_value("Campus", self.campus, "company")

	def set_campus_from_building(self):
		if not self.building:
			return

		building = get_building_location(self.building)
		if building.disabled and self.has_value_changed("building"):
			frappe.throw(_("Building {0} is disabled.").format(frappe.bold(self.building)))
		validate_building_type(self.building, building, "Academic")
		# the building is the source of truth for where the room is
		self.campus = building.campus

	def validate_campus(self):
		if (
			self.campus
			and self.has_value_changed("campus")
			and frappe.db.get_value("Campus", self.campus, "disabled")
		):
			frappe.throw(_("Campus {0} is disabled.").format(frappe.bold(self.campus)))

	def validate_room_number(self):
		"""Two buildings may each have a room RM204, but one building only once."""
		if not self.room_number or not self.building:
			return
		other = frappe.db.get_value(
			"Room",
			{"building": self.building, "room_number": self.room_number, "name": ("!=", self.name or "")},
		)
		if other:
			frappe.throw(
				_("Room Number {0} is already used by Room {1} in this building.").format(
					frappe.bold(self.room_number), frappe.get_desk_link("Room", other)
				),
				title=_("Duplicate Room Number"),
			)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def room_query(
	doctype: str,
	txt: str,
	searchfield: str,
	start: int,
	page_len: int,
	filters: dict[str, Any],
):
	"""Enabled rooms of the Company on the selected campus, plus its rooms without a campus."""
	filters = filters or {}
	room = frappe.qb.DocType("Room")
	query = (
		frappe.qb.get_query("Room", fields=["name", "room_name"], ignore_permissions=False)
		.where(room.disabled == 0)
		.where(room.name.like(f"%{txt}%") | room.room_name.like(f"%{txt}%"))
		.orderby(room.room_name)
		.limit(page_len)
		.offset(start)
	)

	company = filters.get("company")
	if company:
		query = query.where(room.company == company)

	campus = filters.get("campus")
	if campus:
		query = query.where((IfNull(room.campus, "") == "") | (room.campus == campus))

	return query.run()
