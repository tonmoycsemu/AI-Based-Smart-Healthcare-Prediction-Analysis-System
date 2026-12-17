"""User health dashboard (FR-DASH-01 .. 05)."""
import streamlit as st

from config import DISEASES
from db import queries as q
from db.connection import DatabaseUnavailable
from utils import charts
from utils.auth import require_role
from utils.helpers import fmt_dt, fmt_pct
from utils.records import predictions_frame
from utils.ui import db_error, disclaimer, page_header

user = require_role("user")
first = user["full_name"].split()[0]
page_header(f"Welcome back, {first}", "Your predictions at a glance. Each disease model works on its own.")

try:
    counts = q.disease_counts(user["user_id"])
    latest = q.latest_per_disease(user["user_id"])
    recent = q.list_predictions(limit=5, user_id=user["user_id"])
except DatabaseUnavailable:
    db_error()
    st.stop()

total = sum(c["total"] for c in counts.values())

if not user.get("date_of_birth") or not user.get("gender"):
    st.info("Add your date of birth and gender in your profile so reports show them and forms pre-fill your "
            "age and sex.", icon=":material/person:")

k = st.columns(4)
with k[0]:
    with st.container(border=True):
        st.metric("Total predictions", total)
for col, disease in zip(k[1:], DISEASES):
    with col:
        with st.container(border=True):
            st.metric(DISEASES[disease]["label"], counts.get(disease, {}).get("total", 0))

st.subheader("Latest result for each model", anchor=False)
cols = st.columns(3)
pages = {"diabetes": "pages/user/diabetes.py", "heart": "pages/user/heart.py",
         "parkinson": "pages/user/parkinsons.py"}
for col, disease in zip(cols, DISEASES):
    with col:
        with st.container(border=True):
            st.markdown(f"**{DISEASES[disease]['label']}**")
            rec = latest.get(disease)
            if rec:
                state = "Higher likelihood" if rec["result_label"] == 1 else "Lower likelihood"
                color = "orange" if rec["result_label"] == 1 else "green"
                st.markdown(f"### :{color}[{fmt_pct(rec['probability'])}]")
                st.markdown(f":{color}[{state}]  \n{fmt_dt(rec['created_at'])}  \n{rec['model_name']}")
                st.page_link(pages[disease], label="Run again", icon=":material/refresh:")
            else:
                st.markdown("No prediction yet.")
                st.page_link(pages[disease], label="Start a prediction", icon=":material/play_arrow:")

if total:
    c1, c2 = st.columns([1, 1.2])
    with c1:
        st.plotly_chart(charts.disease_pie(counts, "Your predictions by disease"), width="stretch")
    with c2:
        st.plotly_chart(charts.result_split_bar(counts, "Your results by disease"), width="stretch")

    st.subheader("Recent activity", anchor=False)
    st.dataframe(predictions_frame(recent), hide_index=True, width="stretch")
    st.page_link("pages/user/history.py", label="See full history", icon=":material/history:")
else:
    st.subheader("Start with your first prediction", anchor=False)
    st.markdown("Choose a model from the sidebar. Each form explains every field, and you can fill it with a "
                "dataset example to see how it works.")
