"""Downloads: own results as CSV and the public datasets with attribution (FR-DWN-01, -02)."""
import streamlit as st

from config import BASE_DIR, DISEASES
from db import queries as q
from db.connection import DatabaseUnavailable
from utils.auth import require_role
from utils.helpers import today_local
from utils.records import export_frame
from utils.ui import db_error, page_header

user = require_role("user")
page_header("Downloads", "Export your prediction results, or download the public datasets the models were "
            "trained on.")

with st.container(border=True):
    st.subheader("My prediction results", anchor=False)
    choice = st.selectbox("Disease", ["All diseases"] + [d["label"] for d in DISEASES.values()])
    disease = next((k for k, v in DISEASES.items() if v["label"] == choice), None)
    try:
        rows = q.list_predictions(limit=None, user_id=user["user_id"], disease=disease)
    except DatabaseUnavailable:
        db_error()
        st.stop()
    st.caption(f"{len(rows)} record{'s' if len(rows) != 1 else ''} with every input value, result and probability.")
    suffix = disease or "all"
    st.download_button("Download CSV", export_frame(rows).to_csv(index=False).encode("utf-8"),
                       file_name=f"my_predictions_{suffix}_{today_local():%Y-%m-%d}.csv", mime="text/csv",
                       disabled=not rows, icon=":material/download:", type="primary", on_click="ignore")

st.subheader("Public datasets", anchor=False)
try:
    datasets = q.list_datasets()
except DatabaseUnavailable:
    datasets = []
for d in datasets:
    with st.container(border=True):
        st.markdown(f"**{d['name']}**  \n{d['description']}")
        st.markdown(f"Source and licence: [{d['source_name']}]({d['source_url']}). Please cite the source when "
                    "you use the data.")
        path = BASE_DIR / (d.get("file_path") or "")
        if d.get("file_path") and path.is_file():
            st.download_button(f"Download {path.name}", path.read_bytes(), file_name=path.name,
                               key=f"ds_{d['dataset_id']}", icon=":material/dataset:", on_click="ignore")
