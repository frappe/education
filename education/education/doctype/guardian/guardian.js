// Copyright (c) 2016, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Guardian', {
  refresh(frm) {
    if (frm.is_new() || frm.doc.user) {
      return
    }
    frm.add_custom_button(__('Invite to Portal'), () => {
      frappe
        .call({
          method:
            'education.education.doctype.guardian.guardian.invite_guardian',
          args: { guardian: frm.doc.name },
          freeze: true,
        })
        .then(() => frm.reload_doc())
    })
  },
})
