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
      return { filters: education.queries.company(frm.doc.company) }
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

    if (['Admitted', 'Approved'].includes(frm.doc.application_status)) {
      frm.disable_form()
    }

    const actions = new education.ApplicantActions(frm)
    actions.add_buttons()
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

frappe.provide('education')

education.ApplicantActions = class ApplicantActions {
  constructor(frm) {
    this.frm = frm
    this.status = frm.doc.application_status
  }

  add_buttons() {
    if (!frappe.model.can_write('Student Applicant')) return

    // Applied only starts the review; decisions are made during review.
    const in_review = ['Under Review', 'Interview', 'Waitlisted']
    const onload = this.frm.doc.__onload || {}

    if (this.status === 'Draft') {
      this.primary(__('Submit Application'), () =>
        this.call('submit_application')
      )
    }
    if (this.status === 'Applied') {
      this.primary(__('Start Review'), () => this.call('start_review'))
    }
    if (['Applied', ...in_review].includes(this.status)) {
      this.action(__('Schedule Interview'), () => this.schedule_interview())
    }
    if (in_review.includes(this.status)) {
      this.add_decision_buttons(onload)
    }
    if (this.status === 'Offered') {
      this.action(__('Accept Offer for Applicant'), () => this.approve())
    }
    if ([...in_review, 'Offered', 'Approved'].includes(this.status)) {
      this.action(__('Reject'), () => this.ask_reason('reject', __('Reject')))
    }
    if (['Rejected', 'Declined'].includes(this.status)) {
      this.action(__('Reopen'), () => this.call('reopen'))
    }
    if (this.status === 'Approved') {
      this.primary(__('Enroll'), () => this.enroll())
    }
    if ((this.frm.doc.documents || []).some((row) => row.file)) {
      this.action(__('Review Documents'), () => this.review_documents())
    }
  }

  add_decision_buttons(onload) {
    if (this.status === 'Waitlisted') {
      this.action(__('Resume Review'), () => this.call('start_review'))
    } else {
      this.action(__('Waitlist'), () =>
        this.ask_reason('waitlist', __('Waitlist'))
      )
    }

    // Approve / Make Offer appear only when nothing blocks them; otherwise say what is left.
    const blockers = onload.admission_blockers || []
    if (blockers.length) {
      const items = blockers.map(
        (text) => `<li>${frappe.utils.escape_html(text)}</li>`
      )
      this.frm.dashboard.set_headline_alert(
        `${__(
          'Before you can approve this application:'
        )}<ul class="mb-0">${items.join('')}</ul>`,
        'yellow'
      )
    } else if (onload.uses_offer) {
      this.action(__('Make Offer'), () => this.make_offer())
    } else {
      this.action(__('Approve'), () => this.approve())
    }
  }

  primary(label, handler) {
    this.frm.add_custom_button(label, handler).addClass('btn-primary')
  }

  action(label, handler) {
    this.frm.add_custom_button(label, handler, __('Actions'))
  }

  // Always send a dict: with no args, Frappe passes None as the first argument.
  call(method, args = {}) {
    return this.frm.call(method, args).then((r) => {
      this.frm.reload_doc()
      return r
    })
  }

  ask_reason(method, title) {
    frappe.prompt(
      [{ fieldname: 'reason', fieldtype: 'Small Text', label: __('Reason') }],
      (values) => this.call(method, { reason: values.reason }),
      title,
      title
    )
  }

  eligibility_fields() {
    if (this.frm.doc.eligibility_status !== 'Not Eligible') return []
    return [
      {
        fieldtype: 'HTML',
        options: `<p class="text-danger">${frappe.utils.escape_html(
          this.frm.doc.eligibility_notes || ''
        )}</p>`,
      },
      {
        fieldname: 'ignore_eligibility',
        fieldtype: 'Check',
        label: __('Ignore eligibility (Education Manager only)'),
      },
    ]
  }

  make_offer() {
    frappe.prompt(
      [
        {
          fieldname: 'offer_expiry_date',
          fieldtype: 'Date',
          label: __('Offer Expiry Date'),
          description: __(
            'Leave empty to use the validity of the Admission Template.'
          ),
        },
        ...this.eligibility_fields(),
      ],
      (values) => this.call('make_offer', values),
      __('Make Offer'),
      __('Make Offer')
    )
  }

  approve() {
    const fields = this.eligibility_fields()
    if (!fields.length) {
      this.call('approve')
      return
    }
    frappe.prompt(
      fields,
      (values) => this.call('approve', values),
      __('Approve'),
      __('Approve')
    )
  }

  enroll() {
    this.frm.call('enroll_in_course').then((r) => {
      if (r.message) {
        frappe.msgprint(
          __('Course Enrollment {0} created and student enrolled in course.', [
            frappe.utils.get_form_link('Course Enrollment', r.message, true),
          ])
        )
      }
      this.frm.reload_doc()
    })
  }

  schedule_interview() {
    frappe.new_doc('Admission Interview', {
      student_applicant: this.frm.doc.name,
    })
  }

  review_documents() {
    const rows = (this.frm.doc.documents || []).filter((row) => row.file)
    const dialog = new frappe.ui.Dialog({
      title: __('Review Documents'),
      size: 'large',
      fields: rows.map((row) => ({
        fieldname: row.name,
        fieldtype: 'Select',
        label: `${row.document_type} (${__(row.status)})`,
        options: ['', 'Verified', 'Rejected'],
        description: `<a href="${encodeURI(row.file)}" target="_blank">${__(
          'Open file'
        )}</a>`,
      })),
      primary_action_label: __('Save'),
      primary_action: async (values) => {
        for (const row of rows) {
          if (!values[row.name]) continue
          let remarks = null
          if (values[row.name] === 'Rejected') {
            remarks = await this.ask_remarks(row.document_type)
          }
          await this.frm.call('verify_document', {
            row_name: row.name,
            status: values[row.name],
            remarks: remarks,
          })
        }
        dialog.hide()
        this.frm.reload_doc()
      },
    })
    dialog.show()
  }

  ask_remarks(document_type) {
    return new Promise((resolve) => {
      frappe.prompt(
        [
          {
            fieldname: 'remarks',
            fieldtype: 'Small Text',
            label: __('Remarks'),
            reqd: 1,
          },
        ],
        (values) => resolve(values.remarks),
        __('Why is {0} rejected?', [document_type])
      )
    })
  }
}
