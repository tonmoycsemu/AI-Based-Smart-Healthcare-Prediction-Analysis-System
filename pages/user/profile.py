"""User profile and password change (FR-PRO-01 .. 03, FR-AUTH-12)."""
from datetime import date

import streamlit as st

from db import queries as q
from db.connection import DatabaseUnavailable
from utils.auth import change_password, require_role
from utils.helpers import age_from_dob, fmt_dt, today_local
from utils.ui import db_error, page_header
from utils.validation import validate_password, validate_profile

user = require_role("user")
page_header("My profile", "Your account and patient details. Username and registration date cannot be changed.")

left, right = st.columns([1.5, 1])

with left:
    with st.container(border=True):
        st.subheader("Personal details", anchor=False)
        errors = st.session_state.pop("profile_errors", {})
        with st.form("profile_form", border=False):
            full_name = st.text_input("Full name", value=user["full_name"], max_chars=100)
            if "full_name" in errors:
                st.caption(f":red[{errors['full_name']}]")
            email = st.text_input("Email", value=user["email"], max_chars=120)
            if "email" in errors:
                st.caption(f":red[{errors['email']}]")
            c1, c2 = st.columns(2)
            with c1:
                dob = st.date_input("Date of birth", value=user.get("date_of_birth"), min_value=date(1900, 1, 1),
                                    max_value=today_local(), format="DD/MM/YYYY")
                if "date_of_birth" in errors:
                    st.caption(f":red[{errors['date_of_birth']}]")
            with c2:
                genders = ["Female", "Male", "Other"]
                gender = st.selectbox("Gender", genders, placeholder="Choose",
                                      index=genders.index(user["gender"]) if user.get("gender") in genders else None)
            phone = st.text_input("Phone (optional)", value=user.get("phone") or "", max_chars=20)
            if "phone" in errors:
                st.caption(f":red[{errors['phone']}]")
            saved = st.form_submit_button("Save changes", type="primary")
        if saved:
            email = email.strip().lower()
            errs = validate_profile(full_name.strip(), email, dob, phone.strip())
            try:
                if "email" not in errs and q.email_exists(email, exclude_user_id=user["user_id"]):
                    errs["email"] = "Another account already uses this email."
                if errs:
                    st.session_state["profile_errors"] = errs
                    st.rerun()
                q.update_profile(user["user_id"], full_name.strip(), email, dob, gender, phone.strip())
                q.log_action(user["user_id"], "profile_updated", "")
            except DatabaseUnavailable:
                db_error()
            else:
                st.session_state["flash"] = "Profile saved."
                st.rerun()

with right:
    with st.container(border=True):
        st.subheader("Account", anchor=False)
        age = age_from_dob(user.get("date_of_birth"))
        st.markdown(f"**Username:** @{user['username']}  \n"
                    f"**Registered:** {fmt_dt(user['created_at'], with_time=False)}  \n"
                    f"**Last sign-in:** {fmt_dt(user.get('last_login_at'))}  \n"
                    f"**Age:** {age if age is not None else 'Not provided'}  \n"
                    f"**Patient ID:** {user['patient_id']}")

    with st.container(border=True):
        st.subheader("Change password", anchor=False)
        with st.form("password_form", clear_on_submit=True, border=False):
            current = st.text_input("Current password", type="password")
            new = st.text_input("New password", type="password", help="At least 8 characters with letters and digits.")
            confirm = st.text_input("Confirm new password", type="password")
            change = st.form_submit_button("Change password")
        if change:
            problem = validate_password(new) or (None if new == confirm else "The new passwords do not match.")
            if problem:
                st.error(problem)
            else:
                try:
                    error = change_password(user["user_id"], current, new)
                except DatabaseUnavailable:
                    db_error()
                else:
                    if error:
                        st.error(error)
                    else:
                        st.success("Password changed.")
