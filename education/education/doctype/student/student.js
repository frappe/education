// Copyright (c) 2016, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Student', {
  setup(frm) {
    frm.set_query('user', () => ({ filters: { ignore_user_type: 1 } }))
    // each guardian once
    frm.set_query('guardian', 'guardians', (doc) => ({
      filters: [
        [
          'name',
          'not in',
          (doc.guardians || []).map((row) => row.guardian).filter(Boolean),
        ],
      ],
    }))
  },

  refresh(frm) {
    education.render_address_and_contact(frm)
    set_email_reqd(frm)
    if (frm.doc.customer) {
      frm.add_custom_button(__('Accounting Ledger'), () => {
        frappe.set_route('query-report', 'General Ledger', {
          party_type: 'Customer',
          party: frm.doc.customer,
        })
      })
    }
  },

  company(frm) {
    set_email_reqd(frm)
  },

  // a person already studying at another institution: start from their Contact
  contact(frm) {
    if (!frm.doc.contact) {
      return
    }
    const fields = [
      'first_name',
      'middle_name',
      'last_name',
      'gender',
      'email_id',
      'mobile_no',
    ]
    frappe.db.get_value('Contact', frm.doc.contact, fields).then((r) => {
      const contact = r.message || {}
      for (const fieldname of fields) {
        if (contact[fieldname] && !frm.doc[fieldname]) {
          frm.set_value(fieldname, contact[fieldname])
        }
      }
    })
  },
})

// A new student needs an email address when the institution creates portal users.
function set_email_reqd(frm) {
  if (!frm.is_new() || !frm.doc.company) {
    frm.toggle_reqd('email_id', false)
    return
  }
  education.profile.get(null, frm.doc.company).then((profile) => {
    frm.toggle_reqd('email_id', profile.create_student_user !== 'No')
  })
}
