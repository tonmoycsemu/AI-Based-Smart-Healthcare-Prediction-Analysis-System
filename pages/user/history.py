"""Prediction history (FR-HIS-01 .. 06). Users only ever see their own rows."""
import math

import streamlit as st

from config import DISEASES, HISTORY_PAGE_SIZE
from db import queries as q
from db.connection import DatabaseUnavailable
from utils.auth import require_role
from utils.helpers import fmt_dt, fmt_pct, today_local
from utils.records import export_frame, prediction_detail, predictions_frame
from utils.ui import db_error, page_header

user = require_role("user")
page_header("Prediction history", "Every prediction you have run, newest first. Open a record to see all inputs "
            "and download its PDF report.")

f1, f2, f3, f4 = st.columns([1.2, 1, 1, 1.2])
disease_label = f1.selectbox("Disease", ["All diseases"] + [d["label"] for d in DISEASES.values()])
date_from = f2.date_input("From", value=None, max_value=today_local(), format="DD/MM/YYYY")
date_to = f3.date_input("To", value=None, max_value=today_local(), format="DD/MM/YYYY")
sort = f4.selectbox("Sort by", list(q.SORTS.keys()))
disease = next((k for k, v in DISEASES.items() if v["label"] == disease_label), None)

if date_from and date_to and date_from > date_to:
    st.error("The 'From' date must be on or before the 'To' date.")
    st.stop()

filters = dict(user_id=user["user_id"], disease=disease, date_from=date_from, date_to=date_to)
try:
    total = q.count_predictions(**filters)
except DatabaseUnavailable:
    db_error()
    st.stop()

if total == 0:
    st.info("No predictions match these filters. Run a prediction from the sidebar, or widen the filters.")
    st.stop()

pages = max(1, math.ceil(total / HISTORY_PAGE_SIZE))
p1, p2 = st.columns([3, 1])
page = p2.number_input("Page", min_value=1, max_value=pages, value=1, step=1)
p1.caption(f"{total} record{'s' if total != 1 else ''}, page {page} of {pages}")
rows = q.list_predictions(limit=HISTORY_PAGE_SIZE, offset=(page - 1) * HISTORY_PAGE_SIZE, sort=sort, **filters)

st.dataframe(predictions_frame(rows), hide_index=True, width="stretch", height=36 * (len(rows) + 1) + 4)

e1, e2 = st.columns([1, 3])
with e1:
    all_rows = q.list_predictions(limit=None, sort=sort, **filters)
    st.download_button("Export filtered history (CSV)", export_frame(all_rows).to_csv(index=False).encode("utf-8"),
                       file_name=f"my_predictions_{today_local():%Y-%m-%d}.csv", mime="text/csv",
                       icon=":material/download:", on_click="ignore")

st.subheader("Open a record", anchor=False)
options = {r["prediction_id"]: f"#{r['prediction_id']}  {DISEASES[r['disease']]['label']}, "
                               f"{fmt_pct(r['probability'])}, {fmt_dt(r['created_at'])}" for r in rows}
selected = st.selectbox("Record on this page", list(options.keys()), format_func=options.get)
if selected:
    record = q.get_prediction(selected, owner_user_id=user["user_id"])  # FR-HIS-03 ownership check
    if record is None:
        st.error("This record is not available.")
    else:
        prediction_detail(record, key_prefix="hist")
