frappe.listview_settings['Student'] = {
  add_fields: ['image', 'enabled'],
  get_indicator(doc) {
    return doc.enabled
      ? [__('Enabled'), 'green', 'enabled,=,1']
      : [__('Disabled'), 'gray', 'enabled,=,0']
  },
}
