"""Separate administrator sign-in (FR-ADM-01). Admin accounts cannot be created by registration."""
import streamlit as st

from config import ADMIN_SESSION_TIMEOUT_MIN
from db.connection import DatabaseUnavailable
from utils.auth import authenticate, start_session
from utils.ui import db_error, page_header

page_header("Administrator sign in",
            "For the project owner and instructors who monitor users, predictions, datasets and model quality.")

col, _ = st.columns([1, 1])
with col:
    with st.container(border=True):
        with st.form("admin_login_form", border=False):
            identifier = st.text_input("Admin username or email", autocomplete="username")
            password = st.text_input("Password", type="password", autocomplete="current-password")
            submitted = st.form_submit_button("Sign in as administrator", type="primary", width="stretch")
        if submitted:
            try:
                user, error = authenticate(identifier, password, portal="admin")
            except DatabaseUnavailable:
                db_error()
            else:
                if error:
                    st.error(error)
                else:
                    start_session(user)
                    st.rerun()
    st.caption(f"Administrator sessions end after {ADMIN_SESSION_TIMEOUT_MIN} minutes of inactivity. "
               "Administrator accounts are created with db/schema.sql or scripts/create_admin.py.")
    st.page_link("pages/public/login.py", label="Back to user sign in", icon=":material/arrow_back:")
