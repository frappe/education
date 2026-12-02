frappe.views.calendar['Admission Interview'] = {
  field_map: {
    start: 'scheduled_on',
    end: 'ends_on',
    id: 'name',
    title: 'applicant_name',
    allDay: 'allDay',
  },
  gantt: false,
  order_by: 'scheduled_on',
  filters: [
    {
      fieldtype: 'Link',
      fieldname: 'admission_register',
      options: 'Admission Register',
      label: __('Admission Register'),
    },
    {
      fieldtype: 'Select',
      fieldname: 'interview_type',
      options: '\nInterview\nEntrance Test\nAssessment',
      label: __('Type'),
    },
  ],
}
