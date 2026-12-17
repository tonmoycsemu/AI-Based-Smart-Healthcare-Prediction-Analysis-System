"""Health risk-factor analysis and visualisation (FR-RSK-01 .. 05)."""
import streamlit as st

from config import DISEASES
from db import queries as q
from db.connection import DatabaseUnavailable
from utils import charts
from utils.auth import require_role
from utils.helpers import fmt_dt, fmt_pct
from utils.ml_service import get_metadata
from utils.ui import db_error, page_header

user = require_role("user")
page_header("Risk factor analysis", "How each model uses its inputs, and where your values sit within the "
            "training data.")

keys = list(DISEASES)
default = keys.index(st.session_state.get("risk_disease", "diabetes"))
disease = st.segmented_control("Disease model", keys, format_func=lambda k: DISEASES[k]["label"],
                               default=keys[default], key="risk_disease_ctrl") or keys[default]
meta = get_metadata(disease)
if not meta:
    st.error("This model is not available. Ask the administrator to run the training script.")
    st.stop()

try:
    rows = q.list_predictions(limit=50, user_id=user["user_id"], disease=disease)
except DatabaseUnavailable:
    db_error()
    st.stop()

left, right = st.columns([1, 1.25])
with left:
    st.subheader("Active model", anchor=False)
    tm = meta["test_metrics"]
    st.markdown(f"**{meta['algorithm']}** ({meta['model_version']}), trained {meta['trained_at'][:10]}")
    m = st.columns(3)
    m[0].metric("Test recall", f"{tm['recall']:.1%}")
    m[1].metric("Test F1", f"{tm['f1']:.1%}")
    m[2].metric("ROC-AUC", f"{tm['roc_auc']:.3f}" if tm.get("roc_auc") is not None else "-")
    st.caption(meta["selection_rationale"])

    record = None
    if rows:
        options = {r["prediction_id"]: f"#{r['prediction_id']}  {fmt_pct(r['probability'])}, {fmt_dt(r['created_at'])}"
                   for r in rows}
        wanted = st.session_state.get("risk_prediction_id")
        ids = list(options)
        index = ids.index(wanted) if wanted in ids else 0
        chosen = st.selectbox("Your prediction", ids, index=index, format_func=options.get)
        record = q.get_prediction(chosen, owner_user_id=user["user_id"])
        if record and record.get("probability") is not None:
            st.plotly_chart(charts.probability_gauge(record["probability"], disease), width="stretch")
    else:
        st.info(f"You have no {DISEASES[disease]['label'].lower()} predictions yet. The charts on the right still "
                "show how the model works.")

with right:
    st.plotly_chart(charts.feature_importance_bar(disease, meta["feature_importance"], meta["importance_method"]),
                    width="stretch")

if record:
    st.plotly_chart(charts.value_position_chart(disease, record["input_data"], meta["feature_stats"],
                                                meta["feature_list"]), width="stretch")
    st.caption("Each row places your value between the smallest and largest value in the dataset, next to the "
               "average of records labelled negative and positive. Unknown values are not shown.")
