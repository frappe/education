// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Admission Interview', {
  setup(frm) {
    frm.set_query('student_applicant', () => ({
      filters: {
        application_status: [
          'in',
          ['Applied', 'Under Review', 'Interview', 'Waitlisted'],
        ],
      },
    }))
    frm.set_query('room', () => ({
      filters: education.queries.company(frm.doc.company, { disabled: 0 }),
    }))
    education.queries.setup_company_queries(frm, ['faculty'], 'interviewers')
  },

  refresh(frm) {
    if (frm.doc.student_applicant) {
      frm.add_custom_button(__('Student Applicant'), () =>
        frappe.set_route('Form', 'Student Applicant', frm.doc.student_applicant)
      )
    }
  },
})
