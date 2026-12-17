"""Registered users management (FR-USR-01 .. 05). Password hashes are never selected."""
import math

import pandas as pd
import streamlit as st

from config import ADMIN_PAGE_SIZE, DISEASES
from db import queries as q
from db.connection import DatabaseUnavailable
from utils.auth import require_role
from utils.helpers import fmt_dt
from utils.ui import db_error, page_header

admin = require_role("admin")
page_header("Registered users", "Search accounts, review activity, and activate, deactivate or remove users.")

if msg := st.session_state.pop("users_msg", None):
    st.success(msg)

f1, f2 = st.columns([2, 1])
search = f1.text_input("Search by name, username or email", placeholder="Type to search")
status = f2.selectbox("Status", ["all", "active", "inactive"], format_func=str.capitalize)

try:
    total = q.count_users(search.strip(), status)
except DatabaseUnavailable:
    db_error()
    st.stop()

if total == 0:
    st.info("No users match this search." if search or status != "all" else "No users have registered yet.")
    st.stop()

pages = max(1, math.ceil(total / ADMIN_PAGE_SIZE))
p1, p2 = st.columns([3, 1])
page = p2.number_input("Page", min_value=1, max_value=pages, value=1)
p1.caption(f"{total} user{'s' if total != 1 else ''}, page {page} of {pages}")
users = q.list_users(search.strip(), status, ADMIN_PAGE_SIZE, (page - 1) * ADMIN_PAGE_SIZE)

st.dataframe(pd.DataFrame([{
    "ID": u["user_id"], "Name": u["full_name"], "Username": u["username"], "Email": u["email"],
    "Registered": fmt_dt(u["created_at"], with_time=False), "Last sign-in": fmt_dt(u["last_login_at"]),
    "Status": u["status"].capitalize(), "Predictions": u["prediction_count"],
} for u in users]), hide_index=True, width="stretch", height=36 * (len(users) + 1) + 4)

st.subheader("Manage a user", anchor=False)
options = {u["user_id"]: f"{u['full_name']} (@{u['username']})" for u in users}
uid = st.selectbox("User on this page", list(options), format_func=options.get)
user = q.get_user(uid)
counts = q.disease_counts(uid)

left, right = st.columns([1.3, 1])
with left:
    with st.container(border=True):
        st.markdown(f"**{user['full_name']}** (@{user['username']})  \n"
                    f"Email: {user['email']}  \n"
                    f"Registered: {fmt_dt(user['created_at'])}  \n"
                    f"Last sign-in: {fmt_dt(user['last_login_at'])}  \n"
                    f"Gender: {user.get('gender') or 'Not provided'}  \n"
                    f"Status: **{user['status'].capitalize()}**")
        st.markdown("Predictions: " + ", ".join(
            f"{DISEASES[d]['label']} {counts.get(d, {}).get('total', 0)}" for d in DISEASES))

with right:
    with st.container(border=True):
        st.markdown("**Account actions**")
        if user["status"] == "active":
            if st.button("Deactivate account", icon=":material/block:"):
                q.set_user_status(uid, "inactive")
                q.log_action(admin["user_id"], "user_deactivated", f"user_id={uid}")
                st.session_state["users_msg"] = f"{user['full_name']} was deactivated and can no longer sign in."
                st.rerun()
        else:
            if st.button("Activate account", icon=":material/check_circle:", type="primary"):
                q.set_user_status(uid, "active")
                q.log_action(admin["user_id"], "user_activated", f"user_id={uid}")
                st.session_state["users_msg"] = f"{user['full_name']} was activated."
                st.rerun()
        st.divider()
        confirm = st.checkbox(f"I understand that removing @{user['username']} hides the account and blocks "
                              "sign-in. Prediction history is kept.", key=f"confirm_del_{uid}")
        if st.button("Remove user", icon=":material/person_remove:", disabled=not confirm):
            q.soft_delete_user(uid)
            q.log_action(admin["user_id"], "user_removed", f"user_id={uid}")
            st.session_state["users_msg"] = f"{user['full_name']} was removed."
            st.rerun()
