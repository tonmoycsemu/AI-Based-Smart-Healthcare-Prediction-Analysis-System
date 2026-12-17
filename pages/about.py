"""About and documentation page (FR-ABT-01)."""
import pandas as pd
import streamlit as st

from config import APP_FULL_NAME, APP_VERSION, DISEASES
from db import queries as q
from db.connection import DatabaseUnavailable
from utils.ui import page_header

page_header("AI Smart Healthcare", "Prediction and analysis system")
st.markdown(
    "AI Smart Healthcare is a machine-learning web application that brings three disease prediction models "
    "into one place. A user enters a few clinical measurements and instantly sees the model's estimate for "
    "diabetes, heart disease or Parkinson's disease, along with a probability score, a risk factor chart and "
    "a downloadable PDF report. Results are saved to a personal history, and an administrator can monitor the "
    "whole system from a separate dashboard. The project was developed for CSE 422: Artificial Intelligence "
    "Lab at Metropolitan University, Sylhet.")

tab_overview, tab_data, tab_models, tab_limits = st.tabs(
    ["Project work", "Datasets", "Models and results", "Limitations"])

with tab_overview:
    c1, c2 = st.columns([1.3, 1])
    with c1:
        st.subheader("What we built", anchor=False)
        st.markdown(
            "A web-based health risk screening tool that lets a person enter a few clinical measurements and "
            "get a model-based estimate for diabetes, heart disease or Parkinson's disease. Every user has a "
            "private account with a saved history, downloadable PDF reports and CSV exports, while an "
            "administrator can monitor users, predictions, datasets and model performance from a separate panel.")
        st.subheader("Work completed in this project", anchor=False)
        st.markdown(
            "1. **Data preparation:** collected three public datasets (Pima Indians Diabetes, UCI Heart "
            "Disease Cleveland, UCI Parkinson's), cleaned missing and invalid values, and explored them with EDA.\n"
            "2. **Model development:** trained Logistic Regression, Random Forest, Support Vector Machine and "
            "Decision Tree on every dataset, 12 models in total, with 5-fold cross-validation for tuning.\n"
            "3. **Fair evaluation:** measured accuracy, precision, recall, F1-score, ROC-AUC and confusion "
            "matrices on a held-out test set, and picked the best model per disease using cross-validation only.\n"
            "4. **Database design:** built the MySQL schema for users, patients, predictions, model metrics and "
            "audit logs.\n"
            "5. **Web application:** developed the Streamlit interface with sign in, registration, "
            "prediction forms with input validation, result cards and interactive charts.\n"
            "6. **Security:** bcrypt password hashing, account lockout, session timeout, role-based access and "
            "parameterised SQL queries.\n"
            "7. **Reporting and testing:** PDF report generation, CSV export, an audit log and automated tests.")
    with c2:
        st.subheader("Technology", anchor=False)
        st.dataframe(pd.DataFrame([
            ("Python", "Application logic and ML"), ("Streamlit", "Web interface"),
            ("MariaDB / MySQL (XAMPP)", "Relational database"),
            ("MySQL Connector/Python", "Database access"), ("pandas, NumPy", "Data processing"),
            ("scikit-learn", "Pipelines, training, evaluation"), ("Plotly, Matplotlib", "Charts"),
            ("ReportLab", "PDF reports"), ("Joblib", "Saved pipelines"), ("bcrypt", "Password hashing"),
        ], columns=["Technology", "Purpose"]), hide_index=True, width="stretch")
        st.caption(f"Version {APP_VERSION}. CSE 422 Artificial Intelligence Lab, Metropolitan University, Sylhet.")

with tab_data:
    try:
        ds = q.list_datasets()
    except DatabaseUnavailable:
        ds = []
    for d in ds:
        st.markdown(f"**{d['name']}**  \n{d['description']}")
        st.markdown(f"Source: [{d['source_name']}]({d['source_url']}). {d['row_count']} rows, "
                    f"{d['feature_count']} input features. Target: {d['target_description']}.")
        st.divider()

with tab_models:
    st.markdown(
        "Each dataset was split 80:20 with a fixed seed (the Parkinson's split is by subject, so no person "
        "appears in both sets). Hyper-parameters were tuned with 5-fold cross-validation on the training data "
        "only, and every preprocessing step lives inside a scikit-learn pipeline fitted on training data. The "
        "active model for each disease was chosen from cross-validated F1, recall, ROC-AUC and stability, not "
        "accuracy alone; the held-out test set was used once for the figures below.")
    try:
        rows = q.list_model_metrics(include_baseline=False)
    except DatabaseUnavailable:
        rows = []
    if rows:
        df = pd.DataFrame([{
            "Disease": DISEASES[r["disease"]]["label"], "Algorithm": r["algorithm"],
            "Accuracy": r["accuracy"], "Precision": r["precision_score"], "Recall": r["recall_score"],
            "F1": r["f1_score"], "ROC-AUC": r["roc_auc"], "Active": "Yes" if r["is_active"] else "",
        } for r in rows])
        st.dataframe(df, hide_index=True, width="stretch", column_config={
            c: st.column_config.NumberColumn(format="%.3f") for c in ["Accuracy", "Precision", "Recall", "F1", "ROC-AUC"]})
    else:
        st.info("Model results have not been loaded yet. Run `python ml/train_models.py`.")

with tab_limits:
    st.markdown(
        "- The datasets are small (768, 303 and 195 rows), so performance estimates vary noticeably between "
        "splits.\n"
        "- The Pima data covers only female patients of Pima Indian heritage aged 21 or older; the Cleveland "
        "data comes from one clinic in the 1980s; the Parkinson's data has about six recordings each from 32 "
        "subject IDs.\n"
        "- The Parkinson's module accepts dataset-derived voice features only; it does not record or analyse "
        "live audio.\n"
        "- A model probability is not a clinically calibrated estimate of an individual's risk.\n"
        "- Feature importance describes how the model uses inputs; it does not establish causation.\n"
        "- The three models are independent; their outputs are never combined into an overall diagnosis.\n"
        "- The system runs on localhost over HTTP for demonstration; a real deployment would need HTTPS, "
        "stronger session handling and clinical validation.")
