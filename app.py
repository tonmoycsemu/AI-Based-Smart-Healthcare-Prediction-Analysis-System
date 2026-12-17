"""Entry point: page set-up, session checks and role-based navigation (EIR-UI-01, FR-AUTH-09).

Run with:   streamlit run app.py
"""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

import streamlit as st

from config import APP_NAME, LOG_DIR
from db.connection import check_connection
from utils.auth import check_timeout, current_user, logout
from utils.ui import inject_css, sidebar_brand


def setup_logging() -> None:
    root = logging.getLogger("healthcare")
    if root.handlers:
        return
    LOG_DIR.mkdir(exist_ok=True)
    handler = RotatingFileHandler(LOG_DIR / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(handler)
    root.setLevel(logging.INFO)


setup_logging()
st.set_page_config(page_title=APP_NAME, page_icon=":material/health_and_safety:", layout="wide",
                   initial_sidebar_state="expanded")
inject_css()

db_ok, db_message = check_connection()
if not db_ok:
    logging.getLogger("healthcare").error("Database unavailable: %s", db_message)
    sidebar_brand(None)
    st.title("Database not reachable", anchor=False)
    st.error("The application cannot reach the MySQL database. Start **MySQL** in the XAMPP control panel, "
             "make sure `db/schema.sql` has been imported, then reload this page.")
    st.caption("Check the database settings in the `.env` file if the problem continues. "
               "Technical details are written to logs/app.log.")
    if st.button("Try again", type="primary"):
        st.rerun()
    st.stop()

check_timeout()
auth = current_user()

if msg := st.session_state.pop("flash", None):
    st.toast(msg, icon=":material/info:")

about = st.Page("pages/about.py", title="About the project", icon=":material/info:", url_path="about")

if auth is None:
    pages = {
        "Account": [
            st.Page("pages/public/login.py", title="Sign in", icon=":material/login:", default=True),
            st.Page("pages/public/register.py", title="Create account", icon=":material/person_add:",
                    url_path="register"),
            st.Page("pages/public/admin_login.py", title="Administrator sign in",
                    icon=":material/admin_panel_settings:", url_path="admin-login"),
        ],
        "Information": [about],
    }
elif auth["role"] == "admin":
    pages = {
        "Overview": [
            st.Page("pages/admin/dashboard.py", title="Admin dashboard", icon=":material/space_dashboard:",
                    url_path="admin-dashboard", default=True),
            st.Page("pages/admin/statistics.py", title="Statistics and reports", icon=":material/monitoring:",
                    url_path="admin-statistics"),
        ],
        "Records": [
            st.Page("pages/admin/users.py", title="Registered users", icon=":material/group:",
                    url_path="admin-users"),
            st.Page("pages/admin/patients.py", title="Patient records", icon=":material/badge:",
                    url_path="admin-patients"),
            st.Page("pages/admin/predictions.py", title="Prediction records", icon=":material/fact_check:",
                    url_path="admin-predictions"),
        ],
        "Machine learning": [
            st.Page("pages/admin/model_performance.py", title="Model performance", icon=":material/insights:",
                    url_path="admin-models"),
            st.Page("pages/admin/datasets.py", title="Datasets", icon=":material/dataset:",
                    url_path="admin-datasets"),
        ],
        "System": [
            st.Page("pages/admin/audit_log.py", title="Audit log", icon=":material/history:",
                    url_path="admin-audit"),
            st.Page("pages/admin/account.py", title="My account", icon=":material/manage_accounts:",
                    url_path="admin-account"),
            about,
        ],
    }
else:
    pages = {
        "Overview": [
            st.Page("pages/user/dashboard.py", title="Health dashboard", icon=":material/space_dashboard:",
                    url_path="dashboard", default=True),
            st.Page("pages/user/multi_disease.py", title="Multi-disease summary", icon=":material/stacks:",
                    url_path="summary"),
        ],
        "Predictions": [
            st.Page("pages/user/diabetes.py", title="Diabetes", icon=":material/water_drop:",
                    url_path="diabetes"),
            st.Page("pages/user/heart.py", title="Heart disease", icon=":material/cardiology:",
                    url_path="heart"),
            st.Page("pages/user/parkinsons.py", title="Parkinson's disease", icon=":material/neurology:",
                    url_path="parkinsons"),
        ],
        "My records": [
            st.Page("pages/user/history.py", title="Prediction history", icon=":material/history:",
                    url_path="history"),
            st.Page("pages/user/risk_analysis.py", title="Risk factor analysis", icon=":material/analytics:",
                    url_path="risk-analysis"),
            st.Page("pages/user/downloads.py", title="Downloads", icon=":material/download:",
                    url_path="downloads"),
        ],
        "Account": [
            st.Page("pages/user/profile.py", title="My profile", icon=":material/person:", url_path="profile"),
            about,
        ],
    }

sidebar_brand(auth)
if auth is not None:
    with st.sidebar:
        if st.button("Sign out", icon=":material/logout:", width="stretch"):
            logout("You have signed out.")
            st.rerun()

navigation = st.navigation(pages, position="sidebar")
navigation.run()
