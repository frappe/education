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

    // the latest version of each scale; older versions apply up to their successor's date
    frm.set_query('grading_scale', () => ({
      filters: {
        company: frm.doc.company,
        scale_type: ['!=', 'Classification'],
        superseded_by: ['is', 'not set'],
        disabled: 0,
      },
    }))
  },
})
