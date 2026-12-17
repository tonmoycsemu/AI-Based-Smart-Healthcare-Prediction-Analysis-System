"""Database and security tests (SRS section 5). Skipped automatically when MySQL is not running.

They create users whose username starts with 'test_' and remove them afterwards.
"""
import uuid
from datetime import timedelta

import pytest

from db import queries as q
from db.connection import check_connection, execute, fetch_one
from utils.auth import authenticate, hash_password, verify_password
from utils.helpers import now_local

pytestmark = pytest.mark.skipif(not check_connection()[0], reason="MySQL/MariaDB is not running")


@pytest.fixture()
def user():
    name = f"test_{uuid.uuid4().hex[:8]}"
    uid = q.create_user("Test User", name, f"{name}@example.com", hash_password("secret123"))
    yield q.get_user(uid)
    execute("DELETE FROM users WHERE user_id=%s", (uid,))


def test_password_is_hashed(user):
    stored = fetch_one("SELECT password_hash FROM users WHERE user_id=%s", (user["user_id"],))["password_hash"]
    assert stored.startswith("$2b$") and "secret123" not in stored
    assert verify_password("secret123", stored)


def test_public_user_record_has_no_hash(user):
    assert "password_hash" not in q.get_user(user["user_id"])
    assert all("password_hash" not in u for u in q.list_users())


def test_login_with_username_or_email(user):
    assert authenticate(user["username"], "secret123", "user")[0] is not None
    assert authenticate(user["email"], "secret123", "user")[0] is not None


def test_generic_error_and_role_separation(user):
    _, err1 = authenticate(user["username"], "wrong-password1", "user")
    _, err2 = authenticate("no_such_user_xyz", "whatever123", "user")
    _, err3 = authenticate(user["username"], "secret123", "admin")
    assert err1 == err2 == err3 == "Invalid username/email or password."


def test_lockout_after_five_failures(user):
    for _ in range(5):
        authenticate(user["username"], "wrong-password1", "user")
    ok, err = authenticate(user["username"], "secret123", "user")
    assert ok is None and "locked" in err
    execute("UPDATE users SET locked_until=%s WHERE user_id=%s",
            (now_local() - timedelta(minutes=1), user["user_id"]))
    assert authenticate(user["username"], "secret123", "user")[0] is not None


def test_deactivated_user_cannot_login(user):
    q.set_user_status(user["user_id"], "inactive")
    ok, err = authenticate(user["username"], "secret123", "user")
    assert ok is None and "deactivated" in err


def test_user_sees_only_own_predictions(user):
    other = f"test_{uuid.uuid4().hex[:8]}"
    oid = q.create_user("Other", other, f"{other}@example.com", hash_password("secret123"))
    try:
        o = q.get_user(oid)
        pid = q.insert_prediction(oid, o["patient_id"], "diabetes", {"Glucose": 120.0}, 0, 0.2, "RF", "v1")
        assert q.get_prediction(pid, owner_user_id=oid) is not None
        assert q.get_prediction(pid, owner_user_id=user["user_id"]) is None
        assert q.count_predictions(user_id=user["user_id"]) == 0
    finally:
        execute("DELETE FROM users WHERE user_id=%s", (oid,))


def test_injection_strings_are_harmless():
    before = fetch_one("SELECT COUNT(*) AS n FROM users")["n"]
    assert q.get_auth_record("' OR '1'='1") is None
    assert q.list_users(search="%' OR 1=1; DROP TABLE users; --") == []
    assert fetch_one("SELECT COUNT(*) AS n FROM users")["n"] == before
