// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Student Promotion', {
  setup(frm) {
    frm.set_query('from_academic_term', () => ({
      filters: { company: frm.doc.company },
    }))
    frm.set_query('from_student_batch', () => ({
      filters: { course: frm.doc.from_course },
    }))
    frm.set_query('to_admission_register', () => ({
      filters: {
        docstatus: 1,
        register_type: 'Continuing',
        company: frm.doc.company,
        status: ['in', ['Admission Open', 'Closed']],
      },
    }))
    frm.set_query('to_student_batch', () => ({
      filters: { course: frm.doc.to_course, disabled: 0 },
    }))
    frm.set_query('repeat_student_batch', () => ({
      filters: { course: frm.doc.from_course, disabled: 0 },
    }))
  },

  refresh(frm) {
    frm.trigger('listen_for_progress')

    if (frm.doc.docstatus === 1 && frm.doc.status === 'Partly Failed') {
      frm
        .add_custom_button(__('Retry Failed Rows'), () =>
          frm.call('retry_failed').then(() => frm.reload_doc())
        )
        .addClass('btn-primary')
    }

    if (
      frm.doc.docstatus === 1 &&
      ['Queued', 'In Progress'].includes(frm.doc.status)
    ) {
      frm.dashboard.set_headline(
        __('Students are being promoted in the background.')
      )
    }
  },

  from_course(frm) {
    if (!frm.doc.from_course) return
    frappe.db
      .get_value('Course', frm.doc.from_course, 'next_course')
      .then((r) => {
        frm.set_value('to_course', (r.message && r.message.next_course) || null)
      })
  },

  get_students(frm) {
    if (!frm.doc.from_student_batch || !frm.doc.from_academic_term) {
      frappe.msgprint(
        __('Select the From Academic Term and From Student Batch first.')
      )
      return
    }
    frm
      .call({ method: 'get_students', doc: frm.doc, freeze: true })
      .then((r) => {
        frm.refresh_field('students')
        frm.dirty()
        frappe.show_alert({
          message: __('{0} students added.', [r.message || 0]),
          indicator: 'green',
        })
      })
  },

  listen_for_progress(frm) {
    if (frm._progress_listener) return
    frm._progress_listener = true

    frappe.realtime.on('student_promotion_progress', (data) => {
      if (data.name !== frm.doc.name) return
      frm.dashboard.show_progress(
        __('Promoting Students'),
        (data.progress / data.total) * 100,
        __('{0} of {1}', [data.progress, data.total])
      )
      if (data.progress === data.total) {
        frm.dashboard.hide_progress()
        frm.reload_doc()
      }
    })
  },
})
