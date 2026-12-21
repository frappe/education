// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Institution Profile', {
  refresh(frm) {
    education.profile.set_engine_options(frm)
    const locked = frm.doc.__onload?.institution_type_locked
    frm.set_df_property('institution_type', 'read_only', locked ? 1 : 0)
    const cohort_key_locked = frm.doc.__onload?.cohort_key_locked
    frm.set_df_property('cohort_key', 'read_only', cohort_key_locked ? 1 : 0)
  },
})
