# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe
from frappe.tests import IntegrationTestCase

from education.education.doctype.building.building import building_query
from education.education.doctype.floor.floor import create_default_floors
from education.education.doctype.hostel_allocation.test_hostel_allocation import (
	get_test_campus,
	get_test_company,
	make_campus,
	make_hostel,
	make_hostel_room,
	make_user,
)
from education.education.profile_testing import OTHER_COMPANY, ProfileTestCase
from education.education.profile_testing import make_building as make_company_building
from education.education.profile_testing import make_campus as make_company_campus
from education.education.profile_testing import make_room as make_company_room

# The tests make their own records; these test records pull in broken legacy records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Company", "Cost Center", "Campus", "Building", "Facility"]


def make_building(name="_Test Science Block", **kwargs):
	company = get_test_company()
	campus = get_test_campus(company) or make_campus("_Test Main Campus", company).name
	return frappe.get_doc({"doctype": "Building", "building_name": name, "campus": campus, **kwargs}).insert()


class TestBuilding(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.db.rollback)
		# a building needs a campus, and hostels made before it must share that campus
		company = get_test_company()
		if not get_test_campus(company):
			make_campus("_Test Main Campus", company)

	def test_room_takes_campus_from_building(self):
		building = make_building()
		room = frappe.get_doc(
			{"doctype": "Room", "room_name": "_Test Lab 1", "building": building.name}
		).insert()
		self.assertEqual((room.company, room.campus), (building.company, building.campus))

	def test_building_name_is_unique_per_campus(self):
		make_building()
		self.assertRaises(frappe.ValidationError, make_building)

	def test_disabled_building_takes_no_new_rooms(self):
		building = make_building(disabled=1)
		room = frappe.get_doc({"doctype": "Room", "room_name": "_Test Lab 2", "building": building.name})
		self.assertRaises(frappe.ValidationError, room.insert)

	def test_hostel_room_building_must_share_the_hostel_campus(self):
		hostel = make_hostel()
		room = make_hostel_room(hostel.name)
		room.building = make_building(building_type="Hostel").name
		room.save()

		other_campus = frappe.get_doc(
			{
				"doctype": "Campus",
				"campus_name": "_Test Other Campus",
				"company": hostel.company,
			}
		).insert()
		room.building = make_building(
			"_Test Far Block", campus=other_campus.name, building_type="Hostel"
		).name
		self.assertRaises(frappe.ValidationError, room.save)

	def test_hostel_room_building_search_follows_the_hostel(self):
		hostel = make_hostel()
		near = make_building(building_type="Hostel")
		academic = make_building("_Test Lecture Block")
		other_campus = frappe.get_doc(
			{
				"doctype": "Campus",
				"campus_name": "_Test Other Campus",
				"company": hostel.company,
			}
		).insert()
		far = make_building("_Test Far Block", campus=other_campus.name, building_type="Hostel")

		def search(txt):
			return [row[0] for row in building_query("Building", txt, "name", 0, 20, {"hostel": hostel.name})]

		self.assertIn(near.name, search(""))
		self.assertIn(near.name, search(near.name))
		self.assertIn(near.name, search("Science"))
		self.assertNotIn(far.name, search(""))
		self.assertNotIn(academic.name, search(""))

	def test_building_holds_rooms_or_hostel_rooms_not_both(self):
		academic = make_building()
		residence = make_building("_Test Residence", building_type="Hostel")

		room = frappe.get_doc({"doctype": "Room", "room_name": "_Test Lab 3", "building": residence.name})
		self.assertRaises(frappe.ValidationError, room.insert)
		room.building = academic.name
		room.insert()

		hostel_room = make_hostel_room(make_hostel().name)
		hostel_room.building = academic.name
		self.assertRaises(frappe.ValidationError, hostel_room.save)

		# A building's type cannot change while it holds rooms of the current type.
		academic.building_type = "Hostel"
		self.assertRaises(frappe.ValidationError, academic.save)

	def test_hostel_default_building(self):
		residence = make_building("_Test Residence", building_type="Hostel")
		annex = make_building("_Test Annex", building_type="Hostel")
		hostel = make_hostel()
		hostel.default_building = residence.name
		hostel.save()

		# New rooms start in the default building and can be moved to another hostel building.
		first = make_hostel_room(hostel.name, room_number="201")
		self.assertEqual(first.building, residence.name)
		second = frappe.get_doc(
			{"doctype": "Hostel Room", "hostel": hostel.name, "room_number": "202", "building": annex.name}
		).insert()
		self.assertEqual(second.building, annex.name)

		hostel.reload()
		self.assertEqual(
			[(b.building_name, b.rooms) for b in hostel.get_buildings_in_use()],
			[("_Test Annex", 1), ("_Test Residence", 1)],
		)

		hostel.default_building = make_building("_Test Lecture Hall").name
		self.assertRaises(frappe.ValidationError, hostel.save)

	def test_building_search_for_an_unsaved_hostel(self):
		residence = make_building("_Test Residence", building_type="Hostel")
		results = building_query(
			"Building", "", "name", 0, 20, {"company": residence.company, "campus": residence.campus or ""}
		)
		self.assertIn(residence.name, [row[0] for row in results])

	def test_fewer_floors_must_hold_existing_rooms(self):
		create_default_floors()
		building = make_building(floors=3)
		frappe.get_doc(
			{
				"doctype": "Room",
				"room_name": "_Test Top Room",
				"building": building.name,
				"floor": "Second Floor",
			}
		).insert()

		building.floors = 2
		self.assertRaises(frappe.ValidationError, building.save)
		building.reload()
		building.floors = 4
		building.save()

	def test_default_building_keeps_its_hostel_type(self):
		residence = make_building("_Test Residence", building_type="Hostel")
		hostel = make_hostel()
		hostel.default_building = residence.name
		hostel.save()

		residence.building_type = "Academic"
		self.assertRaises(frappe.ValidationError, residence.save)

	def test_building_search_respects_campus_restrictions(self):
		near = make_building(building_type="Hostel")
		far_campus = make_campus("_Test Building North", near.company)
		far = make_building("_Test North Residence", campus=far_campus.name, building_type="Hostel")
		make_user("building.north@example.com", ["Academics User"], campus=far_campus.name)

		frappe.set_user("building.north@example.com")
		self.addCleanup(frappe.set_user, "Administrator")
		names = [row[0] for row in building_query("Building", "", "name", 0, 20, {})]
		self.assertIn(far.name, names)
		self.assertNotIn(near.name, names)


class TestBuildingCompany(ProfileTestCase):
	def test_company_comes_from_the_campus(self):
		building = make_company_building(make_company_campus(company=OTHER_COMPANY).name)
		self.assertEqual(building.company, OTHER_COMPANY)

	def test_building_moves_only_within_its_company(self):
		building = make_company_building(make_company_campus().name)
		building.campus = make_company_campus("Far Campus", OTHER_COMPANY).name
		self.assertRaises(frappe.ValidationError, building.save)

	def test_rooms_follow_the_building_to_another_campus(self):
		building = make_company_building(make_company_campus().name)
		room = make_company_room(building=building.name)
		building.campus = make_company_campus("Annex Campus").name
		building.save()
		self.assertEqual(frappe.db.get_value("Room", room.name, "campus"), building.campus)

	def test_address_and_contacts_show_on_the_form(self):
		building = make_company_building(make_company_campus().name)
		frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": "Block Caretaker",
				"links": [{"link_doctype": "Building", "link_name": building.name}],
			}
		).insert()
		building.run_method("onload")
		self.assertEqual([c.first_name for c in building.get_onload().contact_list], ["Block Caretaker"])
