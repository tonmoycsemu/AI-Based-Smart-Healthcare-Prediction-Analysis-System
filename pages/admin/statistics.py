"""System statistics and reports (FR-STA-01, FR-STA-02)."""
from collections import Counter

import pandas as pd
import plotly.express as px
import streamlit as st

from config import DISEASES
from db import queries as q
from db.connection import DatabaseUnavailable
from utils import charts
from utils.auth import require_role
from utils.helpers import age_from_dob, fmt_dt, today_local
from utils.ui import db_error, page_header

admin = require_role("admin")
page_header("Statistics and reports", "Disease-wise figures, monthly trends and patient demographics, with CSV "
            "export.")

months = st.select_slider("Period", options=[3, 6, 12, 24], value=12, format_func=lambda m: f"Last {m} months")
try:
    stats = q.disease_statistics()
    trend = q.monthly_trend(months=months)
    people = q.gender_age_summary()
except DatabaseUnavailable:
    db_error()
    st.stop()

by = {r["disease"]: r for r in stats}
table = pd.DataFrame([{
    "Disease": DISEASES[d]["label"],
    "Predictions": by.get(d, {}).get("total", 0),
    "Higher likelihood": by.get(d, {}).get("positives", 0),
    "Higher-likelihood rate": (by[d]["positives"] / by[d]["total"]) if d in by and by[d]["total"] else None,
    "Average probability": by.get(d, {}).get("avg_probability"),
    "Distinct users": by.get(d, {}).get("users", 0),
    "First prediction": fmt_dt(by[d]["first_at"]) if d in by else "-",
    "Latest prediction": fmt_dt(by[d]["last_at"]) if d in by else "-",
} for d in DISEASES])

st.subheader("Disease-wise statistics", anchor=False)
st.dataframe(table, hide_index=True, width="stretch", column_config={
    "Higher-likelihood rate": st.column_config.NumberColumn(format="percent"),
    "Average probability": st.column_config.NumberColumn(format="percent")})

trend_df = pd.DataFrame(trend)
c1, c2 = st.columns([1.4, 1])
with c1:
    if trend:
        st.plotly_chart(charts.monthly_line(trend, f"Monthly prediction trend, last {months} months"), width="stretch")
    else:
        st.info("No predictions in this period.")
with c2:
    if people:
        genders = Counter(p["gender"] or "Not provided" for p in people)
        fig = px.pie(names=list(genders), values=list(genders.values()), hole=0.55, title="Patients by gender",
                     color_discrete_sequence=["#0E7C86", "#5B4DB7", "#B45309", "#9AAAAD"])
        fig.update_traces(textinfo="percent", textposition="inside")
        st.plotly_chart(charts.style(fig), width="stretch")

ages = [age_from_dob(p["date_of_birth"]) for p in people if p["date_of_birth"]]
if ages:
    bins = pd.cut(pd.Series(ages), bins=[0, 20, 30, 40, 50, 60, 70, 120],
                  labels=["Under 21", "21-30", "31-40", "41-50", "51-60", "61-70", "Over 70"])
    age_df = bins.value_counts().sort_index().reset_index()
    age_df.columns = ["Age group", "Patients"]
    fig = px.bar(age_df, x="Age group", y="Patients", text="Patients", title="Patients by age group")
    fig.update_traces(marker_color="#12343B")
    st.plotly_chart(charts.style(fig, height=300, legend=False), width="stretch")

st.subheader("Export", anchor=False)
e1, e2, _ = st.columns([1, 1, 2])
stamp = f"{today_local():%Y-%m-%d}"
e1.download_button("Disease statistics (CSV)", table.to_csv(index=False).encode("utf-8"),
                   file_name=f"disease_statistics_{stamp}.csv", mime="text/csv", icon=":material/download:",
                   type="primary", on_click="ignore")
if not trend_df.empty:
    out = trend_df.pivot_table(index="month", columns="disease", values="n", aggfunc="sum").fillna(0).astype(int)
    out["total"] = out.sum(axis=1)
    e2.download_button("Monthly trend (CSV)", out.reset_index().to_csv(index=False).encode("utf-8"),
                       file_name=f"monthly_trend_{stamp}.csv", mime="text/csv", icon=":material/download:",
                       on_click="ignore")
