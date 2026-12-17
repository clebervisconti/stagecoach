"""Env-driven admin grant for Sign in with Apple.

`ADMIN_EMAILS` is a comma-separated list of account emails. When a Sign in
with Apple login resolves to an active account whose email is on that list,
and Apple reports the email as verified, the account's stored role becomes
`admin`. Authorization still reads the stored role (ADR-084); the list only
decides who is promoted at Apple sign-in.

`ADMIN_APPLE_SUBS` is an optional comma-separated list of Apple subject ids.
It covers "Hide My Email", where Apple returns a private-relay address
instead of the account email.

The grant only promotes. Removing an entry does not demote anyone; an admin
changes roles at /admin/users. A listed admin who has no account yet is created as
`admin` on the first verified Apple sign-in, without an invite. Every other
new Sign in with Apple account still needs an invite (ADR-093).

No address is hardcoded. Leave both variables unset to disable the grant.
"""

from __future__ import annotations

import os
from typing import Any

from app.roles import ROLE_ADMIN


def _normalize(email: str) -> str:
    return email.strip().lower()


def _csv(name: str) -> set[str]:
    return {part.strip() for part in (os.getenv(name) or "").split(",") if part.strip()}


def admin_emails() -> set[str]:
    return {_normalize(value) for value in _csv("ADMIN_EMAILS")}


def admin_apple_subs() -> set[str]:
    return _csv("ADMIN_APPLE_SUBS")


def grant_admin_if_listed(
    user: Any,
    claims: dict[str, Any],
    *,
    email_verified: bool,
    linked_by_email: bool,
) -> bool:
    """Promote `user` to admin when this Apple identity is on the env list.

    `linked_by_email` is True when this login matched the account by the
    verified Apple email (first link). Returns True when the role changed.
    The caller commits.
    """
    if (getattr(user, "role", None) or "") == ROLE_ADMIN:
        return False
    if getattr(user, "disabled_at", None) is not None or getattr(user, "deleted_at", None) is not None:
        return False

    sub = str(claims.get("sub") or "")
    if sub and sub in admin_apple_subs():
        user.role = ROLE_ADMIN
        return True

    listed = admin_emails()
    if not listed:
        return False
    stored = _normalize(str(getattr(user, "email", "") or ""))
    if stored not in listed:
        return False

    claim_email = _normalize(str(claims.get("email") or ""))
    if claim_email:
        # Apple asserted an address: it must be verified and be this account's.
        if not email_verified or claim_email != stored:
            return False
    else:
        # Later Apple logins can omit the email. Trust the stored address only
        # when the account is verified and already bound to this Apple subject.
        if linked_by_email or getattr(user, "email_verified_at", None) is None:
            return False
        if str(getattr(user, "apple_sub", "") or "") != sub:
            return False
    user.role = ROLE_ADMIN
    return True


def new_account_is_listed_admin(claims: dict[str, Any], *, email_verified: bool) -> bool:
    """True when a verified Apple identity with no account is an env-listed admin."""
    if not email_verified:
        return False
    email = _normalize(str(claims.get("email") or ""))
    if not email:
        return False
    sub = str(claims.get("sub") or "")
    if sub and sub in admin_apple_subs():
        return True
    return email in admin_emails()
