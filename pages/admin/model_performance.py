"""ML model performance monitoring (UC-12, FR-MPM-01 .. 04). Read-only; models are trained offline (A-7)."""
import json

import pandas as pd
import streamlit as st

from config import DISEASES, MODELS_DIR
from db import queries as q
from db.connection import DatabaseUnavailable
from utils import charts
from utils.auth import require_role
from utils.helpers import fmt_dt
from utils.ml_service import get_metadata
from utils.ui import db_error, page_header

admin = require_role("admin")
page_header("Model performance", "Evaluation of all 12 models on held-out test data, as written to the "
            "model_metrics table by the training script.")

try:
    metrics = q.list_model_metrics()
except DatabaseUnavailable:
    db_error()
    st.stop()

if not metrics:  # UC-12 alternative flow 2a
    st.warning("Training results have not been loaded. Run `python ml/train_models.py` (or "
               "`python ml/train_models.py --db-only` if the models are already trained).")
    st.stop()

models = [m for m in metrics if not m["is_baseline"]]
overview = pd.DataFrame([{
    "Disease": DISEASES[m["disease"]]["label"], "Algorithm": m["algorithm"], "Accuracy": m["accuracy"],
    "Precision": m["precision_score"], "Recall": m["recall_score"], "F1": m["f1_score"], "ROC-AUC": m["roc_auc"],
    "CV F1": m["cv_mean_f1"], "Selection score": m["selection_score"], "Active": "Yes" if m["is_active"] else "",
    "Trained": fmt_dt(m["trained_at"]),
} for m in models])
fmt = {c: st.column_config.NumberColumn(format="%.3f")
       for c in ["Accuracy", "Precision", "Recall", "F1", "ROC-AUC", "CV F1", "Selection score"]}

st.subheader("All models", anchor=False)
st.dataframe(overview, hide_index=True, width="stretch", column_config=fmt, height=36 * (len(overview) + 1) + 4)

tabs = st.tabs([DISEASES[d]["label"] for d in DISEASES])
for tab, disease in zip(tabs, DISEASES):
    with tab:
        dm = [m for m in models if m["disease"] == disease]
        base = next((m for m in metrics if m["disease"] == disease and m["is_baseline"]), None)
        if not dm:
            st.info("No results for this disease yet.")
            continue
        active = next((m for m in dm if m["is_active"]), None)
        meta = get_metadata(disease)
        if active:
            st.markdown(f"**Active model:** {active['algorithm']}  \n"
                        f"{meta['selection_rationale'] if meta else ''}")
        if meta:
            st.caption(meta["split_note"])

        detail = pd.DataFrame([{
            "Algorithm": m["algorithm"], "Accuracy": m["accuracy"], "Precision": m["precision_score"],
            "Recall": m["recall_score"], "Specificity": m["specificity"], "F1": m["f1_score"], "ROC-AUC": m["roc_auc"],
            "CV F1 (mean)": m["cv_mean_f1"], "CV F1 (sd)": m["cv_std_f1"], "CV recall": m["cv_mean_recall"],
            "CV ROC-AUC": m["cv_mean_auc"], "TN": m["tn"], "FP": m["fp"], "FN": m["fn"], "TP": m["tp"],
            "Best parameters": json.dumps(m["best_params"]) if m.get("best_params") else "-",
        } for m in dm + ([base] if base else [])])
        st.dataframe(detail, hide_index=True, width="stretch", column_config={
            c: st.column_config.NumberColumn(format="%.3f") for c in
            ["Accuracy", "Precision", "Recall", "Specificity", "F1", "ROC-AUC", "CV F1 (mean)", "CV F1 (sd)",
             "CV recall", "CV ROC-AUC"]})
        if base:
            st.caption(f"The majority-class baseline always predicts the most common class; its accuracy "
                       f"({base['accuracy']:.1%}) is the minimum a useful model must beat.")

        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(charts.metric_comparison(dm, disease), width="stretch", key=f"cmp_{disease}")
        with c2:
            st.plotly_chart(charts.roc_chart(dm, disease), width="stretch", key=f"roc_{disease}")

        st.markdown("**Confusion matrices (test set).** 0 = negative class, 1 = positive class.")
        cols = st.columns(2)
        for i, m in enumerate(dm):
            with cols[i % 2]:
                st.plotly_chart(charts.confusion_heatmap(m), width="stretch", key=f"cm_{disease}_{m['algorithm']}")

        if meta:
            st.plotly_chart(charts.feature_importance_bar(disease, meta["feature_importance"],
                                                          meta["importance_method"]),
                            width="stretch", key=f"fi_{disease}")

report = MODELS_DIR.parent / "reports" / "model_training_report.md"
if report.exists():
    st.download_button("Download the full training report (Markdown)", report.read_bytes(),
                       file_name="model_training_report.md", icon=":material/description:", on_click="ignore")
