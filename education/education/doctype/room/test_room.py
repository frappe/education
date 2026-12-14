# Copyright (c) 2015, Frappe Technologies and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase

from education.education.doctype.room.room import room_query
from education.education.doctype.room_booking.test_room_booking import make_room
from education.education.profile_testing import (
	COMPANY,
	OTHER_COMPANY,
	ProfileTestCase,
	make_building,
	make_campus,
)
from education.education.profile_testing import make_room as make_company_room

# The tests make their own records; these test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company", "Cost Center", "Campus", "Building", "Facility"]


class TestRoom(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.db.rollback)

	def test_facility_can_only_be_added_once(self):
		room = make_room("_Test Facility Room")
		facility = frappe.get_doc(
			{
				"doctype": "Facility",
				"facility_name": "_Test Projector",
				"company": room.company,
				"campus": room.campus,
			}
		).insert()
		room.append("facilities", {"facility": facility.name, "quantity": 1})
		room.append("facilities", {"facility": facility.name, "quantity": 2})
		self.assertRaises(frappe.ValidationError, room.save)

	def test_disabled_rooms_are_not_offered(self):
		room = make_room("_Test Disabled Room", disabled=1)
		names = [row[0] for row in room_query("Room", "_Test Disabled", "name", 0, 20, {})]
		self.assertNotIn(room.name, names)


class TestRoomLocation(ProfileTestCase):
	def test_room_in_a_building_takes_its_campus_and_company(self):
		building = make_building(make_campus(company=OTHER_COMPANY).name)
		room = make_company_room(building=building.name)
		self.assertEqual((room.campus, room.company), (building.campus, OTHER_COMPANY))

	def test_room_on_a_campus_takes_its_company(self):
		campus = make_campus(company=OTHER_COMPANY)
		self.assertEqual(make_company_room(campus=campus.name).company, OTHER_COMPANY)

	def test_virtual_room_belongs_to_its_company(self):
		# no campus: every campus of the Company may use it, but no other Company
		room = make_company_room("Zoom Room", company=OTHER_COMPANY)
		self.assertEqual((room.company, room.campus), (OTHER_COMPANY, None))
		# a room never stays without a Company: it takes the user's, like other Company records
		self.assertEqual(
			make_company_room("Online", company="").company, frappe.defaults.get_user_default("Company")
		)

	def test_campus_decides_the_company(self):
		campus = make_campus(company=OTHER_COMPANY)
		self.assertEqual(make_company_room(campus=campus.name, company=COMPANY).company, OTHER_COMPANY)

	def test_campus_of_another_company_is_rejected_later(self):
		room = make_company_room(company=COMPANY)
		room.campus = make_campus(company=OTHER_COMPANY).name
		self.assertRaisesRegex(frappe.ValidationError, "not to Company", room.save)

	def test_room_search_offers_only_the_company_rooms(self):
		own_campus = make_campus().name
		other_campus = make_campus("Annex").name
		on_campus = make_company_room("Campus Lab", campus=own_campus).name
		virtual = make_company_room("Zoom Lab", company=COMPANY).name
		elsewhere = make_company_room("Annex Lab", campus=other_campus).name
		other_company = make_company_room("Other Lab", company=OTHER_COMPANY).name

		names = [
			row[0]
			for row in room_query("Room", "Lab", "name", 0, 20, {"company": COMPANY, "campus": own_campus})
		]
		self.assertIn(on_campus, names)
		self.assertIn(virtual, names)
		self.assertNotIn(elsewhere, names)
		self.assertNotIn(other_company, names)

	def test_workshop_rooms(self):
		self.assertEqual(make_company_room("Welding Bay", room_type="Workshop").room_type, "Workshop")

	def test_room_number_is_unique_within_a_building(self):
		campus = make_campus().name
		first = make_building(campus, "Block A").name
		second = make_building(campus, "Block B").name
		make_company_room("Lab", building=first, room_number="RM204")
		make_company_room("Lab", building=second, room_number="RM204")
		self.assertRaisesRegex(
			frappe.ValidationError,
			"already used",
			make_company_room,
			"Store",
			building=first,
			room_number="RM204",
		)

	def test_capacity_cannot_be_negative(self):
		self.assertRaises(frappe.ValidationError, make_company_room, capacity=-1)
