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
    frm.set_query('faculty', 'interviewers', () => ({
      filters: { status: 'Active' },
    }))
  },

  refresh(frm) {
    if (frm.doc.student_applicant && !frm.is_new()) {
      frm.add_custom_button(__('Student Applicant'), () =>
        frappe.set_route('Form', 'Student Applicant', frm.doc.student_applicant)
      )
    }
  },
})
