"""Audit log of sign-ins and administrator actions."""
import math

import pandas as pd
import streamlit as st

from db import queries as q
from db.connection import DatabaseUnavailable
from utils.auth import require_role
from utils.helpers import fmt_dt
from utils.ui import db_error, page_header

admin = require_role("admin")
page_header("Audit log", "Sign-ins, failed attempts, lockouts, registrations and administrator actions.")

PAGE = 25
try:
    actions = q.audit_actions()
    action = st.selectbox("Action", ["All actions"] + actions)
    action = "" if action == "All actions" else action
    total = q.count_audit(action)
except DatabaseUnavailable:
    db_error()
    st.stop()

if total == 0:
    st.info("No audit entries yet.")
    st.stop()
pages = max(1, math.ceil(total / PAGE))
p1, p2 = st.columns([3, 1])
page = p2.number_input("Page", min_value=1, max_value=pages, value=1)
p1.caption(f"{total} entr{'ies' if total != 1 else 'y'}, page {page} of {pages}")
rows = q.list_audit(action, PAGE, (page - 1) * PAGE)
st.dataframe(pd.DataFrame([{
    "Time": fmt_dt(r["created_at"]), "Action": r["action"].replace("_", " "),
    "Account": f"@{r['username']}" if r["username"] else "-", "Role": r["role"] or "-", "Details": r["details"] or "",
} for r in rows]), hide_index=True, width="stretch")
