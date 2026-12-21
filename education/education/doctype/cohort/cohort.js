// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.ui.form.on('Cohort', {
  setup(frm) {
    // the cohort takes the Company of its program
    education.queries.setup_company_queries(frm, [
      'intake',
      'academic_year',
      'campus',
      'cohort_coordinator',
    ])
    frm.set_query('curriculum_version', () => ({
      filters: { program: frm.doc.program, disabled: 0 },
    }))
  },

  program(frm) {
    frm.trigger('set_default_curriculum')
  },

  intake(frm) {
    frm.trigger('set_default_curriculum')
  },

  academic_year(frm) {
    frm.trigger('set_default_curriculum')
  },

  set_default_curriculum(frm) {
    // the version in effect when the cohort starts, as the server picks it on save
    if (!frm.is_new() || !frm.doc.program) {
      return
    }
    frappe
      .xcall(
        'education.education.doctype.cohort.cohort.get_default_curriculum',
        {
          program: frm.doc.program,
          intake: frm.doc.intake,
          academic_year: frm.doc.academic_year,
        },
        'GET'
      )
      .then((curriculum) => frm.set_value('curriculum_version', curriculum))
  },
})
