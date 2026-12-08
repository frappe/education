// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Intake Year', {
  setup(frm) {
    education.queries.setup_company_queries(frm, ['academic_year'])
  },
})
