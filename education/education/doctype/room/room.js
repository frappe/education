// Copyright (c) 2015, Frappe Technologies and contributors
// For license information, please see license.txt

frappe.ui.form.on('Room', {
  setup(frm) {
    education.setup_facility_query(frm)
    frm.set_query('building', () => {
      const filters = { disabled: 0, building_type: 'Academic' }
      if (frm.doc.company) {
        filters.company = frm.doc.company
      }
      return { filters }
    })
    frm.set_query('campus', () => {
      const filters = { disabled: 0 }
      if (frm.doc.company) {
        filters.company = frm.doc.company
      }
      return { filters }
    })
  },

  refresh(frm) {
    toggle_location(frm)
  },

  building(frm) {
    toggle_location(frm)
    if (!frm.doc.building) {
      return
    }
    // the room takes its campus and Company from the building, unless another one was picked since
    const picked = frm.doc.building
    frappe.db.get_value('Building', picked, ['company', 'campus']).then((r) => {
      if (frm.doc.building !== picked) {
        return
      }
      const building = r.message || {}
      return frm
        .set_value('company', building.company)
        .then(() => frm.set_value('campus', building.campus))
    })
  },

  campus(frm) {
    if (!frm.doc.campus || frm.doc.company) {
      return
    }
    frappe.db.get_value('Campus', frm.doc.campus, 'company').then((r) => {
      frm.set_value('company', (r.message || {}).company)
    })
  },
})

function toggle_location(frm) {
  frm.set_df_property('campus', 'read_only', Boolean(frm.doc.building))
}
