# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""An Education record may only link to records of its own company, and a new
top-level record takes the user's company.

A linked record without a company is shared, so it fits every company. Forms apply the
same rule to their link searches with `education.queries.company` (public/js/queries.js).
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


def set_default_company(doc):
	"""Fill a blank Company from the user's default, or the only Company the user may use.

	For top-level records. Shared masters must not call this.
	"""
	if doc.company:
		return
	company = frappe.defaults.get_user_default("Company")
	if not company:
		permitted = frappe.get_list("Company", pluck="name", limit=2)
		company = permitted[0] if len(permitted) == 1 else None
	if company:
		doc.company = company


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
		"""Every filled link to a company record, with the company it must belong to.
		Rows without a company, on a parent without one, are not checked."""
		doc = self.doc
		links = list(get_row_links(doc, doc.get("company")))
		for table in doc.meta.get_table_fields():
			for row in doc.get(table.fieldname) or []:
				# a child row with its own company, such as a Fee Category Default, uses that
				company = row.get("company") or doc.get("company")
				links.extend(get_row_links(row, company, table))
		return links

	def throw(self, link, linked_company):
		message = _("{0} {1} belongs to Company {2}, not to Company {3}.").format(
			_(link.df.label),
			frappe.bold(link.value),
			frappe.bold(linked_company),
			frappe.bold(link.company),
		)
		if link.table:
			message = _("Row {0} of {1}: {2}").format(link.row.idx, _(link.table.label), message)
		frappe.throw(message, title=_("Wrong Company"))


def get_row_links(row, company, table=None):
	if not company:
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
