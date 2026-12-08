# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

"""Email sign-in for applicants: a one-time code proves the applicant owns the address.

The code never signs in desk users or users with roles other than applicant or student;
they must use the normal login.
"""

import hmac
import secrets
import time
from hashlib import sha256

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import validate_email_address
from frappe.utils.password import get_encryption_key

from education.education.admissions_setup import add_applicant_role

APPLICANT_ROLE = "Admissions Applicant"
# Roles a user may hold and still sign in with a code
CODE_LOGIN_ROLES = {APPLICANT_ROLE, "Student", "Guest", "All"}
CODE_TTL_SECONDS = 10 * 60
MAX_ATTEMPTS = 5


# nosemgrep: frappe-semgrep-rules.rules.security.guest-whitelisted-method
@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
@rate_limit(key="email", limit=5, seconds=60 * 60, ip_based=False)
def send_verification_code(email: str, first_name: str, last_name: str | None = None):
	email = normalize_email(email)
	if not (first_name or "").strip():
		frappe.throw(_("First Name is required."))

	code = f"{secrets.randbelow(10**6):06d}"
	frappe.cache.set_value(
		cache_key(email),
		{
			"hash": hash_code(email, code),
			"attempts": 0,
			"expires_at": time.time() + CODE_TTL_SECONDS,
			"first_name": first_name.strip()[:140],
			"last_name": (last_name or "").strip()[:140],
		},
		expires_in_sec=CODE_TTL_SECONDS,
	)
	frappe.sendmail(
		recipients=[email],
		subject=_("Your verification code"),
		message=_("Use this code to continue your application: <b>{0}</b>. It expires in 10 minutes.").format(
			code
		),
	)
	# same answer whether or not an account exists
	return {"sent": True}


# nosemgrep: frappe-semgrep-rules.rules.security.guest-whitelisted-method
@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)
@rate_limit(key="email", limit=10, seconds=60 * 60, ip_based=False)
def verify_code(email: str, code: str):
	email = normalize_email(email)
	pending = frappe.cache.get_value(cache_key(email))
	if not pending or pending["attempts"] >= MAX_ATTEMPTS or pending["expires_at"] < time.time():
		frappe.throw(_("The code expired. Ask for a new code."))

	if not hmac.compare_digest(pending["hash"], hash_code(email, (code or "").strip())):
		pending["attempts"] += 1
		remaining = max(int(pending["expires_at"] - time.time()), 1)
		frappe.cache.set_value(cache_key(email), pending, expires_in_sec=remaining)
		frappe.throw(_("The code is not correct."))

	frappe.cache.delete_value(cache_key(email))
	user = get_or_create_applicant_user(email, pending["first_name"], pending["last_name"])
	if not user:
		return {"login_required": True}

	frappe.local.login_manager.login_as(user)
	return {"user": user}


def get_or_create_applicant_user(email, first_name, last_name):
	"""Return the user to sign in, or None when the account must use the normal login."""
	if not frappe.db.exists("User", email):
		return create_applicant_user(email, first_name, last_name)

	user = frappe.get_doc("User", email)
	roles = set(frappe.get_roles(user.name))
	if user.user_type != "Website User" or not user.enabled or not roles <= CODE_LOGIN_ROLES:
		return None
	add_applicant_role(user.name)
	return user.name


def create_applicant_user(email, first_name, last_name):
	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": email,
			"first_name": first_name,
			"last_name": last_name,
			"user_type": "Website User",
			"send_welcome_email": 0,
			"roles": [{"role": APPLICANT_ROLE}],
		}
	)
	user.insert(ignore_permissions=True)
	return user.name


def normalize_email(email):
	email = (email or "").strip().lower()
	if not validate_email_address(email):
		frappe.throw(_("Enter a valid email address."))
	return email


def cache_key(email):
	return f"education:applicant_code:{email}"


def hash_code(email, code):
	return hmac.new(get_encryption_key().encode(), f"{email}:{code}".encode(), sha256).hexdigest()
