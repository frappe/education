import frappe
from frappe.integrations.frappe_providers.frappecloud_billing import is_fc_site
from frappe.sessions import get_csrf_token

# the page carries the session's CSRF token, so it must not be cached
no_cache = 1


def get_context(context):
	abbr = frappe.db.get_single_value("Education Settings", "school_college_name_abbreviation")
	logo = frappe.db.get_single_value("Education Settings", "school_college_logo")
	context.abbr = abbr or "Frappe Education"
	context.logo = logo or "/favicon.png"
	# the session makes its token lazily; make it now so the portal's POST requests carry it
	context.csrf_token = get_csrf_token()
	context.is_fc_site = is_fc_site()
