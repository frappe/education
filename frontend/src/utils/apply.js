import dayjs from 'dayjs'

export const ADMISSIONS_API = 'education.api.admissions'
export const AUTH_API = 'education.api.applicant_auth'

export const STATUS_THEMES = {
  Draft: 'gray',
  Applied: 'amber',
  'Under Review': 'amber',
  Interview: 'violet',
  Waitlisted: 'blue',
  Offered: 'green',
  Approved: 'green',
  Admitted: 'green',
  Rejected: 'red',
  Declined: 'red',
  Withdrawn: 'gray',
}

export const DOCUMENT_THEMES = {
  Pending: 'gray',
  Submitted: 'blue',
  Verified: 'green',
  Rejected: 'red',
}

// Statuses after which the applicant can no longer withdraw
export const FINAL_STATUSES = ['Admitted', 'Rejected', 'Declined', 'Withdrawn']

export function formatDate(value) {
  return value ? dayjs(value).format('D MMM YYYY') : ''
}

export function formatDateTime(value) {
  return value ? dayjs(value).format('D MMM YYYY, h:mm A') : ''
}
