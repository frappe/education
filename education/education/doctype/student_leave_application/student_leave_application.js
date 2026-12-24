// Copyright (c) 2016, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Student Leave Application', {
  onload: function (frm) {
    // the leave application restores or cancels its attendance records itself
    frm.ignore_doctypes_on_cancel_all = ['Student Attendance']
  },

  student: function (frm) {
    frappe.call({
      method:
        'education.education.doctype.student_leave_application.student_leave_application.get_student_batches',
      args: {
        student: frm.doc.student,
      },
      callback: function (r) {
        if (r.message) {
          frm.set_query('student_batch', () => {
            return {
              filters: {
                name: ['in', r.message],
              },
            }
          })
          frm.set_query('subject_schedule', () => {
            return {
              filters: {
                student_batch: ['in', r.message],
              },
            }
          })
        }
      },
    })
  },
})
