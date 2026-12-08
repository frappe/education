// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.views.calendar['Admission Interview'] = {
  field_map: {
    start: 'scheduled_on',
    end: 'ends_on',
    id: 'name',
    title: 'applicant_name',
    allDay: 'allDay',
  },
  filters: ['admission_register', 'status'],
  get_events_method: 'frappe.desk.calendar.get_events',
  get_css_class(data) {
    return {
      Scheduled: 'warning',
      Completed: 'success',
      'No Show': 'danger',
      Cancelled: 'default',
    }[data.status]
  },
}
