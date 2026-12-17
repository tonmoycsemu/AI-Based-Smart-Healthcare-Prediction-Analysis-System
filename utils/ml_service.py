"""Loading the saved Joblib pipelines and running inference (FR-PRED-03, -04, -09, -11)."""
from __future__ import annotations

import logging

import joblib
import numpy as np
import pandas as pd
import sklearn
import streamlit as st

from config import MODELS_DIR

logger = logging.getLogger("healthcare.ml")


class ModelUnavailable(Exception):
    """The model file is missing or could not be loaded."""


@st.cache_resource(show_spinner=False)
def load_bundle(disease: str) -> dict:
    """Load and cache ``{"pipeline", "metadata"}`` for the active model of a disease."""
    path = MODELS_DIR / f"{disease}_pipeline.joblib"
    if not path.exists():
        logger.error("Model file missing: %s", path)
        raise ModelUnavailable(f"Model file not found: {path.name}")
    try:
        bundle = joblib.load(path)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Could not load model %s", path)
        raise ModelUnavailable(str(exc)) from exc
    trained_with = bundle["metadata"].get("sklearn_version")
    if trained_with and trained_with != sklearn.__version__:
        logger.warning("Model %s trained with scikit-learn %s but running %s", disease, trained_with,
                       sklearn.__version__)
    return bundle


def get_metadata(disease: str) -> dict | None:
    try:
        return load_bundle(disease)["metadata"]
    except ModelUnavailable:
        return None


def predict(disease: str, values: dict) -> dict:
    """Run the full pipeline on validated values. ``None`` values become NaN and are imputed."""
    bundle = load_bundle(disease)
    meta = bundle["metadata"]
    features = meta["feature_list"]
    row = {f: (np.nan if values.get(f) is None else float(values[f])) for f in features}
    X = pd.DataFrame([row], columns=features)
    try:
        proba = float(bundle["pipeline"].predict_proba(X)[0, 1])
    except Exception as exc:  # noqa: BLE001
        logger.exception("Inference failed for %s", disease)
        raise ModelUnavailable(str(exc)) from exc
    return {
        "label": int(proba >= 0.5),
        "probability": proba,
        "model_name": meta["model_name"],
        "model_version": meta["model_version"],
    }


def models_status() -> dict[str, bool]:
    status = {}
    for d in ("diabetes", "heart", "parkinson"):
        try:
            load_bundle(d)
            status[d] = True
        except ModelUnavailable:
            status[d] = False
    return status
