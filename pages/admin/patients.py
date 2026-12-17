"""Patient records (FR-PRM-01, FR-PRM-06)."""
import math

import pandas as pd
import streamlit as st

from config import ADMIN_PAGE_SIZE
from db import queries as q
from db.connection import DatabaseUnavailable
from utils.auth import require_role
from utils.helpers import age_from_dob, fmt_dt
from utils.records import prediction_detail, predictions_frame
from utils.ui import db_error, page_header

admin = require_role("admin")
page_header("Patient records", "Each registered user has one patient profile. Open a patient to see their "
            "predictions.")

search = st.text_input("Search patients by name", placeholder="Type a name")
try:
    total = q.count_patients(search.strip())
except DatabaseUnavailable:
    db_error()
    st.stop()
if total == 0:
    st.info("No patient records match this search." if search else "No patient records yet.")
    st.stop()

pages = max(1, math.ceil(total / ADMIN_PAGE_SIZE))
p1, p2 = st.columns([3, 1])
page = p2.number_input("Page", min_value=1, max_value=pages, value=1)
p1.caption(f"{total} patient{'s' if total != 1 else ''}, page {page} of {pages}")
patients = q.list_patients(search.strip(), ADMIN_PAGE_SIZE, (page - 1) * ADMIN_PAGE_SIZE)

st.dataframe(pd.DataFrame([{
    "Patient ID": p["patient_id"], "Name": p["full_name"], "Linked user": f"@{p['username']}",
    "Age": str(age_from_dob(p["date_of_birth"]) or "-"), "Gender": p["gender"] or "-", "Phone": p["phone"] or "-",
    "Account": p["status"].capitalize(), "Predictions": p["prediction_count"],
    "Last prediction": fmt_dt(p["last_prediction_at"]),
} for p in patients]), hide_index=True, width="stretch", height=36 * (len(patients) + 1) + 4)

st.subheader("Patient detail", anchor=False)
options = {p["patient_id"]: f"{p['full_name']} (patient #{p['patient_id']})" for p in patients}
pid = st.selectbox("Patient on this page", list(options), format_func=options.get)
patient = next(p for p in patients if p["patient_id"] == pid)
rows = q.list_predictions(limit=None, user_id=patient["user_id"])
if not rows:
    st.info("This patient has no predictions yet.")
else:
    st.dataframe(predictions_frame(rows), hide_index=True, width="stretch")
    rec_opts = {r["prediction_id"]: f"#{r['prediction_id']} {r['disease']} {fmt_dt(r['created_at'])}" for r in rows}
    rid = st.selectbox("Open a prediction", list(rec_opts), format_func=rec_opts.get)
    record = q.get_prediction(rid)
    if record:
        prediction_detail(record, key_prefix="patient", show_owner=True)
