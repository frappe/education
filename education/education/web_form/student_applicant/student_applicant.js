// This file is rendered with Jinja before it is sent: do not use double braces or brace-percent.

frappe.ready(function () {
  const API = 'education.api.admissions.'
  const STATUS_COLORS = {
    Draft: 'gray',
    Applied: 'blue',
    'Under Review': 'blue',
    Interview: 'blue',
    Waitlisted: 'orange',
    Offered: 'green',
    Approved: 'green',
    Admitted: 'green',
    Rejected: 'red',
    Declined: 'red',
    Withdrawn: 'gray',
  }
  const DOCUMENT_COLORS = {
    Pending: 'gray',
    Submitted: 'blue',
    Verified: 'green',
    Rejected: 'red',
  }
  const esc = (value) =>
    frappe.utils.escape_html(value == null ? '' : String(value))

  function init() {
    const web_form = frappe.web_form
    if (!web_form || !web_form.doc) return

    if (web_form.doc.name) {
      load_application(web_form.doc.name)
    }

    if (web_form.is_new || web_form.in_edit_mode) {
      setup_course_field(web_form)
      web_form.on('admission_register', () => setup_course_field(web_form))
    }
  }

  // ------------------------------------------------------------ course choice

  function setup_course_field(web_form) {
    const course_field = web_form.fields_dict.course
    const register = web_form.get_value('admission_register')
    if (!course_field) return

    if (!register) {
      course_field.set_data([])
      return
    }

    frappe
      .call({
        method: API + 'get_admission_form_details',
        type: 'GET',
        args: { admission_register: register },
      })
      .then((r) => {
        const details = r.message
        if (!details) return

        // Frappe shows Link fields on web forms as a list of choices: offer this
        // register's courses only (the server checks the course again on save)
        const courses = details.courses || []
        course_field.set_data(courses)

        if (details.admission_based_on === 'Course') {
          // the register has one course: the school fills it in
          web_form.set_value('course', courses[0])
          course_field.toggle(false)
          return
        }

        course_field.toggle(true)
        const course = web_form.get_value('course')
        if (course && !courses.includes(course)) {
          web_form.set_value('course', '')
        }
        course_field.set_description(
          __('Offered courses: {0}', [courses.map(esc).join(', ')])
        )
      })
  }

  // ------------------------------------------------------------ saved application

  function load_application(name) {
    frappe
      .call({ method: API + 'get_application', type: 'GET', args: { name } })
      .then((r) => r.message && render_panel(r.message))
  }

  function render_panel(app) {
    let $panel = $('.applicant-panel')
    if (!$panel.length) {
      $panel = $('<div class="applicant-panel mb-6"></div>')
      $('.web-form-wrapper').before($panel)
    }

    const color = STATUS_COLORS[app.status] || 'gray'
    let html = `
      <div class="d-flex justify-content-between align-items-center mb-3">
        <h4 class="m-0">${__('Application')} ${esc(app.name)}</h4>
        <span class="indicator-pill ${color}">${esc(__(app.status))}</span>
      </div>`

    if (app.status_reason) {
      html += `<p class="text-muted">${esc(app.status_reason)}</p>`
    }
    if (app.status === 'Draft' && app.eligibility_status === 'Not Eligible') {
      html += `<div class="alert alert-warning">${esc(
        app.eligibility_notes
      ).replace(/\n/g, '<br>')}</div>`
    }

    html += render_documents(app)
    html += render_offer(app)
    html += '<div class="applicant-actions mt-3"></div>'
    $panel.html(html)

    bind_uploads($panel, app)
    render_actions($panel.find('.applicant-actions'), app)
  }

  function render_documents(app) {
    if (!app.documents.length) return ''

    const rows = app.documents
      .map((doc) => {
        const color = DOCUMENT_COLORS[doc.status] || 'gray'
        const file = doc.file
          ? `<a href="${esc(doc.file)}" target="_blank" rel="noopener">${__(
              'View'
            )}</a>`
          : ''
        const can_replace = app.can_upload && doc.status !== 'Verified'
        const upload = can_replace
          ? `<label class="btn btn-xs btn-default m-0">
              ${doc.file ? __('Replace') : __('Upload')}
              <input type="file" class="hidden" data-row="${esc(doc.name)}">
            </label>`
          : ''
        const remarks = doc.remarks
          ? `<div class="small text-muted">${esc(doc.remarks)}</div>`
          : ''
        return `
          <tr>
            <td>${esc(doc.document_type)}${
          doc.mandatory ? ' *' : ''
        }${remarks}</td>
            <td><span class="indicator-pill ${color}">${esc(
          __(doc.status)
        )}</span></td>
            <td class="text-right">${file} ${upload}</td>
          </tr>`
      })
      .join('')

    return `
      <h5>${__('Documents')}</h5>
      <table class="table table-bordered">
        <tbody>${rows}</tbody>
      </table>
      <p class="small text-muted">${__(
        '* Required before you can submit the application.'
      )}</p>`
  }

  function render_offer(app) {
    if (!app.offer) return ''

    const expiry = app.offer.offer_expiry_date
      ? `<p>${__('Please respond by {0}.', [
          esc(frappe.datetime.str_to_user(app.offer.offer_expiry_date)),
        ])}</p>`
      : ''
    return `
      <div class="alert alert-success">
        <h5>${__('You have been offered a place')}</h5>
        ${expiry}
      </div>`
  }

  function bind_uploads($panel, app) {
    $panel.find('input[type=file]').on('change', function () {
      const file = this.files && this.files[0]
      if (!file) return
      upload_document(app.name, $(this).data('row'), file)
    })
  }

  function upload_document(name, row_name, file) {
    const form_data = new FormData()
    form_data.append('file', file, file.name)
    form_data.append('doctype', 'Student Applicant')
    form_data.append('docname', name)
    form_data.append('is_private', 1)

    frappe.dom.freeze(__('Uploading...'))
    fetch('/api/method/upload_file', {
      method: 'POST',
      headers: {
        'X-Frappe-CSRF-Token': frappe.csrf_token,
        Accept: 'application/json',
      },
      body: form_data,
    })
      .then((response) =>
        response.json().then((data) => ({ ok: response.ok, data }))
      )
      .then(({ ok, data }) => {
        if (!ok || !data.message) {
          throw new Error(
            parse_error(data) || __('The file could not be uploaded.')
          )
        }
        return frappe.call({
          method: API + 'attach_document',
          args: { name, row_name, file_url: data.message.file_url },
        })
      })
      .then((r) => r && r.message && render_panel(r.message))
      .catch((error) => frappe.msgprint(esc(error.message)))
      .finally(() => frappe.dom.unfreeze())
  }

  function parse_error(data) {
    try {
      const messages = JSON.parse(data._server_messages || '[]')
      return messages.length ? JSON.parse(messages[0]).message : data.exception
    } catch (e) {
      return data && data.exception
    }
  }

  // ------------------------------------------------------------ actions

  function render_actions($actions, app) {
    const add = (label, cls, handler) => {
      $(
        `<button type="button" class="btn btn-sm ${cls} mr-2">${label}</button>`
      )
        .on('click', handler)
        .appendTo($actions)
    }
    const run = (method, args, confirm_message) => {
      const call = () =>
        frappe
          .call({
            method: API + method,
            args: Object.assign({ name: app.name }, args),
          })
          .then((r) => r.message && render_panel(r.message))
      confirm_message ? frappe.confirm(confirm_message, call) : call()
    }

    if (app.can_submit) {
      add(__('Submit Application'), 'btn-primary', () =>
        run(
          'submit_application',
          {},
          __(
            'Submit the application to the school? You cannot change the details after this.'
          )
        )
      )
    }

    if (app.offer) {
      add(__('Accept Offer'), 'btn-primary', () => accept_offer(app, run))
      add(__('Decline Offer'), 'btn-default', () =>
        run(
          'respond_to_offer',
          { accept: 0 },
          __('Decline the offer? This cannot be undone.')
        )
      )
    }

    if (app.can_withdraw) {
      add(__('Withdraw Application'), 'btn-default', () =>
        run(
          'withdraw_application',
          {},
          __('Withdraw the application? This cannot be undone.')
        )
      )
    }
  }

  function accept_offer(app, run) {
    run('respond_to_offer', { accept: 1 }, __('Accept the offer of a place?'))
  }

  init()
})
