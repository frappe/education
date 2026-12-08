// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Student Promotion', {
  setup(frm) {
    frm.set_query('to_admission_register', () => ({
      filters: {
        docstatus: 1,
        register_type: 'Continuing',
        company: frm.doc.company,
        status: ['in', ['Admission Open', 'Closed']],
      },
    }))
    education.queries.setup_company_queries(frm, [
      'from_course',
      'to_course',
      'from_academic_term',
    ])
    frm.set_query('from_student_batch', () => ({
      filters: { course: frm.doc.from_course, disabled: 0 },
    }))
    frm.set_query('to_student_batch', () => ({
      filters: { course: frm.doc.to_course, disabled: 0 },
    }))
    frm.set_query('repeat_student_batch', () => ({
      filters: { course: frm.doc.from_course, disabled: 0 },
    }))
    frm.set_query('to_fee_term', () => ({
      filters: { docstatus: 1, company: frm.doc.company },
    }))
  },

  refresh(frm) {
    frm.set_indicator_formatter(
      'student',
      (row) => ({ Done: 'green', Failed: 'red' }[row.row_status] || 'gray')
    )

    if (frm.doc.docstatus === 1 && frm.doc.status === 'Partly Failed') {
      frm
        .add_custom_button(__('Retry Failed Rows'), () =>
          frm.call('retry_failed').then(() => frm.reload_doc())
        )
        .addClass('btn-primary')
    }

    if (['Queued', 'In Progress'].includes(frm.doc.status)) {
      frm.dashboard.set_headline(
        __(
          'The promotion is running in the background. This page updates when it finishes.'
        )
      )
    }
  },

  get_students(frm) {
    if (!frm.doc.from_course) {
      frappe.msgprint(__('Select the Course first.'))
      return
    }
    frm.call('get_students').then((r) => {
      const rows = r.message || []
      frm.clear_table('students')
      rows.forEach((row) => frm.add_child('students', row))
      frm.refresh_field('students')
      frm.dirty()
      if (!rows.length) {
        frappe.msgprint(__('No running enrollments found for these filters.'))
      }
    })
  },

  from_course(frm) {
    if (!frm.doc.from_course) return
    frappe.db
      .get_value('Course', frm.doc.from_course, 'next_course')
      .then((r) => {
        frm.set_value('to_course', (r.message && r.message.next_course) || null)
      })
  },

  to_course(frm) {
    frm.set_value('to_student_batch', null)
    if (!frm.doc.to_course) return
    frappe.db.get_value('Course', frm.doc.to_course, 'fee_term').then((r) => {
      frm.set_value('to_fee_term', (r.message && r.message.fee_term) || null)
    })
  },
})
