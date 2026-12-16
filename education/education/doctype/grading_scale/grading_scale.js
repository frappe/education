// Copyright (c) 2016, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Grading Scale', {
  refresh(frm) {
    frm.trigger('set_band_columns')
    frm.set_df_property('bands', 'read_only', frm.doc.locked)

    if (frm.doc.locked) {
      frm.dashboard.set_headline(
        __(
          'Results use this scale, so it is locked. Create a new version to change it.'
        )
      )
    }
    frm.trigger('set_example_button')
    if (
      !frm.is_new() &&
      !frm.doc.superseded_by &&
      frappe.model.can_create('Grading Scale')
    ) {
      frm.add_custom_button(__('New Version'), () =>
        frm.trigger('create_new_version')
      )
    }
  },

  scale_type(frm) {
    frm.trigger('set_band_columns')
    frm.trigger('set_example_button')
    frm.refresh_fields()
  },

  set_example_button(frm) {
    // shown as soon as a scale type is picked, also on a new scale
    const label = __('Load Example Bands')
    if (!frm.doc.locked && frm.doc.scale_type) {
      frm.add_custom_button(label, () => frm.trigger('load_example_bands'))
    } else {
      frm.remove_custom_button(label)
    }
  },

  set_band_columns(frm) {
    // as in grading_scale.py
    const score_types = [
      'Marks to grade',
      'Marks to grade points',
      'Classification',
    ]
    const points_required = ['Marks to grade points']
    const without_points = ['Competence', 'Pass/Fail']

    const grid = frm.fields_dict.bands.grid
    const scores = score_types.includes(frm.doc.scale_type)
    for (const fieldname of ['from_score', 'to_score']) {
      grid.update_docfield_property(fieldname, 'hidden', !scores)
      grid.update_docfield_property(fieldname, 'reqd', scores)
    }
    grid.update_docfield_property(
      'grade_points',
      'hidden',
      without_points.includes(frm.doc.scale_type)
    )
    grid.update_docfield_property(
      'grade_points',
      'reqd',
      points_required.includes(frm.doc.scale_type)
    )
    grid.reset_grid()
  },

  load_example_bands(frm) {
    const load = () =>
      frappe
        .xcall(
          'education.presets.grading_scales.get_example_bands',
          { scale_type: frm.doc.scale_type },
          'GET'
        )
        .then((example) => {
          if (example.minimum_score !== undefined) {
            frm.set_value('minimum_score', example.minimum_score)
            frm.set_value('maximum_score', example.maximum_score)
          }
          frm.clear_table('bands')
          for (const band of example.bands) {
            frm.add_child('bands', band)
          }
          frm.refresh_field('bands')
        })

    // a new form starts with one empty row
    if ((frm.doc.bands || []).some((band) => band.grade)) {
      frappe.confirm(__('Replace the bands with the example bands?'), load)
    } else {
      load()
    }
  },

  create_new_version(frm) {
    frappe.prompt(
      [
        {
          fieldname: 'scale_name',
          fieldtype: 'Data',
          label: __('Scale Name'),
          reqd: 1,
          description: __('A name of its own, such as {0}.', [
            `${frm.doc.scale_name} ${new Date().getFullYear() + 1}`,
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
      ({ scale_name, effective_from }) =>
        frm
          .call('create_new_version', { scale_name, effective_from })
          .then((r) => frappe.set_route('Form', 'Grading Scale', r.message)),
      __('New Version'),
      __('Create')
    )
  },
})
