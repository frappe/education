// Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
// For license information, please see license.txt

frappe.provide('education.queries')

// A record without a company is shared by all companies, as in education/company.py.
education.queries.company = function (company, filters = {}) {
  if (!company) {
    return filters
  }
  return { ...filters, company: ['in', [company, '']] }
}

// Filter each field by the form's company, like erpnext.queries.setup_queries.
// In a table, a row with its own company, such as a Fee Category Default, uses that.
education.queries.setup_company_queries = function (frm, fieldnames, table) {
  const query = (doc, cdt, cdn) => {
    const row = table ? locals[cdt][cdn] : doc
    return {
      filters: education.queries.company(row.company || frm.doc.company),
    }
  }
  for (const fieldname of fieldnames) {
    if (table) {
      frm.set_query(fieldname, table, query)
    } else {
      frm.set_query(fieldname, query)
    }
  }
}
