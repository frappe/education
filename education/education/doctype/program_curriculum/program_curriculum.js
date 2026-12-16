// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Program Curriculum', {
  setup(frm) {
    // the curriculum takes the Company of its program
    frm.set_query('unit', 'units', () => ({
      filters: education.queries.company(frm.doc.company),
    }))
    frm.set_query('classification_scale', () => ({
      filters: education.queries.company(frm.doc.company, {
        scale_type: 'Classification',
        disabled: 0,
      }),
    }))
  },

  refresh(frm) {
    frm.trigger('set_period_label')
    frm.trigger('set_locked_fields')
    if (
      !frm.is_new() &&
      !frm.doc.disabled &&
      frappe.model.can_create('Program Curriculum')
    ) {
      frm.add_custom_button(__('New Version'), () =>
        frm.trigger('create_new_version')
      )
    }
  },

  program(frm) {
    frm.trigger('set_period_label')
  },

  set_period_label(frm) {
    // the Period column counts the periods of the program's type, such as semesters
    const grid = frm.fields_dict.units.grid
    const set_label = (label) => {
      grid.update_docfield_property('period', 'label', label)
      grid.reset_grid()
    }
    if (!frm.doc.program) {
      set_label(__('Period'))
      return
    }
    frappe
      .xcall(
        'education.education.profile.get_profile_for_client',
        { program: frm.doc.program },
        'GET'
      )
      .then((profile) => set_label(__(profile.period_type || 'Period')))
  },

  set_locked_fields(frm) {
    // as in program_curriculum.py; disabled and the description stay editable
    const locked_fields = [
      'effective_from',
      'total_credits_required',
      'min_credits_per_period',
      'max_credits_per_period',
      'classification_scale',
      'units',
      'category_minimums',
    ]
    for (const fieldname of locked_fields) {
      frm.set_df_property(fieldname, 'read_only', frm.doc.locked)
    }
    if (frm.doc.locked) {
      frm.dashboard.set_headline(
        __(
          'Cohorts follow this curriculum, so it is locked. Create a new version to change it.'
        )
      )
    }
  },

  create_new_version(frm) {
    frappe.prompt(
      [
        {
          fieldname: 'curriculum_name',
          fieldtype: 'Data',
          label: __('Curriculum Name'),
          reqd: 1,
          description: __('A name of its own, such as {0}.', [
            `${frm.doc.curriculum_name} ${new Date().getFullYear() + 1}`,
          ]),
        },
        {
          fieldname: 'effective_from',
          fieldtype: 'Date',
          label: __('Effective From'),
          reqd: 1,
          default: frappe.datetime.get_today(),
          description: __('Must be after {0}, the date of this version.', [
            frappe.datetime.str_to_user(frm.doc.effective_from),
          ]),
        },
      ],
      ({ curriculum_name, effective_from }) =>
        frm
          .call('create_new_version', { curriculum_name, effective_from })
          .then((r) =>
            frappe.set_route('Form', 'Program Curriculum', r.message)
          ),
      __('New Version'),
      __('Create')
    )
  },
})

frappe.ui.form.on('Program Curriculum Unit', {
  unit(frm, cdt, cdn) {
    // start from the unit's default credits; the curriculum may change them
    const row = locals[cdt][cdn]
    if (!row.unit) {
      return
    }
    frappe.db
      .get_value('Unit', row.unit, 'credits')
      .then((r) =>
        frappe.model.set_value(cdt, cdn, 'credits', r.message.credits)
      )
  },
})
