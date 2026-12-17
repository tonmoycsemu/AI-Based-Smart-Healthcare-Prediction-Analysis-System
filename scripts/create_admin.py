"""Create an administrator account (A-2: admins are never created by public registration).

Usage (from the project root):
    python scripts/create_admin.py
"""
from __future__ import annotations

import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bcrypt  # noqa: E402

from db import queries as q  # noqa: E402
from utils.validation import validate_registration  # noqa: E402


def main() -> None:
    print("Create an administrator account\n")
    full_name = input("Full name: ").strip()
    username = input("Username: ").strip()
    email = input("Email: ").strip().lower()
    password = getpass.getpass("Password: ")
    confirm = getpass.getpass("Confirm password: ")
    errors = validate_registration(full_name, username, email, password, confirm)
    if not errors and q.username_exists(username):
        errors["username"] = "username already exists"
    if not errors and q.email_exists(email):
        errors["email"] = "email already exists"
    if errors:
        for field, msg in errors.items():
            print(f"  {field}: {msg}")
        sys.exit(1)
    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt(12)).decode()
    user_id = q.create_user(full_name, username, email, pw_hash, role="admin")
    q.log_action(user_id, "admin_created", "scripts/create_admin.py")
    print(f"\nAdministrator '{username}' created (user_id {user_id}). Sign in on the 'Administrator sign in' page.")


if __name__ == "__main__":
    main()
