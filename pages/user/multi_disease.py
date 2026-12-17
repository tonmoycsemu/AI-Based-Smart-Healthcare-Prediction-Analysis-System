"""Multi-disease summary (FR-MUL-01 .. 03). The three outputs are never merged."""
import pandas as pd
import streamlit as st

from config import DISEASES
from db import queries as q
from db.connection import DatabaseUnavailable
from utils import charts
from utils.auth import require_role
from utils.helpers import fmt_dt, fmt_pct
from utils.ui import db_error, disclaimer, page_header, result_readout

user = require_role("user")
page_header("Multi-disease summary", "Your latest result from each model side by side, with a summary of "
            "earlier predictions.")
st.info("The three models are independent. Their results are not combined into an overall score or diagnosis.",
        icon=":material/call_split:")

try:
    latest = q.latest_per_disease(user["user_id"])
    rows = q.list_predictions(limit=None, user_id=user["user_id"])
except DatabaseUnavailable:
    db_error()
    st.stop()

links = {"diabetes": "pages/user/diabetes.py", "heart": "pages/user/heart.py", "parkinson": "pages/user/parkinsons.py"}
for disease in DISEASES:
    rec = latest.get(disease)
    if rec:
        result_readout(disease, rec["result_label"], rec["probability"], rec["model_name"], rec["model_version"],
                       rec["prediction_id"], fmt_dt(rec["created_at"]))
    else:
        with st.container(border=True):
            st.markdown(f"**{DISEASES[disease]['label']}**: No prediction yet.")
            st.page_link(links[disease], label=f"Open the {DISEASES[disease]['label'].lower()} form",
                         icon=":material/play_arrow:")

if rows:
    st.subheader("Earlier predictions", anchor=False)
    df = pd.DataFrame(rows)
    summary = []
    for disease in DISEASES:
        sub = df[df["disease"] == disease]
        if sub.empty:
            summary.append({"Disease": DISEASES[disease]["label"], "Predictions": 0, "Higher likelihood": 0,
                            "Average probability": "-", "First": "-", "Latest": "-"})
            continue
        summary.append({
            "Disease": DISEASES[disease]["label"], "Predictions": len(sub),
            "Higher likelihood": int(sub["result_label"].sum()),
            "Average probability": fmt_pct(sub["probability"].astype(float).mean()),
            "First": fmt_dt(sub["created_at"].min(), with_time=False),
            "Latest": fmt_dt(sub["created_at"].max(), with_time=False),
        })
    st.dataframe(pd.DataFrame(summary), hide_index=True, width="stretch")
    st.plotly_chart(charts.probability_history(rows), width="stretch")

disclaimer(full=True)
