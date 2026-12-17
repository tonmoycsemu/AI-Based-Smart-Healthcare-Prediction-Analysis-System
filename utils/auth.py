"""Authentication, session management and role checks (FR-AUTH, FR-ADM-01/02)."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

import bcrypt
import streamlit as st

from config import (
    ADMIN_SESSION_TIMEOUT_MIN, LOCKOUT_MINUTES, MAX_FAILED_LOGINS, USER_SESSION_TIMEOUT_MIN,
)
from db import queries as q
from utils.helpers import now_local

logger = logging.getLogger("healthcare.auth")

GENERIC_LOGIN_ERROR = "Invalid username/email or password."


def hash_password(password: str) -> str:
    """Salted bcrypt hash (FR-AUTH-03)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def authenticate(identifier: str, password: str, portal: str) -> tuple[dict | None, str | None]:
    """Check credentials for the 'user' or 'admin' portal.

    Returns ``(user, None)`` on success or ``(None, message)`` on failure. The message
    never reveals which part of the credentials was wrong (FR-AUTH-05).
    """
    identifier = (identifier or "").strip()
    if not identifier or not password:
        return None, "Enter your username or email and your password."
    rec = q.get_auth_record(identifier)
    if not rec or rec["is_deleted"] or rec["role"] != portal:
        q.log_action(None, "login_failed", f"{portal} portal: {identifier[:40]}")
        return None, GENERIC_LOGIN_ERROR

    now = now_local()
    if rec["locked_until"] and rec["locked_until"] > now:
        minutes = max(1, int((rec["locked_until"] - now).total_seconds() // 60) + 1)
        return None, (f"Too many failed attempts. This account is locked for about {minutes} more "
                      f"minute{'s' if minutes > 1 else ''}. Try again later.")

    if not verify_password(password, rec["password_hash"]):
        attempts = (rec["failed_attempts"] or 0) + 1
        locked_until = None
        if attempts >= MAX_FAILED_LOGINS:  # FR-AUTH-10
            locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            attempts = 0
            q.log_action(rec["user_id"], "account_locked", f"{MAX_FAILED_LOGINS} failed attempts")
        q.record_failed_login(rec["user_id"], attempts, locked_until)
        q.log_action(rec["user_id"], "login_failed", f"{portal} portal")
        if locked_until:
            return None, (f"Too many failed attempts. This account is locked for {LOCKOUT_MINUTES} minutes.")
        return None, GENERIC_LOGIN_ERROR

    if rec["status"] != "active":  # FR-AUTH-08
        return None, "This account has been deactivated. Contact the administrator to reactivate it."

    q.record_successful_login(rec["user_id"])
    q.log_action(rec["user_id"], "login", f"{portal} portal")
    return q.get_user(rec["user_id"]), None


def start_session(user: dict) -> None:
    """Create the session after a successful login (FR-AUTH-06)."""
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.session_state["auth"] = {
        "user_id": user["user_id"],
        "username": user["username"],
        "full_name": user["full_name"],
        "role": user["role"],
        "patient_id": user.get("patient_id"),
        "login_at": now_local(),
    }
    st.session_state["last_activity"] = now_local()


def logout(message: str | None = None) -> None:
    """End the session and clear all session state (FR-AUTH-07)."""
    auth = st.session_state.get("auth")
    if auth:
        q.log_action(auth["user_id"], "logout", message or "")
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    if message:
        st.session_state["flash"] = message


def current_user() -> dict | None:
    return st.session_state.get("auth")


def is_logged_in() -> bool:
    return current_user() is not None


def check_timeout() -> None:
    """Log out after inactivity: 30 min for users, 15 min for admins (FR-AUTH-11)."""
    auth = current_user()
    if not auth:
        return
    limit = ADMIN_SESSION_TIMEOUT_MIN if auth["role"] == "admin" else USER_SESSION_TIMEOUT_MIN
    last: datetime = st.session_state.get("last_activity", now_local())
    if now_local() - last > timedelta(minutes=limit):
        logout(f"You were signed out after {limit} minutes of inactivity. Please sign in again.")
        return
    st.session_state["last_activity"] = now_local()


def require_role(role: str) -> dict:
    """Server-side role check run at the top of every protected page (FR-ADM-02, NFR-SEC-03).

    The role and status are re-read from the database, so editing session values
    cannot grant access.
    """
    auth = current_user()
    if not auth:
        st.error("Please sign in to view this page.")
        st.stop()
    fresh = q.get_user(auth["user_id"])
    if not fresh or fresh["is_deleted"] or fresh["status"] != "active":
        logout("Your account is no longer active.")
        st.rerun()
    if fresh["role"] != role:
        q.log_action(auth["user_id"], "access_denied", f"needed role {role}")
        st.error("You do not have permission to view this page.")
        st.stop()
    auth["full_name"] = fresh["full_name"]
    auth["patient_id"] = fresh.get("patient_id")
    return {**auth, **fresh}


def change_password(user_id: int, current: str, new: str) -> str | None:
    """FR-AUTH-12. Returns an error message or None on success."""
    stored = q.get_password_hash(user_id)
    if not stored or not verify_password(current, stored):
        return "The current password is not correct."
    q.update_password(user_id, hash_password(new))
    q.log_action(user_id, "password_changed", "")
    return None
