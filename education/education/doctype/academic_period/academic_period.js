// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Academic Period', {
  // the Company comes from the academic year
  async company(frm) {
    if (!frm.is_new() || frm.doc.period_type || !frm.doc.company) {
      return
    }
    const profile = await education.profile.get(null, frm.doc.company)
    if (profile.period_type) {
      frm.set_value('period_type', profile.period_type)
    }
  },
})
