// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Institution Settings', {
  setup(frm) {
    // ERPNext adds a Company to Email Account at install, so older sites may lack it
    frappe.model.with_doctype('Email Account', () => {
      if (frappe.meta.has_field('Email Account', 'company')) {
        education.queries.setup_company_queries(frm, ['email_account'])
      }
    })
  },
})
