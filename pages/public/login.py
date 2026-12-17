"""User sign-in page (FR-AUTH-04 .. 08)."""
import streamlit as st

from config import DISEASES
from db.connection import DatabaseUnavailable
from utils.auth import authenticate, start_session
from utils.ui import db_error, disclaimer, esc

left, gap, right = st.columns([1.15, 0.12, 1])

with left:
    st.html("""
    <div class="auth-brand">
      <h1>Health predictions from three trained models, in one place.</h1>
      <p>Enter your measurements, see what each model estimates, and keep a history you can
      review and download as a PDF report.</p>
    </div>""")
    modules = [
        ("diabetes", "Diabetes", "8 clinical measurements, Pima Indians Diabetes dataset"),
        ("heart", "Heart disease", "13 clinical and exercise-test attributes, UCI Cleveland dataset"),
        ("parkinson", "Parkinson's disease", "22 voice-measurement features, UCI Parkinson's dataset"),
    ]
    st.html("".join(
        f'<div class="module-line"><div class="dot" style="background:{DISEASES[k]["color"]}"></div>'
        f'<div><b>{esc(t)}</b><br><span>{esc(d)}</span></div></div>' for k, t, d in modules))

with right:
    with st.container(border=True):
        st.subheader("Sign in", anchor=False)
        with st.form("login_form", border=False):
            identifier = st.text_input("Username or email", autocomplete="username")
            password = st.text_input("Password", type="password", autocomplete="current-password")
            submitted = st.form_submit_button("Sign in", type="primary", width="stretch")
        if submitted:
            try:
                user, error = authenticate(identifier, password, portal="user")
            except DatabaseUnavailable:
                db_error()
            else:
                if error:
                    st.error(error)
                else:
                    start_session(user)
                    st.rerun()
        st.caption("New here?")
        st.page_link("pages/public/register.py", label="Create an account", icon=":material/person_add:")
        st.page_link("pages/public/admin_login.py", label="Administrator sign in",
                     icon=":material/admin_panel_settings:")
