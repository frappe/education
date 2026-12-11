// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Program', {
  setup(frm) {
    education.queries.setup_company_queries(frm, [
      'department',
      'area_of_study',
    ])
  },
  refresh(frm) {
    education.profile.set_engine_options(frm)
  },
})
