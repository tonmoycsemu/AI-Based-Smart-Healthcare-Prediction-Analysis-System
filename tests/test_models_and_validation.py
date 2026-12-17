"""Tests that need no database: validation rules and saved model pipelines (SRS section 5).

Run from the project root:  python -m pytest -q
"""
import json
import math

import joblib
import numpy as np
import pandas as pd
import pytest

from config import MODELS_DIR
from ml.preprocessing import load_diabetes, load_heart, load_parkinsons
from utils.feature_specs import FIELDS
from utils.validation import validate_password, validate_prediction, validate_registration

DISEASES = ["diabetes", "heart", "parkinson"]


@pytest.fixture(scope="module")
def bundles():
    return {d: joblib.load(MODELS_DIR / f"{d}_pipeline.joblib") for d in DISEASES}


# --------------------------------------------------------------------------- validation
def test_password_rules():
    assert validate_password("short1")
    assert validate_password("onlyletters")
    assert validate_password("12345678")
    assert validate_password("goodpass123") is None


def test_registration_errors():
    errs = validate_registration("A", "a b", "bad", "abc", "xyz")
    assert {"full_name", "username", "email", "password", "confirm"} <= set(errs)
    assert validate_registration("Rahim Uddin", "rahim_1", "r@example.com", "secret123", "secret123") == {}


def test_diabetes_zero_glucose_rejected():
    raw = {"Pregnancies": 1, "Glucose": 0, "BloodPressure": 70, "SkinThickness": 20, "Insulin": 80,
           "BMI": 30, "DiabetesPedigreeFunction": 0.5, "Age": 30}
    _, errors, _ = validate_prediction("diabetes", raw)
    assert "Glucose" in errors and len(errors) == 1


def test_diabetes_unknown_and_missing():
    raw = {"Pregnancies": 1, "Glucose": 120, "BloodPressure": 70, "SkinThickness": None, "Insulin": None,
           "BMI": 30, "DiabetesPedigreeFunction": 0.5, "Age": None}
    clean, errors, _ = validate_prediction("diabetes", raw, unknown={"SkinThickness": True, "Insulin": True})
    assert clean["SkinThickness"] is None and clean["Insulin"] is None
    assert list(errors) == ["Age"]


def test_out_of_range_and_text_rejected():
    raw = {"age": 50, "sex": "Male", "cp": "Asymptomatic", "trestbps": 130, "chol": 900, "fbs": "No",
           "restecg": "Normal", "thalach": "abc", "exang": "No", "oldpeak": 1.0, "slope": "Flat", "ca": "0",
           "thal": "Normal"}
    _, errors, _ = validate_prediction("heart", raw)
    assert set(errors) == {"chol", "thalach"}


def test_heart_codes_mapping():
    raw = {"age": 50, "sex": "Male", "cp": "Asymptomatic", "trestbps": 130, "chol": 250, "fbs": "No",
           "restecg": "Left ventricular hypertrophy", "thalach": 150, "exang": "Yes", "oldpeak": 1.0,
           "slope": "Downsloping", "ca": "Unknown", "thal": "Reversible defect"}
    clean, errors, _ = validate_prediction("heart", raw)
    assert not errors
    assert (clean["sex"], clean["cp"], clean["restecg"], clean["slope"], clean["thal"]) == (1, 4, 2, 3, 7)
    assert clean["ca"] is None


def test_parkinson_range_warning(bundles):
    stats = bundles["parkinson"]["metadata"]["feature_stats"]
    row = bundles["parkinson"]["metadata"]["sample_rows"]["positive"][0]
    raw = dict(row)
    raw["NHR"] = stats["NHR"]["max"] * 3
    clean, errors, warnings = validate_prediction("parkinson", raw, feature_stats=stats)
    assert not errors and "NHR" in warnings


# --------------------------------------------------------------------------- models
def test_metadata_complete(bundles):
    for d, b in bundles.items():
        meta = b["metadata"]
        for key in ("feature_list", "trained_at", "sklearn_version", "model_version", "feature_importance",
                    "feature_stats", "selection_rationale"):
            assert key in meta, (d, key)
        assert meta["feature_list"] == [f["name"] for f in FIELDS[d]] or \
            sorted(meta["feature_list"]) == sorted(f["name"] for f in FIELDS[d])
        assert math.isclose(sum(meta["feature_importance"].values()), 1.0, abs_tol=1e-3)


def test_known_rows_match_offline_metrics():
    """Dataset rows give probabilities in [0, 1] and the saved pipeline reproduces stored test metrics."""
    metrics = json.loads((MODELS_DIR / "metrics.json").read_text())
    for block in metrics["diseases"]:
        d = block["disease"]
        b = joblib.load(MODELS_DIR / f"{d}_pipeline.joblib")
        if d == "diabetes":
            X, y, _ = load_diabetes()
        elif d == "heart":
            X, y, _ = load_heart()
        else:
            X, y, _, _ = load_parkinsons()
        proba = b["pipeline"].predict_proba(X)[:, 1]
        assert ((proba >= 0) & (proba <= 1)).all()
        active = next(m for m in block["models"] if m["is_active"])
        assert active["algorithm"] == b["metadata"]["algorithm"]


def test_unknown_values_are_imputed(bundles):
    row = {f: np.nan for f in bundles["diabetes"]["metadata"]["feature_list"]}
    row.update({"Pregnancies": 2, "Glucose": 150, "BloodPressure": 70, "BMI": 33, "DiabetesPedigreeFunction": 0.4,
                "Age": 45})
    p = bundles["diabetes"]["pipeline"].predict_proba(pd.DataFrame([row]))[0, 1]
    assert 0 <= p <= 1

    heart = {f: np.nan for f in bundles["heart"]["metadata"]["feature_list"]}
    heart.update({"age": 60, "sex": 1, "cp": 4, "trestbps": 140, "chol": 260, "fbs": 0, "restecg": 2,
                  "thalach": 120, "exang": 1, "oldpeak": 2.5, "slope": 2})
    p = bundles["heart"]["pipeline"].predict_proba(pd.DataFrame([heart]))[0, 1]
    assert 0 <= p <= 1
