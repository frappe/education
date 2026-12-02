// Copyright (c) 2016, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Student Applicant', {
  refresh: function (frm) {
    frm.set_query('admission_register', function () {
      return {
        filters: {
          docstatus: 1,
          company: frm.doc.company,
          status: 'Admission Open',
        },
      }
    })

    frm.set_query('fee_term', function () {
      return {
        filters: {
          docstatus: 1,
          company: frm.doc.company,
        },
      }
    })

    frm.set_query('course', function () {
      if (frm.doc.admission_based_on === 'Program') {
        return {
          filters: {
            name: ['in', frm._register_courses || []],
          },
        }
      }
      return {}
    })

    frm.set_query('student_batch', function () {
      return {
        filters: {
          course: frm.doc.course,
        },
      }
    })

    frm.set_query('student', function () {
      return {
        filters: {
          enabled: 1,
        },
      }
    })

    frm.trigger('fetch_register_courses')
    frm.trigger('setup_actions')
  },

  company: function (frm) {
    if (frm.doc.company) {
      frm.set_query('admission_register', function () {
        return {
          filters: {
            company: frm.doc.company,
            docstatus: 1,
            status: 'Admission Open',
          },
        }
      })
    }

    frm.set_value('admission_register', null)
    frm.set_value('fee_term', null)
  },

  course: function (frm) {
    if (frm.doc.course) {
      frappe.db.get_value('Course', frm.doc.course, 'fee_term').then((r) => {
        frm.set_value('fee_term', (r.message && r.message.fee_term) || null)
      })

      frm.call('get_course_fee_amount').then((r) => {
        frm.set_value('course_fee_amount', r.message)
      })
    } else {
      frm.set_value('fee_term', null)
    }

    frm.set_value('student_batch', null)
    frm.set_query('student_batch', function () {
      return {
        filters: {
          course: frm.doc.course,
        },
      }
    })
  },

  setup_actions: function (frm) {
    if (frm.is_new()) return

    const status = frm.doc.application_status
    const settings = frm.doc.__onload || {}
    const uses_offers = settings.requires_offer_acceptance
    const act = (label, method, args, group) =>
      frm.add_custom_button(
        label,
        () => frm.call(method, args || {}).then(() => frm.reload_doc()),
        group
      )

    if (['Admitted', 'Approved', 'Withdrawn', 'Declined'].includes(status)) {
      frm.disable_form()
    }

    const in_review = ['Applied', 'Under Review', 'Interview', 'Waitlisted']

    if (status === 'Applied') {
      act(__('Start Review'), 'start_review', null, __('Actions'))
    }
    if (in_review.includes(status)) {
      frm.add_custom_button(
        __('Schedule Interview'),
        () =>
          frappe.new_doc('Admission Interview', {
            student_applicant: frm.doc.name,
          }),
        __('Actions')
      )
    }
    if (in_review.includes(status) && status !== 'Waitlisted') {
      act(__('Waitlist'), 'waitlist', null, __('Actions'))
    }

    const can_offer = in_review
      .concat(['Rejected', 'Declined'])
      .includes(status)
    if (uses_offers && can_offer) {
      frm
        .add_custom_button(__('Make Offer'), () => frm.trigger('make_offer'))
        .addClass('btn-primary')
    }

    const can_approve = uses_offers
      ? status === 'Offered'
      : in_review.concat(['Rejected']).includes(status)
    if (can_approve) {
      const label = uses_offers
        ? __('Accept on Behalf of Applicant')
        : __('Approve')
      frm.add_custom_button(label, () => frm.trigger('approve'), __('Actions'))
    }

    if (in_review.concat(['Offered', 'Approved']).includes(status)) {
      frm.add_custom_button(
        __('Reject'),
        () => {
          frappe.prompt(
            {
              fieldtype: 'Small Text',
              fieldname: 'reason',
              label: __('Reason'),
            },
            (values) =>
              frm
                .call('reject', { reason: values.reason })
                .then(() => frm.reload_doc()),
            __('Reject Application'),
            __('Reject')
          )
        },
        __('Actions')
      )
    }

    if (status === 'Approved') {
      frm
        .add_custom_button(__('Enroll'), function () {
          frm.call('enroll_in_course').then((r) => {
            if (r.message) {
              frappe.msgprint(
                __(
                  'Course Enrollment {0} created and student enrolled in course.',
                  [
                    `<a href="/app/course-enrollment/${r.message}">${r.message}</a>`,
                  ]
                )
              )
            }
            frm.reload_doc()
          })
        })
        .addClass('btn-primary')
    }

    if (
      ['Approved', 'Admitted'].includes(status) &&
      settings.has_deposit &&
      !frm.doc.deposit_invoice
    ) {
      act(
        __('Create Deposit Invoice'),
        'create_deposit_invoice',
        null,
        __('Actions')
      )
    }

    frm.trigger('setup_document_actions')
  },

  make_offer: function (frm) {
    const dialog = new frappe.ui.Dialog({
      title: __('Make Offer'),
      fields: [
        {
          fieldtype: 'Date',
          fieldname: 'offer_expiry_date',
          label: __('Offer Expiry Date'),
          description: __(
            'Leave empty to use the validity in the Admission Template.'
          ),
        },
        {
          fieldtype: 'Check',
          fieldname: 'ignore_eligibility',
          label: __('Offer even though the applicant is not eligible'),
          hidden: frm.doc.eligibility_status !== 'Not Eligible',
        },
      ],
      primary_action_label: __('Make Offer and Email Applicant'),
      primary_action(values) {
        dialog.hide()
        frm.call('make_offer', values).then(() => frm.reload_doc())
      },
    })
    dialog.show()
  },

  approve: function (frm) {
    const call = (ignore_eligibility) =>
      frm.call('approve', { ignore_eligibility }).then(() => frm.reload_doc())

    if (frm.doc.eligibility_status === 'Not Eligible') {
      frappe.confirm(
        __(
          'The applicant does not meet the admission requirements. Approve anyway?'
        ),
        () => call(1)
      )
    } else {
      call(0)
    }
  },

  setup_document_actions: function (frm) {
    const to_check = (frm.doc.documents || []).filter(
      (row) => row.file && row.status === 'Submitted'
    )
    if (!to_check.length) return

    frm.dashboard.add_comment(
      __('{0} uploaded document(s) are waiting to be verified.', [
        to_check.length,
      ]),
      'blue',
      true
    )
    frm.add_custom_button(
      __('Verify Documents'),
      () => frm.trigger('verify_documents'),
      __('Actions')
    )
  },

  verify_documents: function (frm) {
    const rows = (frm.doc.documents || []).filter(
      (row) => row.file && row.status !== 'Verified'
    )
    if (!rows.length) return

    const row = rows[0]
    const dialog = new frappe.ui.Dialog({
      title: __('Verify {0}', [row.document_type]),
      fields: [
        {
          fieldtype: 'HTML',
          fieldname: 'file',
          options: `<p><a href="${encodeURI(
            row.file
          )}" target="_blank" rel="noopener">${__(
            'Open the uploaded file'
          )}</a></p>`,
        },
        {
          fieldtype: 'Small Text',
          fieldname: 'remarks',
          label: __('Remarks'),
          description: __(
            'Required when rejecting: tell the applicant what to upload instead.'
          ),
        },
      ],
      primary_action_label: __('Verified'),
      primary_action(values) {
        dialog.hide()
        verify('Verified', values.remarks)
      },
      secondary_action_label: __('Reject'),
      secondary_action() {
        const values = dialog.get_values(true)
        dialog.hide()
        verify('Rejected', values.remarks)
      },
    })

    const verify = (status, remarks) =>
      frm
        .call('verify_document', { row_name: row.name, status, remarks })
        .then(() => frm.reload_doc())
        .then(() => frm.trigger('verify_documents'))

    dialog.show()
  },

  admission_register: function (frm) {
    frm.set_value('course', null)
    frm._register_courses = []

    if (!frm.doc.admission_register) {
      frm.set_value('academic_term', null)
      return
    }

    frm.call('get_admission_register_details').then((r) => {
      const details = r.message
      if (!details) return

      frm.set_value('admission_based_on', details.admission_based_on)
      frm.set_value('academic_year', details.academic_year)
      frm.set_value('academic_term', details.academic_term || null)
      frm.set_value('registration_fee', details.registration_fee)
      frm.set_value('registration_fee_item', details.registration_fee_item)
      frm.set_value('registration_fee_amount', details.registration_fee_amount)

      if (details.admission_based_on === 'Course') {
        frm.set_value('course', details.course)
      } else if (details.admission_based_on === 'Program') {
        frm._register_courses = details.courses || []
      }
    })
  },

  fetch_register_courses: function (frm) {
    if (
      frm.doc.admission_register &&
      frm.doc.admission_based_on === 'Program'
    ) {
      frappe.db
        .get_doc('Admission Register', frm.doc.admission_register)
        .then((register) => {
          frm._register_courses = (register.courses || []).map(
            (row) => row.course
          )
        })
    }
  },

  is_already_a_student: function (frm) {
    if (!frm.doc.is_already_a_student) {
      frm.set_value('student', '')
      frm.refresh_field('student')
      return
    }

    frm.trigger('load_student_details')
  },

  student: function (frm) {
    frm.trigger('load_student_details')
  },

  load_student_details: function (frm) {
    if (!frm.doc.is_already_a_student || !frm.doc.student) return

    frm.call('get_student_details').then((r) => {
      const details = r.message
      if (!details) return

      const fields = [
        'first_name',
        'middle_name',
        'last_name',
        'email_address',
        'image',
        'date_of_birth',
        'gender',
        'blood_group',
        'student_mobile_number',
        'nationality',
        'address_line_1',
        'address_line_2',
        'city',
        'state',
        'pincode',
        'country',
      ]
      fields.forEach((field) => {
        frm.set_value(field, details[field] || '')
      })

      frm.clear_table('guardians')
      ;(details.guardians || []).forEach((row) => {
        frm.add_child('guardians', {
          guardian: row.guardian,
          guardian_name: row.guardian_name,
          relation: row.relation,
        })
      })
      frm.refresh_field('guardians')

      frm.clear_table('siblings')
      ;(details.siblings || []).forEach((row) => {
        frm.add_child('siblings', {
          studying_in_same_institute: row.studying_in_same_institute,
          full_name: row.full_name,
          gender: row.gender,
          student: row.student,
          institution: row.institution,
          program: row.program,
          date_of_birth: row.date_of_birth,
        })
      })
      frm.refresh_field('siblings')
    })
  },
})
