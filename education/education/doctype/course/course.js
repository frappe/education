frappe.ui.form.on('Course', {
  setup: function (frm) {
    // if (!cur_frm.doc.__islocal) {
    //   frm.add_custom_button(__('Add to Programs'), function () {
    //     frm.trigger('add_course_to_programs')
    //   })
    // }

    frm.set_query('default_grading_scale', function () {
      return {
        filters: {
          docstatus: 1,
        },
      }
    })

    frm.set_query('grade_template', function () {
      return {
        filters: {
          company: frm.doc.company,
        },
      }
    })

    frm.set_query('fee_term', function () {
      return {
        filters: education.queries.company(frm.doc.company, { docstatus: 1 }),
      }
    })

    education.queries.setup_company_queries(frm, [
      'program',
      'next_course',
      'area_of_specialization',
      'department',
    ])

    frm.set_query('grade_template', 'subjects', function () {
      return {
        filters: {
          company: frm.doc.company,
        },
      }
    })

    frm.set_query('default_grading_scale', function () {
      return {
        filters: {
          company: frm.doc.company,
        },
      }
    })
  },

  //   add_course_to_programs: function (frm) {
  //     get_programs_without_course(frm.doc.name).then((r) => {
  //       if (r.message.length) {
  //         frappe.prompt(
  //           [
  //             {
  //               fieldname: 'programs',
  //               label: __('Programs'),
  //               fieldtype: 'MultiSelectPills',
  //               get_data: function () {
  //                 return r.message
  //               },
  //             },
  //             {
  //               fieldtype: 'Check',
  //               label: __('Is Mandatory'),
  //               fieldname: 'mandatory',
  //             },
  //           ],
  //           function (data) {
  //             frappe.call({
  //               method:
  //                 'education.education.doctype.course.course.add_course_to_programs',
  //               args: {
  //                 course: frm.doc.name,
  //                 programs: data.programs,
  //                 mandatory: data.mandatory,
  //               },
  //               callback: function (r) {
  //                 if (!r.exc) {
  //                   frm.reload_doc()
  //                 }
  //               },
  //               freeze: true,
  //               freeze_message: __('...Adding Course to Programs'),
  //             })
  //           },
  //           __('Add Course to Programs'),
  //           __('Add')
  //         )
  //       } else {
  //         frappe.msgprint(
  //           __('This course is already added to the existing programs')
  //         )
  //       }
  //     })
  //   },
})

// frappe.ui.form.on('Course Topic', {
//   topics_add: function (frm) {
//     frm.fields_dict['topics'].grid.get_field('topic').get_query = function (
//       doc
//     ) {
//       var topics_list = []
//       if (!doc.__islocal) topics_list.push(doc.name)
//       $.each(doc.topics, function (idx, val) {
//         if (val.topic) topics_list.push(val.topic)
//       })
//       return { filters: [['Topic', 'name', 'not in', topics_list]] }
//     }
//   },
// })

// let get_programs_without_course = function (course) {
//   return frappe.call({
//     type: 'GET',
//     method:
//       'education.education.doctype.course.course.get_programs_without_course',
//     args: { course: course },
//   })
// }

frappe.ui.form.on('Course Subject', {
  subjects_add: function (frm) {
    frm.fields_dict['subjects'].grid.get_field('subject').get_query = function (
      doc
    ) {
      var subjects_list = []
      $.each(doc.subjects, function (idx, val) {
        if (val.subject) subjects_list.push(val.subject)
      })
      return { filters: [['Subject', 'name', 'not in', subjects_list]] }
    }
  },
})
