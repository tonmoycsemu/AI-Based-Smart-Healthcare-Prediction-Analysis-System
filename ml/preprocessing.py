"""Dataset loading and cleaning shared by the training script and the web application.

Every decision taken here is recorded in a ``cleaning_log`` list so that it can be
written to the EDA report (FR-ML-03).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import RAW_DIR

# ---------------------------------------------------------------------------
# Feature lists (exact column names of the downloaded files)
# ---------------------------------------------------------------------------
DIABETES_FEATURES = [
    "Pregnancies", "Glucose", "BloodPressure", "SkinThickness",
    "Insulin", "BMI", "DiabetesPedigreeFunction", "Age",
]
# In the Pima dataset a value of 0 in these columns is a missing-value placeholder.
DIABETES_ZERO_AS_MISSING = ["Glucose", "BloodPressure", "SkinThickness", "Insulin", "BMI"]

HEART_FEATURES = [
    "age", "sex", "cp", "trestbps", "chol", "fbs", "restecg",
    "thalach", "exang", "oldpeak", "slope", "ca", "thal",
]
HEART_NUMERIC = ["age", "trestbps", "chol", "thalach", "oldpeak", "ca"]
HEART_BINARY = ["sex", "fbs", "exang"]
HEART_CATEGORICAL = ["cp", "restecg", "slope", "thal"]

PARKINSON_FEATURES = [
    "MDVP:Fo(Hz)", "MDVP:Fhi(Hz)", "MDVP:Flo(Hz)",
    "MDVP:Jitter(%)", "MDVP:Jitter(Abs)", "MDVP:RAP", "MDVP:PPQ", "Jitter:DDP",
    "MDVP:Shimmer", "MDVP:Shimmer(dB)", "Shimmer:APQ3", "Shimmer:APQ5", "MDVP:APQ", "Shimmer:DDA",
    "NHR", "HNR", "RPDE", "DFA", "spread1", "spread2", "D2", "PPE",
]

FEATURES = {
    "diabetes": DIABETES_FEATURES,
    "heart": HEART_FEATURES,
    "parkinson": PARKINSON_FEATURES,
}

DATASET_FILES = {
    "diabetes": RAW_DIR / "diabetes" / "diabetes.csv",
    "heart": RAW_DIR / "heart_disease" / "processed.cleveland.data",
    "parkinson": RAW_DIR / "parkinsons" / "parkinsons.data",
}


def zero_to_nan(X):
    """Replace 0 with NaN in the Pima columns where 0 means 'not measured'.

    Used as the first step of the diabetes pipeline so that the web form and the
    training data are treated identically (FR-PRED-03).
    """
    X = pd.DataFrame(X, columns=DIABETES_FEATURES).copy()
    for col in DIABETES_ZERO_AS_MISSING:
        X[col] = X[col].replace(0, np.nan)
    return X


def load_diabetes(cleaning_log: list | None = None):
    """Return (X, y, raw_df) for the Pima Indians Diabetes dataset."""
    log = cleaning_log if cleaning_log is not None else []
    df = pd.read_csv(DATASET_FILES["diabetes"])
    n_dup = int(df.duplicated().sum())
    df = df.drop_duplicates().reset_index(drop=True)
    log.append(f"Diabetes: removed {n_dup} duplicate rows.")
    zero_counts = {c: int((df[c] == 0).sum()) for c in DIABETES_ZERO_AS_MISSING}
    log.append(
        "Diabetes: zero values treated as missing (imputed with the training-set median "
        f"inside the pipeline): {zero_counts}."
    )
    X = df[DIABETES_FEATURES].astype(float)
    y = df["Outcome"].astype(int)
    return X, y, df


def load_heart(cleaning_log: list | None = None):
    """Return (X, y, raw_df) for the processed Cleveland subset of UCI Heart Disease."""
    log = cleaning_log if cleaning_log is not None else []
    cols = HEART_FEATURES + ["num"]
    df = pd.read_csv(DATASET_FILES["heart"], header=None, names=cols, na_values="?")
    n_dup = int(df.duplicated().sum())
    df = df.drop_duplicates().reset_index(drop=True)
    log.append(f"Heart: removed {n_dup} duplicate rows.")
    missing = {c: int(v) for c, v in df.isna().sum().items() if v}
    log.append(
        f"Heart: '?' markers converted to missing values {missing}; 'ca' imputed with the median "
        "and 'thal' with the most frequent category inside the pipeline."
    )
    log.append("Heart: target 'num' (0-4) converted to binary: 0 = no disease, 1-4 = disease present.")
    X = df[HEART_FEATURES].astype(float)
    y = (df["num"] > 0).astype(int)
    return X, y, df


def subject_id(name: str) -> str:
    """Extract the subject identifier (e.g. 'S01') from a recording name 'phon_R01_S01_1'."""
    parts = str(name).split("_")
    return parts[2] if len(parts) >= 3 else str(name)


def load_parkinsons(cleaning_log: list | None = None):
    """Return (X, y, groups, raw_df) for the UCI Parkinson's dataset.

    ``groups`` holds the subject identifier so that splitting can be subject-wise.
    """
    log = cleaning_log if cleaning_log is not None else []
    df = pd.read_csv(DATASET_FILES["parkinson"])
    n_dup = int(df.duplicated(subset=PARKINSON_FEATURES).sum())
    df = df.drop_duplicates(subset=PARKINSON_FEATURES).reset_index(drop=True)
    groups = df["name"].map(subject_id)
    log.append(f"Parkinson's: removed {n_dup} duplicate recordings; no missing values found.")
    log.append(
        f"Parkinson's: {len(df)} recordings from {groups.nunique()} subject IDs; the train/test split "
        "and cross-validation are grouped by subject so no person appears in both sets."
    )
    X = df[PARKINSON_FEATURES].astype(float)
    y = df["status"].astype(int)
    return X, y, groups, df
