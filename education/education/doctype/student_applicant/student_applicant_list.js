const APPLICATION_STATUS_COLORS = {
  Draft: 'gray',
  Applied: 'orange',
  'Under Review': 'orange',
  Interview: 'purple',
  Waitlisted: 'yellow',
  Offered: 'cyan',
  Approved: 'green',
  Admitted: 'blue',
  Rejected: 'red',
  Declined: 'red',
  Withdrawn: 'gray',
}

frappe.listview_settings['Student Applicant'] = {
  add_fields: ['application_status', 'paid'],
  has_indicator_for_draft: 1,
  get_indicator: function (doc) {
    const status = doc.application_status
    if (!status) return
    return [
      __(status),
      APPLICATION_STATUS_COLORS[status] || 'gray',
      `application_status,=,${status}`,
    ]
  },
}
