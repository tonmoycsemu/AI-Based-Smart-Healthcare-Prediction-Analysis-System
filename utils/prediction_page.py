"""Shared prediction-form page used by the three disease modules (UC-04, FR-PRED)."""
from __future__ import annotations

import logging
import math

import streamlit as st

from config import DISEASES
from db import queries as q
from db.connection import DatabaseUnavailable
from utils.auth import require_role
from utils.feature_specs import FIELDS
from utils.helpers import age_from_dob, fmt_dt
from utils.ml_service import ModelUnavailable, get_metadata, predict
from utils.records import TABLE_NOTE, inputs_table, pdf_button
from utils.ui import disclaimer, page_header, recommendations_block, result_readout

logger = logging.getLogger("healthcare.predict")

INTRO = {
    "diabetes": "Enter the eight measurements used by the Pima Indians Diabetes dataset. Glucose, blood "
                "pressure and BMI cannot be 0, because 0 marks a missing value in that dataset.",
    "heart": "Enter the 13 attributes of the UCI Cleveland heart disease dataset. Categorical answers are "
             "converted to the exact dataset codes.",
    "parkinson": "Enter the 22 voice-measurement features of the UCI Parkinson's dataset. Values outside the "
                 "range seen in training are allowed but flagged.",
}


def _key(disease: str, name: str) -> str:
    return f"{disease}__{name}"


def _ukey(disease: str, name: str) -> str:
    return f"{disease}__{name}__unknown"


def _reset(disease: str) -> None:
    """Clear the form and the last result (FR-PRED-10)."""
    for spec in FIELDS[disease]:
        st.session_state[_key(disease, spec["name"])] = None
        if spec.get("allow_unknown"):
            st.session_state[_ukey(disease, spec["name"])] = False
    for suffix in ("errors", "warnings", "result"):
        st.session_state.pop(f"{disease}_{suffix}", None)


def _load_sample(disease: str, kind: str) -> None:
    """Fill the form with a row from the dataset for demonstration (FR-PAR-05)."""
    meta = get_metadata(disease)
    if not meta:
        return
    samples = meta["sample_rows"][kind]
    idx_key = f"{disease}_sample_idx_{kind}"
    idx = st.session_state.get(idx_key, -1) + 1
    st.session_state[idx_key] = idx
    row = samples[idx % len(samples)]
    for spec in FIELDS[disease]:
        name = spec["name"]
        value = row.get(name)
        missing = value is None or (isinstance(value, float) and math.isnan(value))
        if spec["kind"] == "select":
            label = next((lbl for lbl, code in spec["options"].items()
                          if code is not None and not missing and float(code) == float(value)), None)
            if label is None and "Unknown" in spec["options"]:
                label = "Unknown"
            st.session_state[_key(disease, name)] = label
        else:
            zero_missing = spec.get("allow_unknown") and not missing and float(value) == 0
            if spec.get("allow_unknown"):
                st.session_state[_ukey(disease, name)] = bool(missing or zero_missing)
            if missing or zero_missing:
                st.session_state[_key(disease, name)] = None
            else:
                st.session_state[_key(disease, name)] = int(value) if spec["kind"] == "int" else float(value)
    for suffix in ("errors", "warnings", "result"):
        st.session_state.pop(f"{disease}_{suffix}", None)


def _prefill_from_profile(disease: str, user: dict) -> None:
    """Pre-fill age and sex from the profile once per session (FR-PRO-04)."""
    flag = f"{disease}_prefilled"
    if st.session_state.get(flag):
        return
    st.session_state[flag] = True
    age = age_from_dob(user.get("date_of_birth"))
    if disease in ("diabetes", "heart") and age and 1 <= age <= 120:
        k = _key(disease, "Age" if disease == "diabetes" else "age")
        st.session_state.setdefault(k, age)
    if disease == "heart" and user.get("gender") in ("Male", "Female"):
        st.session_state.setdefault(_key(disease, "sex"), user["gender"])


def _render_field(disease: str, spec: dict, errors: dict, warnings: dict) -> None:
    name = spec["name"]
    key = _key(disease, name)
    st.session_state.setdefault(key, None)
    label = spec["label"] + (f" ({spec['unit']})" if spec.get("unit") and spec["kind"] != "select" else "")
    if spec["kind"] == "select":
        st.selectbox(label, list(spec["options"].keys()), index=None, placeholder="Choose an option",
                     key=key, help=spec["help"])
    else:
        is_int = spec["kind"] == "int"
        st.number_input(label, value=None, key=key, help=spec["help"],
                        step=1 if is_int else float(spec.get("step", 0.1)),
                        format="%d" if is_int else spec.get("fmt", "%.2f"),
                        placeholder=f"{spec['min']:g} - {spec['max']:g}" if spec.get("min") is not None
                        and not spec.get("range_warning") else "Enter value")
        if spec.get("allow_unknown"):
            st.session_state.setdefault(_ukey(disease, name), False)
            st.checkbox("Unknown / not measured", key=_ukey(disease, name))
    if name in errors:
        st.caption(f":red[{errors[name]}]")
    elif name in warnings:
        st.caption(f":orange[{warnings[name]}]")


def render(disease: str) -> None:
    user = require_role("user")
    d = DISEASES[disease]
    page_header(f"{d['label']} prediction", INTRO[disease])

    meta = get_metadata(disease)
    if meta is None:
        st.error("This prediction model is not available right now. Ask the administrator to run "
                 "`python ml/train_models.py`, then reload the page.")
        st.stop()

    _prefill_from_profile(disease, user)
    errors = st.session_state.get(f"{disease}_errors", {})
    warnings = st.session_state.get(f"{disease}_warnings", {})

    b1, b2, b3, _ = st.columns([1.25, 1.25, 0.9, 1.6])
    b1.button("Load positive example", on_click=_load_sample, args=(disease, "positive"),
              help="Loads a dataset row labelled positive, for demonstration.", icon=":material/dataset:")
    b2.button("Load negative example", on_click=_load_sample, args=(disease, "negative"),
              help="Loads a dataset row labelled negative, for demonstration.", icon=":material/dataset:")
    b3.button("Clear form", on_click=_reset, args=(disease,), icon=":material/restart_alt:")

    groups: dict[str, list] = {}
    for spec in FIELDS[disease]:
        groups.setdefault(spec["group"], []).append(spec)
    ncols = 3 if disease == "parkinson" else 2

    with st.form(f"{disease}_form", border=True):
        for group, specs in groups.items():
            st.markdown(f"**{group}**")
            cols = st.columns(ncols)
            for i, spec in enumerate(specs):
                with cols[i % ncols]:
                    _render_field(disease, spec, errors, warnings)
        submitted = st.form_submit_button("Run prediction", type="primary", icon=":material/play_arrow:")

    if errors:
        st.error(f"{len(errors)} field{'s' if len(errors) > 1 else ''} need attention. The model did not run; "
                 "fix the fields marked in red.")

    if submitted:
        from utils.validation import validate_prediction

        raw = {s["name"]: st.session_state.get(_key(disease, s["name"])) for s in FIELDS[disease]}
        unknown = {s["name"]: st.session_state.get(_ukey(disease, s["name"]), False)
                   for s in FIELDS[disease] if s.get("allow_unknown")}
        clean, errs, warns = validate_prediction(disease, raw, unknown, meta.get("feature_stats"))
        st.session_state[f"{disease}_errors"] = errs
        st.session_state[f"{disease}_warnings"] = warns
        st.session_state.pop(f"{disease}_result", None)
        if not errs:
            try:
                out = predict(disease, clean)
            except ModelUnavailable:
                st.error("The model could not produce a result. The problem has been logged; please try again "
                         "later or contact the administrator.")
                st.stop()
            pred_id, saved = None, True
            try:
                pred_id = q.insert_prediction(user["user_id"], user["patient_id"], disease, clean, out["label"],
                                              out["probability"], out["model_name"], out["model_version"])
            except (DatabaseUnavailable, Exception):  # noqa: BLE001
                logger.exception("Could not save prediction")
                saved = False
            st.session_state[f"{disease}_result"] = {**out, "prediction_id": pred_id, "saved": saved,
                                                     "inputs": clean}
        st.rerun()

    result = st.session_state.get(f"{disease}_result")
    if result:
        st.subheader("Result", anchor=False)
        record = q.get_prediction(result["prediction_id"], owner_user_id=user["user_id"]) \
            if result["prediction_id"] else None
        result_readout(disease, result["label"], result["probability"], result["model_name"],
                       result["model_version"], result["prediction_id"],
                       fmt_dt(record["created_at"]) if record else None)
        disclaimer(full=True)
        if not result["saved"]:
            st.warning("The result is shown above but it could not be saved to your history because the database "
                       "was not reachable.")
        if warnings:
            st.warning("Some values were outside the training range, so this estimate is less reliable: "
                       + ", ".join(warnings.keys()))

        a1, a2, _ = st.columns([1.2, 1.2, 2])
        with a1:
            if record:
                pdf_button(record, key=f"{disease}_result_pdf", primary=True)
        with a2:
            if st.button("Open risk factor analysis", icon=":material/analytics:"):
                st.session_state["risk_prediction_id"] = result["prediction_id"]
                st.session_state["risk_disease"] = disease
                st.switch_page("pages/user/risk_analysis.py")

        left, right = st.columns([1.75, 1], gap="large")
        with left:
            st.markdown("**Your values beside the dataset**")
            table = inputs_table(disease, result["inputs"])
            st.dataframe(table, hide_index=True, width="stretch", height=36 * (len(table) + 1) + 4)
            st.caption(TABLE_NOTE)
        with right:
            st.markdown("**General health information**")
            recommendations_block(q.get_recommendations(disease, result["label"]))
