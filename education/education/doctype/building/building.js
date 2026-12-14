// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Building', {
  setup(frm) {
    // a building is never moved to a campus of another Company
    frm.set_query('campus', () => {
      const filters = { disabled: 0 }
      if (frm.doc.company) {
        filters.company = frm.doc.company
      }
      return { filters }
    })
  },

  refresh(frm) {
    education.render_address_and_contact(frm)
  },

  company(frm) {
    if (!frm.doc.campus) {
      return
    }
    // picking a campus also sets the Company; clear only a campus of another Company
    const campus = frm.doc.campus
    frappe.db.get_value('Campus', campus, 'company').then((r) => {
      const campus_company = (r.message || {}).company
      if (frm.doc.campus === campus && campus_company !== frm.doc.company) {
        frm.set_value('campus', '')
      }
    })
  },
})
