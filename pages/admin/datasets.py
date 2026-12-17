"""Dataset management (FR-DSM-01 .. 03). Only descriptive metadata can be edited, never the data."""
import streamlit as st

from config import BASE_DIR, DISEASES
from db import queries as q
from db.connection import DatabaseUnavailable
from utils import charts
from utils.auth import require_role
from utils.helpers import fmt_dt
from utils.ui import db_error, page_header

admin = require_role("admin")
page_header("Datasets", "The three public datasets used to train the models, with their source, size and "
            "class balance.")

if msg := st.session_state.pop("ds_msg", None):
    st.success(msg)

try:
    datasets = q.list_datasets()
except DatabaseUnavailable:
    db_error()
    st.stop()

for d in datasets:
    disease = d["disease_category"]
    with st.container(border=True):
        left, right = st.columns([1.5, 1])
        with left:
            st.subheader(d["name"], anchor=False)
            st.markdown(f"**Category:** {DISEASES[disease]['label']}  \n"
                        f"**Source:** [{d['source_name']}]({d['source_url']})  \n"
                        f"**Version:** {d['version_note'] or '-'}  \n"
                        f"**Rows:** {d['row_count']}  |  **Input features:** {d['feature_count']}  \n"
                        f"**Target:** {d['target_description']}  \n"
                        f"**Downloaded:** {d['downloaded_on'] or '-'}  |  **Updated:** {fmt_dt(d['updated_at'])}")
            st.markdown(d["description"] or "")
            path = BASE_DIR / (d["file_path"] or "")
            if d["file_path"] and path.is_file():
                st.download_button(f"Download {path.name}", path.read_bytes(), file_name=path.name,
                                   key=f"dl_{d['dataset_id']}", icon=":material/download:", on_click="ignore")
        with right:
            if d.get("class_distribution"):
                st.plotly_chart(charts.class_distribution_bar(d["class_distribution"], disease), width="stretch",
                                key=f"cd_{d['dataset_id']}")

        with st.expander("Edit dataset information"):
            with st.form(f"ds_form_{d['dataset_id']}", border=False):
                name = st.text_input("Name", d["name"], max_chars=120)
                source_name = st.text_input("Source name", d["source_name"], max_chars=120)
                source_url = st.text_input("Source URL", d["source_url"], max_chars=255)
                version_note = st.text_input("Version note", d["version_note"] or "", max_chars=255)
                target = st.text_input("Target description", d["target_description"] or "", max_chars=255)
                description = st.text_area("Description", d["description"] or "", height=110)
                if st.form_submit_button("Save dataset information", type="primary"):
                    if not name.strip() or not source_url.strip().startswith(("http://", "https://")):
                        st.error("Enter a name and a source URL starting with http:// or https://.")
                    else:
                        q.update_dataset_metadata(d["dataset_id"], name.strip(), source_name.strip(),
                                                  source_url.strip(), version_note.strip(), target.strip(),
                                                  description.strip())
                        q.log_action(admin["user_id"], "dataset_updated", f"dataset_id={d['dataset_id']}")
                        st.session_state["ds_msg"] = f"Saved changes to {name.strip()}."
                        st.rerun()
