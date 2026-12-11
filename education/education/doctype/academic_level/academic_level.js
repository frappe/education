// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Academic Level', {
  setup(frm) {
    // only higher levels can come next, as the controller checks on save
    frm.set_query('next_level', (doc) => ({
      filters: {
        sequence: ['>', doc.sequence || 0],
        name: ['!=', doc.name],
      },
    }))
  },
})
