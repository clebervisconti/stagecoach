"""Env-driven admin grant on Sign in with Apple (ADMIN_EMAILS / ADMIN_APPLE_SUBS)."""

import os
from datetime import datetime

import pytest
from fastapi import HTTPException

os.environ.setdefault("DATABASE_URL", "postgresql://stagecoach@127.0.0.1/stagecoach_test")

from app.admin_allowlist import admin_emails, grant_admin_if_listed, new_account_is_listed_admin
from app.identity_service import apply_apple_identity, issue_invite
from app.auth import jwt as jwt_mod
from app.models.user import User
from tests.memory_db import MemoryDB
from tests.test_access_control import _user

LISTED = "owner@example.com"




@pytest.fixture(autouse=True)
def _secret(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(jwt_mod, "AUTH_SECRET", "a" * 32)


def _row(db: MemoryDB, email: str) -> User:
    row = db.query(User).filter(User.email == email).first()
    assert row is not None
    return row


def test_unset_lists_change_nothing(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ADMIN_EMAILS", raising=False)
    monkeypatch.delenv("ADMIN_APPLE_SUBS", raising=False)
    assert admin_emails() == set()
    db = MemoryDB()
    _user(db, LISTED)
    body = apply_apple_identity(db, {"sub": "s-1", "email": LISTED, "email_verified": True})
    assert body["role"] == "member"


def test_listed_verified_email_is_promoted_on_link_and_later_logins(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ADMIN_EMAILS", f" other@example.com , {LISTED.upper()} ")
    db = MemoryDB()
    _user(db, LISTED, role="member")
    body = apply_apple_identity(db, {"sub": "s-1", "email": LISTED, "email_verified": "true"})
    assert body["role"] == "admin"
    assert _row(db, LISTED).role == "admin"
    # Demoted by an admin later? The list grants again on the next Apple login,
    # even when Apple omits the email, because the subject is already bound.
    _row(db, LISTED).role = "member"
    again = apply_apple_identity(db, {"sub": "s-1"})
    assert again["role"] == "admin"


def test_unlisted_email_is_not_promoted(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ADMIN_EMAILS", LISTED)
    db = MemoryDB()
    _user(db, "someone@example.com")
    body = apply_apple_identity(db, {"sub": "s-2", "email": "someone@example.com", "email_verified": True})
    assert body["role"] == "member"


def test_unverified_apple_email_does_not_grant_or_link(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ADMIN_EMAILS", LISTED)
    db = MemoryDB()
    _user(db, LISTED)
    with pytest.raises(HTTPException):
        apply_apple_identity(db, {"sub": "s-3", "email": LISTED, "email_verified": False})
    assert _row(db, LISTED).role == "member"
    assert _row(db, LISTED).apple_sub is None


def test_listed_admin_without_account_is_created_without_invite(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ADMIN_EMAILS", LISTED)
    db = MemoryDB()
    body = apply_apple_identity(db, {"sub": "s-4", "email": LISTED, "email_verified": True})
    assert body["role"] == "admin"
    row = _row(db, LISTED)
    assert row.apple_sub == "s-4"
    assert row.email_verified_at is not None


def test_unlisted_new_account_still_needs_invite(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ADMIN_EMAILS", LISTED)
    db = MemoryDB()
    with pytest.raises(HTTPException) as refused:
        apply_apple_identity(db, {"sub": "s-5", "email": "new@example.com", "email_verified": True})
    assert refused.value.status_code == 403
    admin = _user(db, "admin@example.com", role="admin")
    invite = issue_invite(db, admin)
    created = apply_apple_identity(
        db, {"sub": "s-5", "email": "new@example.com", "email_verified": True}, invite=invite
    )
    assert created["role"] == "member"


def test_listed_sub_covers_private_relay(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ADMIN_EMAILS", raising=False)
    monkeypatch.setenv("ADMIN_APPLE_SUBS", "relay-sub")
    relay = "abc@privaterelay.appleid.com"
    db = MemoryDB()
    body = apply_apple_identity(
        db, {"sub": "relay-sub", "email": relay, "email_verified": True, "private_relay": True}
    )
    assert body["role"] == "admin"


def test_disabled_listed_account_is_refused(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ADMIN_EMAILS", LISTED)
    db = MemoryDB()
    _user(db, LISTED, apple_sub="s-6", disabled_at=datetime.utcnow())
    with pytest.raises(HTTPException):
        apply_apple_identity(db, {"sub": "s-6", "email": LISTED, "email_verified": True})
    assert _row(db, LISTED).role == "member"


def test_claim_email_for_another_address_does_not_grant():
    class U:
        role = "member"
        email = LISTED
        email_verified_at = datetime.utcnow()
        apple_sub = "s-7"
        disabled_at = None
        deleted_at = None

    os.environ["ADMIN_EMAILS"] = LISTED
    try:
        assert not grant_admin_if_listed(
            U(), {"sub": "s-7", "email": "other@example.com"}, email_verified=True, linked_by_email=False
        )
        assert not new_account_is_listed_admin({"sub": "x", "email": LISTED}, email_verified=False)
    finally:
        del os.environ["ADMIN_EMAILS"]
