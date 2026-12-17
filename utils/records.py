"""Rendering of stored prediction records, shared by the user and admin pages."""
from __future__ import annotations

import logging

import pandas as pd
import streamlit as st

from config import DISEASES
from db import queries as q
from utils.feature_specs import FIELDS, display_value, label_of
from utils.helpers import fmt_dt, fmt_pct
from utils.ml_service import get_metadata
from utils.pdf_report import build_report, report_filename
from utils.ui import result_readout

logger = logging.getLogger("healthcare.records")

TABLE_NOTE = ("Typical range = 25th to 75th percentile of the dataset; Mean (neg.) and Mean (pos.) = average of "
              "records labelled negative and positive. Dataset figures give context only; they are not healthy "
              "ranges.")


def make_pdf(prediction: dict) -> bytes:
    """Build the PDF for an already-authorised prediction record (FR-RPT-04 checked by the caller)."""
    meta = get_metadata(prediction["disease"])
    recs = q.get_recommendations(prediction["disease"], prediction["result_label"])
    return build_report(prediction, meta, recs)


def pdf_button(prediction: dict, key: str, label: str = "Download PDF report", primary: bool = False) -> None:
    """Download button that generates the PDF only when clicked."""
    def _build():
        try:
            return make_pdf(prediction)
        except Exception:  # noqa: BLE001
            logger.exception("PDF generation failed for prediction %s", prediction.get("prediction_id"))
            return b""

    st.download_button(label, data=_build, file_name=report_filename(prediction), mime="application/pdf",
                       key=key, icon=":material/picture_as_pdf:", on_click="ignore",
                       type="primary" if primary else "secondary")


def inputs_table(disease: str, inputs: dict) -> pd.DataFrame:
    """Entered values beside typical dataset values (FR-DIA-05, FR-RSK-04)."""
    meta = get_metadata(disease) or {}
    stats = meta.get("feature_stats", {})
    rows = []
    order = [f["name"] for f in FIELDS[disease]]
    for name in order:
        if name not in inputs:
            continue
        s = stats.get(name)
        categorical = any(f["name"] == name and f["kind"] == "select" for f in FIELDS[disease])
        rows.append({
            "Parameter": label_of(disease, name),
            "Your value": display_value(disease, name, inputs[name]),
            "Typical range": "-" if (not s or categorical) else f"{s['q25']:.4g} - {s['q75']:.4g}",
            "Mean (neg.)": "-" if (not s or categorical) else f"{s['mean_negative']:.4g}",
            "Mean (pos.)": "-" if (not s or categorical) else f"{s['mean_positive']:.4g}",
        })
    return pd.DataFrame(rows)


def prediction_detail(pred: dict, key_prefix: str, show_owner: bool = False) -> None:
    """Full view of one record: readout, inputs and PDF (FR-HIS-02, FR-PRM-04)."""
    if show_owner:
        st.markdown(f"**Patient:** {pred['full_name']} (@{pred['username']})")
    result_readout(pred["disease"], pred["result_label"], pred.get("probability"), pred["model_name"],
                   pred["model_version"], pred["prediction_id"], fmt_dt(pred["created_at"]))
    table = inputs_table(pred["disease"], pred["input_data"])
    st.dataframe(table, hide_index=True, width="stretch", height=36 * (len(table) + 1) + 4)
    st.caption(TABLE_NOTE)
    pdf_button(pred, key=f"{key_prefix}_pdf_{pred['prediction_id']}")


def predictions_frame(rows: list[dict], with_user: bool = False) -> pd.DataFrame:
    data = []
    for r in rows:
        item = {"ID": r["prediction_id"], "Date and time": fmt_dt(r["created_at"]),
                "Disease": DISEASES[r["disease"]]["label"],
                "Result": "Higher likelihood" if r["result_label"] == 1 else "Lower likelihood",
                "Probability": fmt_pct(r.get("probability")), "Model": r["model_name"]}
        if with_user:
            item = {"ID": item["ID"], "User": f"{r['full_name']} (@{r['username']})",
                    **{k: v for k, v in item.items() if k != "ID"}}
        data.append(item)
    return pd.DataFrame(data)


def export_frame(rows: list[dict], with_user: bool = False) -> pd.DataFrame:
    """Flat CSV export including every input value (FR-HIS-06, FR-PRM-05)."""
    data = []
    for r in rows:
        item = {"prediction_id": r["prediction_id"], "created_at": r["created_at"], "disease": r["disease"],
                "result_label": r["result_label"],
                "result": "higher likelihood" if r["result_label"] == 1 else "lower likelihood",
                "probability": r.get("probability"), "model_name": r["model_name"],
                "model_version": r["model_version"]}
        if with_user:
            item = {"user_id": r["user_id"], "username": r["username"], "full_name": r["full_name"], **item}
        for k, v in (r.get("input_data") or {}).items():
            item[f"input_{k}"] = v
        data.append(item)
    return pd.DataFrame(data)
