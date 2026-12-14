// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.provide('education')

// Show the Addresses and Contacts linked to a saved record, as ERPNext does on Customer.
education.render_address_and_contact = function (frm) {
  frappe.dynamic_link = {
    doc: frm.doc,
    fieldname: 'name',
    doctype: frm.doctype,
  }
  if (frm.is_new()) {
    frappe.contacts.clear_address_and_contact(frm)
  } else {
    frappe.contacts.render_address_and_contact(frm)
  }
}
