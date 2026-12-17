"""Administrator's own account and password change (FR-AUTH-12)."""
import streamlit as st

from config import ADMIN_SESSION_TIMEOUT_MIN
from db.connection import DatabaseUnavailable
from utils.auth import change_password, require_role
from utils.helpers import fmt_dt
from utils.ui import db_error, page_header
from utils.validation import validate_password

admin = require_role("admin")
page_header("My account", "Administrator account details and password.")

left, right = st.columns(2)
with left:
    with st.container(border=True):
        st.markdown(f"**{admin['full_name']}** (@{admin['username']})  \n"
                    f"Email: {admin['email']}  \n"
                    f"Created: {fmt_dt(admin['created_at'])}  \n"
                    f"Last sign-in: {fmt_dt(admin['last_login_at'])}  \n"
                    f"Session timeout: {ADMIN_SESSION_TIMEOUT_MIN} minutes of inactivity")
    st.caption("If you are still using the default seeded password, change it now.")
with right:
    with st.container(border=True):
        st.subheader("Change password", anchor=False)
        with st.form("admin_pw", clear_on_submit=True, border=False):
            current = st.text_input("Current password", type="password")
            new = st.text_input("New password", type="password", help="At least 8 characters with letters and digits.")
            confirm = st.text_input("Confirm new password", type="password")
            submitted = st.form_submit_button("Change password", type="primary")
        if submitted:
            problem = validate_password(new) or (None if new == confirm else "The new passwords do not match.")
            if problem:
                st.error(problem)
            else:
                try:
                    error = change_password(admin["user_id"], current, new)
                except DatabaseUnavailable:
                    db_error()
                else:
                    if error:
                        st.error(error)
                    else:
                        st.success("Password changed.")
