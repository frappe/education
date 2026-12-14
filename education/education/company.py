# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Company rules for records of several institutions on one site.

Every institution is a Company. A record either belongs to one Company or, with a blank
Company, is shared by all of them:

- Company records (Company is mandatory) take the user's Company, or the Company of their
  parent through `fetch_from: <parent>.company` on a read-only Company field.
- A shared master (Company is optional) stays blank while it links only shared or site-wide
  records. A new one that links records of a Company takes that Company.
- A record may only link records of its own Company, or shared ones. A shared record may
  only link shared ones. The Company never changes once saved (set_only_once).

Forms apply the same rule to their link searches with `education.queries.company`
(public/js/queries.js); server code uses `company_filters`.
"""

from collections import defaultdict

import frappe
from frappe import _

EDUCATION_MODULE = "Education"


def validate_company_links(doc, method=None):
	"""doc_events hook for all doctypes. Only Education records are checked."""
	if doc.meta.module != EDUCATION_MODULE:
		return
	# patches and installs save old records as they are
	if frappe.flags.in_install or frappe.flags.in_patch or frappe.flags.in_migrate:
		return
	CompanyLinkCheck(doc).run()


def set_company(doc):
	"""Fill a blank Company on a new record. Call it first in `before_insert`.

	Records with a parent need not call it: Frappe fills their Company from the parent
	before `before_insert` runs.
	"""
	if doc.get("company"):
		return
	df = doc.meta.get_field("company")
	if df.fetch_from:
		return
	doc.company = get_user_company() if df.reqd else get_company_of_links(doc)


def get_user_company():
	"""The user's default Company, or the only Company the user may use."""
	company = frappe.defaults.get_user_default("Company")
	if company:
		return company
	permitted = frappe.get_list("Company", pluck="name", limit=2)
	return permitted[0] if len(permitted) == 1 else None


def get_permitted_companies(user=None):
	"""The Companies a user is limited to by user permissions, or None for a user who may see
	every Company, such as group-level staff."""
	user = user or frappe.session.user
	if user == "Administrator":
		return None
	permissions = frappe.permissions.get_user_permissions(user).get("Company")
	return [permission.get("doc") for permission in permissions] if permissions else None


def get_company_of_links(doc):
	"""The Company of the records a shared master links, when they all have the same one.

	Links to several Companies are left to the link check to reject.
	"""
	links = CompanyLinkCheck(doc).get_links()
	companies = {company for company in get_linked_companies(links).values() if company}
	return companies.pop() if len(companies) == 1 else None


def company_filters(company, filters=None):
	"""Filters for records of the Company and shared records, as in education.queries.company."""
	filters = dict(filters or {})
	if company:
		filters["company"] = ["in", [company, ""]]
	return filters


def get_branding(company):
	"""Logo, letter head and email sender of a Company, for prints, emails and portals."""
	logo, letter_head = frappe.get_cached_value("Company", company, ["company_logo", "default_letter_head"])
	email_account = frappe.db.get_value("Institution Settings", company, "email_account")
	return frappe._dict(logo=logo, letter_head=letter_head, email_account=email_account)


def append_company_abbr(name, company):
	"""A record name unique across Companies, as with ERPNext cost centers: "2026/27 - UON".

	Without a Company the name stays as it is; the mandatory check then stops the insert.
	"""
	name = name.strip()
	abbr = company and frappe.get_cached_value("Company", company, "abbr")
	return f"{name} - {abbr}" if abbr else name


class CompanyLinkCheck:
	def __init__(self, doc):
		self.doc = doc

	def run(self):
		links = self.get_links()
		companies = get_linked_companies(links)
		for link in links:
			linked_company = companies.get((link.doctype, link.value))
			if linked_company and linked_company != link.company:
				self.throw(link, linked_company)

	def get_links(self):
		"""Every filled link to a Company record, with the Company it must belong to.
		A Company of "" means the link must be shared too."""
		doc = self.doc
		company = get_required_company(doc)
		links = list(get_row_links(doc, company))
		for table in doc.meta.get_table_fields():
			for row in doc.get(table.fieldname) or []:
				# a child row with its own company, such as a Fee Category Default, uses that
				links.extend(get_row_links(row, row.get("company") or company, table))
		return links

	def throw(self, link, linked_company):
		label, value = _(link.df.label), frappe.bold(link.value)
		if link.company:
			message = _("{0} {1} belongs to Company {2}, not to Company {3}.").format(
				label, value, frappe.bold(linked_company), frappe.bold(link.company)
			)
		else:
			message = _(
				"{0} {1} belongs to Company {2}. A record shared by all Companies may only link shared records."
			).format(label, value, frappe.bold(linked_company))
		if link.table:
			message = _("Row {0} of {1}: {2}").format(link.row.idx, _(link.table.label), message)
		frappe.throw(message, title=_("Wrong Company"))


def get_required_company(doc):
	"""The Company that the links of a record must belong to: its own Company, "" for a shared
	record, or None when there is nothing to check.

	Records without a Company field are not checked, nor a blank mandatory Company, which the
	mandatory check stops."""
	if not has_company_field(doc.doctype):
		return None
	if doc.company:
		return doc.company
	return None if doc.meta.get_field("company").reqd else ""


def get_row_links(row, company, table=None):
	if company is None:
		return
	for df in get_company_link_fields(row.doctype):
		value = row.get(df.fieldname)
		if value:
			yield frappe._dict(df=df, doctype=df.options, value=value, company=company, row=row, table=table)


def get_linked_companies(links):
	"""Company of each linked record, with one query per linked doctype."""
	names = defaultdict(set)
	for link in links:
		names[link.doctype].add(link.value)

	companies = {}
	for doctype, values in names.items():
		for name, company in frappe.get_all(
			doctype, filters={"name": ("in", list(values))}, fields=["name", "company"], as_list=True
		):
			companies[(doctype, name)] = company
	return companies


def get_company_link_fields(doctype):
	return [
		df
		for df in frappe.get_meta(doctype).get_link_fields()
		if df.fieldname != "amended_from" and has_company_field(df.options)
	]


def has_company_field(doctype):
	df = frappe.get_meta(doctype).get_field("company")
	return bool(df and df.fieldtype == "Link" and df.options == "Company")
