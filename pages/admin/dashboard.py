"""Administrator dashboard (FR-ADM-03, FR-ADM-04)."""
import pandas as pd
import plotly.express as px
import streamlit as st

from config import DISEASES
from db import queries as q
from db.connection import DatabaseUnavailable
from utils import charts
from utils.auth import require_role
from utils.ml_service import models_status
from utils.records import predictions_frame
from utils.ui import db_error, page_header

admin = require_role("admin")
page_header("Admin dashboard", "System activity across all users, predictions and models.")

try:
    o = q.overview_counts()
    counts = q.disease_counts()
    trend = q.monthly_trend(months=12)
    regs = q.registrations_by_month(12)
    recent = q.list_predictions(limit=8)
except DatabaseUnavailable:
    db_error()
    st.stop()

k = st.columns(5)
for col, (label, value, hint) in zip(k, [
    ("Registered users", o["total_users"], None),
    ("Active users", o["active_users"], f"{o['total_users'] - o['active_users']} inactive"),
    ("Patient records", o["total_patients"], None),
    ("Total predictions", o["total_predictions"], None),
    ("Last 30 days", o["predictions_30d"], "predictions"),
]):
    with col:
        with st.container(border=True):
            st.metric(label, value, help=hint)

k2 = st.columns(3)
for col, disease in zip(k2, DISEASES):
    c = counts.get(disease, {"total": 0, "positives": 0})
    with col:
        with st.container(border=True):
            st.metric(f"{DISEASES[disease]['label']} predictions", c["total"],
                      help="Number of predictions made with this model")
            st.caption(f"{c['positives']} indicated higher likelihood")

status = models_status()
missing = [DISEASES[d]["label"] for d, ok in status.items() if not ok]
if missing:
    st.error(f"Model files missing for: {', '.join(missing)}. Run `python ml/train_models.py`.")

c1, c2 = st.columns(2)
with c1:
    st.plotly_chart(charts.disease_bar(counts), width="stretch")
with c2:
    st.plotly_chart(charts.result_split_bar(counts), width="stretch")

c3, c4 = st.columns(2)
with c3:
    if trend:
        st.plotly_chart(charts.monthly_line(trend), width="stretch")
    else:
        st.info("No predictions in the last 12 months yet.")
with c4:
    if regs:
        fig = px.bar(pd.DataFrame(regs), x="month", y="n", title="New registrations per month",
                     labels={"month": "Month", "n": "Users"}, text="n")
        fig.update_traces(marker_color="#12343B")
        fig.update_xaxes(type="category", title=None)
        st.plotly_chart(charts.style(fig, legend=False), width="stretch")
    else:
        st.info("No user registrations in the last 12 months yet.")

st.subheader("Latest predictions", anchor=False)
if recent:
    st.dataframe(predictions_frame(recent, with_user=True), hide_index=True, width="stretch")
    st.page_link("pages/admin/predictions.py", label="Open prediction records", icon=":material/fact_check:")
else:
    st.info("No predictions have been made yet.")
