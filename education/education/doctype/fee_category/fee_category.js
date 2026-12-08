// Copyright (c) 2016, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Fee Category', {
  setup: function (frm) {
    // each row has its own company
    frm.set_query('income_account', 'item_defaults', (doc, cdt, cdn) => ({
      filters: education.queries.company(locals[cdt][cdn].company, {
        is_group: 0,
        root_type: 'Income',
      }),
    }))
    frm.set_query('selling_cost_center', 'item_defaults', (doc, cdt, cdn) => ({
      filters: education.queries.company(locals[cdt][cdn].company, {
        is_group: 0,
      }),
    }))
  },
})
