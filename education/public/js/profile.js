// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.provide('education.profile')

// The institution rules for a Program, or for a Company when no Program is given,
// or the site's rules without either.
// Read rules through this, never through the institution type.
education.profile.get = async function (program, company) {
  const { message } = await frappe.call({
    method: 'education.education.profile.get_profile_for_client',
    type: 'GET',
    args: { program, company },
  })
  return message
}

// Engine settings are Autocomplete fields; their options are the registered engines.
education.profile.set_engine_options = function (frm) {
  const options = frm.doc.__onload?.engine_options || {}
  for (const [fieldname, names] of Object.entries(options)) {
    const field = frm.fields_dict[fieldname]
    if (field) {
      frm.set_df_property(fieldname, 'options', names)
      // the control reads df.options only when it draws its input, before refresh runs
      field.set_data(names)
    }
  }
}
