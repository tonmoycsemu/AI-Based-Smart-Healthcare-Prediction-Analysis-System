"""Prediction records monitoring and CSV export (FR-PRM-02 .. 05)."""
import math

import streamlit as st

from config import ADMIN_PAGE_SIZE, DISEASES
from db import queries as q
from db.connection import DatabaseUnavailable
from utils.auth import require_role
from utils.helpers import fmt_dt, fmt_pct, today_local
from utils.records import export_frame, prediction_detail, predictions_frame
from utils.ui import db_error, page_header

admin = require_role("admin")
page_header("Prediction records", "Every prediction stored in the system. Filter, open a record, or export to CSV.")

f1, f2, f3 = st.columns(3)
disease_label = f1.selectbox("Disease", ["All diseases"] + [d["label"] for d in DISEASES.values()])
result_label = f2.selectbox("Result", ["All results", "Higher likelihood", "Lower likelihood"])
user_search = f3.text_input("User name or username", placeholder="Any user")
f4, f5, f6 = st.columns(3)
date_from = f4.date_input("From", value=None, max_value=today_local(), format="DD/MM/YYYY")
date_to = f5.date_input("To", value=None, max_value=today_local(), format="DD/MM/YYYY")
sort = f6.selectbox("Sort by", list(q.SORTS.keys()))

if date_from and date_to and date_from > date_to:
    st.error("The 'From' date must be on or before the 'To' date.")
    st.stop()

disease = next((k for k, v in DISEASES.items() if v["label"] == disease_label), None)
result = {"Higher likelihood": 1, "Lower likelihood": 0}.get(result_label)
filters = dict(disease=disease, result=result, date_from=date_from, date_to=date_to, user_search=user_search.strip())

try:
    total = q.count_predictions(**filters)
except DatabaseUnavailable:
    db_error()
    st.stop()

if total == 0:
    st.info("No prediction records match these filters.")
    st.stop()

pages = max(1, math.ceil(total / ADMIN_PAGE_SIZE))
p1, p2 = st.columns([3, 1])
page = p2.number_input("Page", min_value=1, max_value=pages, value=1)
p1.caption(f"{total} record{'s' if total != 1 else ''}, page {page} of {pages}")
rows = q.list_predictions(limit=ADMIN_PAGE_SIZE, offset=(page - 1) * ADMIN_PAGE_SIZE, sort=sort, **filters)
st.dataframe(predictions_frame(rows, with_user=True), hide_index=True, width="stretch", height=36 * (len(rows) + 1) + 4)

st.markdown("**Export to CSV**")
e = st.columns(4)
all_rows = q.list_predictions(limit=None, sort=sort, **filters)
stamp = f"{today_local():%Y-%m-%d}"
e[0].download_button("Filtered records", export_frame(all_rows, with_user=True).to_csv(index=False).encode("utf-8"),
                     file_name=f"predictions_filtered_{stamp}.csv", mime="text/csv", icon=":material/download:",
                     type="primary", on_click="ignore")
for col, d in zip(e[1:], DISEASES):
    sub = [r for r in all_rows if r["disease"] == d]
    col.download_button(f"{DISEASES[d]['label']} only", export_frame(sub, with_user=True).to_csv(index=False)
                        .encode("utf-8"), file_name=f"predictions_{d}_{stamp}.csv", mime="text/csv",
                        disabled=not sub, key=f"exp_{d}", icon=":material/download:", on_click="ignore")

st.subheader("Open a record", anchor=False)
options = {r["prediction_id"]: f"#{r['prediction_id']}  {r['full_name']}, {DISEASES[r['disease']]['label']}, "
                               f"{fmt_pct(r['probability'])}, {fmt_dt(r['created_at'])}" for r in rows}
rid = st.selectbox("Record on this page", list(options), format_func=options.get)
record = q.get_prediction(rid)
if record:
    prediction_detail(record, key_prefix="admin_pred", show_owner=True)
