"""Registration page (UC-01, FR-AUTH-01 .. 03)."""
from datetime import date

import streamlit as st

from db import queries as q
from db.connection import DatabaseUnavailable
from utils.auth import hash_password
from utils.helpers import today_local
from utils.ui import db_error, disclaimer, page_header
from utils.validation import validate_registration

page_header("Create an account",
            "Your account also holds your patient profile, so your predictions and reports stay together.")

errors: dict = st.session_state.get("reg_errors", {})


def field_error(key: str) -> None:
    if key in errors:
        st.caption(f":red[{errors[key]}]")


left, right = st.columns([1.3, 1])
with left:
    with st.container(border=True):
        with st.form("register_form", border=False):
            full_name = st.text_input("Full name", key="reg_full_name", max_chars=100)
            field_error("full_name")
            c1, c2 = st.columns(2)
            with c1:
                username = st.text_input("Username", key="reg_username", max_chars=30,
                                         help="3-30 letters, digits or underscores. It cannot be changed later.")
                field_error("username")
            with c2:
                email = st.text_input("Email", key="reg_email", max_chars=120)
                field_error("email")
            c3, c4 = st.columns(2)
            with c3:
                password = st.text_input("Password", type="password", key="reg_password",
                                         help="At least 8 characters with letters and digits.")
                field_error("password")
            with c4:
                confirm = st.text_input("Confirm password", type="password", key="reg_confirm")
                field_error("confirm")
            st.markdown("**Optional details** (used in reports and to pre-fill forms)")
            c5, c6 = st.columns(2)
            with c5:
                dob = st.date_input("Date of birth", value=None, min_value=date(1900, 1, 1),
                                    max_value=today_local(), key="reg_dob", format="DD/MM/YYYY")
                field_error("date_of_birth")
            with c6:
                gender = st.selectbox("Gender", ["Female", "Male", "Other"], index=None,
                                      placeholder="Choose", key="reg_gender")
            submitted = st.form_submit_button("Create account", type="primary", width="stretch")

        if submitted:
            username = (username or "").strip()
            email = (email or "").strip().lower()
            errs = validate_registration(full_name.strip(), username, email, password, confirm, dob)
            try:
                if "username" not in errs and q.username_exists(username):
                    errs["username"] = "This username is already taken. Choose another."
                if "email" not in errs and q.email_exists(email):
                    errs["email"] = "An account with this email already exists. Sign in instead."
                if errs:
                    st.session_state["reg_errors"] = errs
                    st.rerun()
                user_id = q.create_user(full_name.strip(), username, email, hash_password(password), dob, gender)
                q.log_action(user_id, "register", username)
            except DatabaseUnavailable:
                db_error()
            else:
                st.session_state.pop("reg_errors", None)
                for k in ("reg_password", "reg_confirm"):
                    st.session_state.pop(k, None)
                st.session_state["flash"] = "Account created. Sign in with your new username or email."
                st.switch_page("pages/public/login.py")
        elif errors:
            st.error("Some details need attention. Fix the fields marked in red and try again.")

with right:
    st.subheader("What you can do", anchor=False)
    st.markdown(
        "- Run the diabetes, heart disease and Parkinson's models with your own values\n"
        "- See which inputs the model relies on most\n"
        "- Keep a history of every prediction, filter it and export it as CSV\n"
        "- Download a PDF report for any prediction")
    st.markdown("Passwords are stored only as salted bcrypt hashes. Use demonstration or consented data only.")
    st.page_link("pages/public/login.py", label="Already have an account? Sign in", icon=":material/login:")
