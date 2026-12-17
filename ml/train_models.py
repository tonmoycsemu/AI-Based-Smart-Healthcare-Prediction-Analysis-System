"""Offline machine-learning workflow (FR-ML-01 .. FR-ML-13).

For each disease dataset this script:

1. loads and cleans the data and records every cleaning decision;
2. runs exploratory checks (types, class balance, missing values, duplicates,
   ranges, IQR outliers) and a feature-selection analysis (correlation,
   Random Forest importance, SelectKBest, RFE);
3. makes a stratified 80:20 split with a fixed seed (subject-wise for Parkinson's);
4. tunes Logistic Regression, Random Forest, SVM and Decision Tree with
   cross-validation on the training data only (group-aware for Parkinson's);
5. evaluates every model on the held-out test set and against a majority-class baseline;
6. selects the active model from cross-validated F1, recall, ROC-AUC and stability
   (the test set is never used for selection);
7. saves every pipeline with Joblib plus metadata, writes metrics JSON and figures,
   and stores the results in the ``model_metrics`` and ``datasets`` tables.

Run from the project root:

    python ml/train_models.py            # train + write results to MySQL
    python ml/train_models.py --no-db    # train only (results saved to models/metrics.json)
    python ml/train_models.py --db-only  # load an existing models/metrics.json into MySQL
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import joblib  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sklearn  # noqa: E402
from sklearn.compose import ColumnTransformer  # noqa: E402
from sklearn.dummy import DummyClassifier  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.feature_selection import RFE, SelectKBest, f_classif  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.inspection import permutation_importance  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    accuracy_score, confusion_matrix, f1_score, precision_score, recall_score,
    roc_auc_score, roc_curve,
)
from sklearn.model_selection import (  # noqa: E402
    GridSearchCV, StratifiedGroupKFold, StratifiedKFold, train_test_split,
)
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler  # noqa: E402
from sklearn.svm import SVC  # noqa: E402
from sklearn.tree import DecisionTreeClassifier  # noqa: E402

from config import ALL_MODELS_DIR, FIGURES_DIR, MODELS_DIR, REPORTS_DIR, TIMEZONE  # noqa: E402
from ml.preprocessing import (  # noqa: E402
    DATASET_FILES, HEART_BINARY, HEART_CATEGORICAL, HEART_NUMERIC, load_diabetes,
    load_heart, load_parkinsons, zero_to_nan,
)

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

SEED = 42
MODEL_VERSION = "1.0"
ALGORITHMS = ["Logistic Regression", "Random Forest", "Support Vector Machine", "Decision Tree"]
ALGO_SLUG = {
    "Logistic Regression": "logistic_regression",
    "Random Forest": "random_forest",
    "Support Vector Machine": "svm",
    "Decision Tree": "decision_tree",
}
IMPORTANCE_METHOD = {
    "Logistic Regression": "Absolute standardised coefficients",
    "Random Forest": "Impurity-based (mean decrease in Gini)",
    "Support Vector Machine": "Permutation importance (ROC-AUC drop, computed offline)",
    "Decision Tree": "Impurity-based (mean decrease in Gini)",
}
DISEASE_LABEL = {"diabetes": "Diabetes", "heart": "Heart Disease", "parkinson": "Parkinson's Disease"}


def now_local() -> datetime:
    return datetime.now(ZoneInfo(TIMEZONE)).replace(tzinfo=None, microsecond=0)


# ---------------------------------------------------------------------------
# Pipelines and hyper-parameter grids
# ---------------------------------------------------------------------------
def make_classifier(name: str):
    if name == "Logistic Regression":
        return LogisticRegression(max_iter=5000, random_state=SEED)
    if name == "Random Forest":
        return RandomForestClassifier(n_estimators=300, random_state=SEED, n_jobs=-1)
    if name == "Support Vector Machine":
        return SVC(probability=True, random_state=SEED)  # A-6: probability enabled
    if name == "Decision Tree":
        return DecisionTreeClassifier(random_state=SEED)
    raise ValueError(name)


def make_preprocessor(disease: str) -> list:
    """Return the preprocessing steps of the pipeline (fitted on training data only)."""
    if disease == "diabetes":
        return [
            ("zero_to_nan", FunctionTransformer(zero_to_nan, feature_names_out="one-to-one")),
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    if disease == "heart":
        ct = ColumnTransformer([
            ("num", Pipeline([("imputer", SimpleImputer(strategy="median")),
                              ("scaler", StandardScaler())]), HEART_NUMERIC),
            ("bin", SimpleImputer(strategy="most_frequent"), HEART_BINARY),
            ("cat", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")),
                              ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]),
             HEART_CATEGORICAL),
        ])
        return [("preprocess", ct)]
    if disease == "parkinson":
        return [("scaler", StandardScaler()), ("selector", SelectKBest(score_func=f_classif))]
    raise ValueError(disease)


def param_grid(name: str, disease: str) -> dict:
    cw = [None, "balanced"]
    if name == "Logistic Regression":
        grid = {"clf__C": [0.01, 0.1, 1, 10], "clf__class_weight": cw}
    elif name == "Random Forest":
        grid = {"clf__max_depth": [None, 4, 8], "clf__min_samples_leaf": [1, 3, 5],
                "clf__class_weight": cw}
    elif name == "Support Vector Machine":
        grid = {"clf__C": [0.1, 1, 10, 50], "clf__gamma": ["scale", 0.01, 0.1],
                "clf__class_weight": cw}
    else:
        grid = {"clf__max_depth": [3, 4, 5, 6, 8, None], "clf__min_samples_leaf": [1, 5, 10],
                "clf__criterion": ["gini", "entropy"], "clf__class_weight": cw}
    if disease == "parkinson":
        grid["selector__k"] = [8, 12, "all"]
    return grid


def build_pipeline(name: str, disease: str) -> Pipeline:
    return Pipeline(make_preprocessor(disease) + [("clf", make_classifier(name))])


# ---------------------------------------------------------------------------
# EDA and feature selection analysis
# ---------------------------------------------------------------------------
def eda_summary(disease: str, X: pd.DataFrame, y: pd.Series, raw: pd.DataFrame) -> dict:
    q1, q3 = X.quantile(0.25), X.quantile(0.75)
    iqr = q3 - q1
    outliers = ((X < q1 - 1.5 * iqr) | (X > q3 + 1.5 * iqr)).sum()
    return {
        "rows": int(len(X)),
        "features": int(X.shape[1]),
        "dtypes": {c: str(t) for c, t in raw.dtypes.items()},
        "class_distribution": {str(k): int(v) for k, v in y.value_counts().sort_index().items()},
        "positive_rate": round(float(y.mean()), 4),
        "missing_after_cleaning": {c: int(v) for c, v in X.isna().sum().items() if v},
        "iqr_outliers": {c: int(v) for c, v in outliers.items() if v},
        "ranges": {c: [round(float(X[c].min()), 6), round(float(X[c].max()), 6)] for c in X.columns},
        "outlier_decision": "Outliers flagged with the 1.5*IQR rule were kept: they are plausible "
                            "measurements, the datasets are small, and scaling/tree models are robust to them.",
    }


def feature_selection_analysis(disease: str, X_train: pd.DataFrame, y_train: pd.Series) -> pd.DataFrame:
    """Correlation, RF importance, SelectKBest F-scores and RFE ranking (training data only)."""
    if disease == "diabetes":
        Xp = zero_to_nan(X_train)
    else:
        Xp = X_train.copy()
    Xp = Xp.fillna(Xp.median(numeric_only=True))
    Xs = pd.DataFrame(StandardScaler().fit_transform(Xp), columns=Xp.columns)
    corr = Xp.corrwith(y_train)
    rf = RandomForestClassifier(n_estimators=300, random_state=SEED, n_jobs=-1).fit(Xp, y_train)
    kbest = SelectKBest(f_classif, k="all").fit(Xs, y_train)
    rfe = RFE(LogisticRegression(max_iter=5000), n_features_to_select=max(1, Xp.shape[1] // 2)).fit(Xs, y_train)
    out = pd.DataFrame({
        "feature": Xp.columns,
        "correlation_with_target": corr.values.round(4),
        "rf_importance": rf.feature_importances_.round(4),
        "selectkbest_f_score": np.round(kbest.scores_, 3),
        "rfe_rank": rfe.ranking_,
    }).sort_values("rf_importance", ascending=False)
    return out


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
def evaluate(model, X_test, y_test) -> dict:
    proba = model.predict_proba(X_test)[:, 1]
    pred = (proba >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_test, pred, labels=[0, 1]).ravel()
    try:
        auc = roc_auc_score(y_test, proba)
        fpr, tpr, _ = roc_curve(y_test, proba)
        roc = {"fpr": [round(float(v), 4) for v in fpr], "tpr": [round(float(v), 4) for v in tpr]}
    except ValueError:
        auc, roc = None, None
    return {
        "accuracy": accuracy_score(y_test, pred),
        "precision": precision_score(y_test, pred, zero_division=0),
        "recall": recall_score(y_test, pred, zero_division=0),
        "f1": f1_score(y_test, pred, zero_division=0),
        "roc_auc": auc,
        "specificity": tn / (tn + fp) if (tn + fp) else 0.0,
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "roc_curve": roc,
    }


def encoded_to_original(name: str) -> str:
    """Map a transformed feature name back to the original dataset column."""
    if "__" in name:
        group, rest = name.split("__", 1)
        if group == "cat":
            return rest.rsplit("_", 1)[0]
        return rest
    return name


def feature_importance(algorithm: str, pipeline: Pipeline, features: list[str], X_test, y_test) -> dict:
    """Model-derived importance aggregated to the original features (FR-RSK-02)."""
    clf = pipeline.named_steps["clf"]
    if algorithm == "Support Vector Machine":
        result = permutation_importance(pipeline, X_test, y_test, scoring="roc_auc",
                                        n_repeats=20, random_state=SEED, n_jobs=-1)
        raw = dict(zip(features, np.clip(result.importances_mean, 0, None)))
    else:
        names = pipeline[:-1].get_feature_names_out()
        values = np.abs(clf.coef_[0]) if algorithm == "Logistic Regression" else clf.feature_importances_
        raw = {f: 0.0 for f in features}
        for n, v in zip(names, values):
            raw[encoded_to_original(str(n))] += float(v)
    total = sum(raw.values()) or 1.0
    return {f: round(float(raw.get(f, 0.0)) / total, 5) for f in features}


def feature_stats(X: pd.DataFrame, y: pd.Series, disease: str) -> dict:
    """Per-feature statistics shown beside user inputs (FR-DIA-05, FR-RSK-04, FR-PAR-03)."""
    Xc = zero_to_nan(X) if disease == "diabetes" else X
    stats = {}
    for c in Xc.columns:
        col = Xc[c]
        lo, hi = float(col.min()), float(col.max())
        margin = 0.25 * (hi - lo)
        stats[c] = {
            "mean": round(float(col.mean()), 5), "median": round(float(col.median()), 5),
            "min": round(lo, 6), "max": round(hi, 6),
            "q25": round(float(col.quantile(0.25)), 5), "q75": round(float(col.quantile(0.75)), 5),
            "mean_positive": round(float(col[y == 1].mean()), 5),
            "mean_negative": round(float(col[y == 0].mean()), 5),
            "warn_min": round(lo - margin, 6), "warn_max": round(hi + margin, 6),
        }
    return stats


# ---------------------------------------------------------------------------
# Figures for documentation
# ---------------------------------------------------------------------------
def save_figures(disease: str, results: list[dict], X: pd.DataFrame, y: pd.Series) -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    label = DISEASE_LABEL[disease]

    fig, ax = plt.subplots(figsize=(4.5, 3.2))
    counts = y.value_counts().sort_index()
    ax.bar(["Negative (0)", "Positive (1)"], counts.values, color=["#7FB7BE", "#D1495B"])
    ax.set_title(f"{label}: class distribution")
    for i, v in enumerate(counts.values):
        ax.text(i, v, str(v), ha="center", va="bottom")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / f"{disease}_class_distribution.png", dpi=130)
    plt.close(fig)

    corr = (zero_to_nan(X) if disease == "diabetes" else X).assign(target=y.values).corr()
    fig, ax = plt.subplots(figsize=(max(5, len(corr) * 0.42), max(4, len(corr) * 0.38)))
    im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr)), corr.columns, rotation=90, fontsize=7)
    ax.set_yticks(range(len(corr)), corr.columns, fontsize=7)
    fig.colorbar(im, ax=ax, fraction=0.046)
    ax.set_title(f"{label}: correlation matrix")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / f"{disease}_correlation.png", dpi=130)
    plt.close(fig)

    metrics = ["accuracy", "precision", "recall", "f1", "roc_auc"]
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    width = 0.2
    for i, r in enumerate(results):
        vals = [r["test"][m] or 0 for m in metrics]
        ax.bar(np.arange(len(metrics)) + i * width, vals, width, label=r["algorithm"])
    ax.set_xticks(np.arange(len(metrics)) + 1.5 * width, ["Accuracy", "Precision", "Recall", "F1", "ROC-AUC"])
    ax.set_ylim(0, 1.05)
    ax.set_title(f"{label}: test-set comparison of algorithms")
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / f"{disease}_model_comparison.png", dpi=130)
    plt.close(fig)

    fig, axes = plt.subplots(1, 4, figsize=(12, 3))
    for ax, r in zip(axes, results):
        t = r["test"]
        cm = np.array([[t["tn"], t["fp"]], [t["fn"], t["tp"]]])
        ax.imshow(cm, cmap="Blues")
        for (i, j), v in np.ndenumerate(cm):
            ax.text(j, i, str(v), ha="center", va="center", fontsize=11)
        ax.set_xticks([0, 1], ["Pred 0", "Pred 1"])
        ax.set_yticks([0, 1], ["True 0", "True 1"])
        ax.set_title(r["algorithm"], fontsize=9)
    fig.suptitle(f"{label}: confusion matrices (test set)")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / f"{disease}_confusion_matrices.png", dpi=130)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Training per disease
# ---------------------------------------------------------------------------
def train_disease(disease: str, cleaning_log: list) -> dict:
    print(f"\n=== {DISEASE_LABEL[disease]} ===")
    groups = None
    if disease == "diabetes":
        X, y, raw = load_diabetes(cleaning_log)
    elif disease == "heart":
        X, y, raw = load_heart(cleaning_log)
    else:
        X, y, groups, raw = load_parkinsons(cleaning_log)
    features = list(X.columns)
    eda = eda_summary(disease, X, y, raw)

    # ---- 80:20 split (FR-ML-06) ---------------------------------------
    if groups is None:
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, stratify=y, random_state=SEED)
        g_train = None
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
        split_note = "Stratified 80:20 split (random_state=42); 5-fold stratified CV on the training set."
    else:
        sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
        train_idx, test_idx = next(sgkf.split(X, y, groups))
        X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
        y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]
        g_train = groups.iloc[train_idx]
        assert set(groups.iloc[train_idx]).isdisjoint(set(groups.iloc[test_idx]))
        cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
        split_note = (f"Subject-wise stratified split: {groups.iloc[train_idx].nunique()} subjects for training, "
                      f"{groups.iloc[test_idx].nunique()} different subjects for testing; "
                      "5-fold stratified group CV on the training set.")
    print(f"  train={len(X_train)} test={len(X_test)}  {split_note}")

    fs = feature_selection_analysis(disease, X_train, y_train)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    fs.to_csv(REPORTS_DIR / f"feature_selection_{disease}.csv", index=False)

    # ---- Baseline (NFR-ML-02) ------------------------------------------
    baseline = DummyClassifier(strategy="most_frequent").fit(X_train, y_train)
    base_eval = evaluate(baseline, X_test, y_test)

    # ---- Train the four algorithms -------------------------------------
    scoring = {"f1": "f1", "recall": "recall", "roc_auc": "roc_auc", "accuracy": "accuracy",
               "precision": "precision"}
    results = []
    for algo in ALGORITHMS:
        search = GridSearchCV(build_pipeline(algo, disease), param_grid(algo, disease), scoring=scoring,
                              refit="f1", cv=cv, n_jobs=-1, error_score="raise")
        fit_kwargs = {"groups": g_train} if g_train is not None else {}
        search.fit(X_train, y_train, **fit_kwargs)
        i = search.best_index_
        cvr = search.cv_results_
        cv_metrics = {
            "f1_mean": float(cvr["mean_test_f1"][i]), "f1_std": float(cvr["std_test_f1"][i]),
            "recall_mean": float(cvr["mean_test_recall"][i]),
            "roc_auc_mean": float(cvr["mean_test_roc_auc"][i]),
            "accuracy_mean": float(cvr["mean_test_accuracy"][i]),
            "precision_mean": float(cvr["mean_test_precision"][i]),
        }
        # Selection score uses cross-validation on training data only (FR-ML-10, NFR-ML-01)
        selection = (cv_metrics["f1_mean"] + cv_metrics["recall_mean"] + cv_metrics["roc_auc_mean"]) / 3 \
            - 0.5 * cv_metrics["f1_std"]
        model = search.best_estimator_
        test_eval = evaluate(model, X_test, y_test)
        importance = feature_importance(algo, model, features, X_test, y_test)
        model_file = f"models/all_models/{disease}_{ALGO_SLUG[algo]}.joblib"
        best_params = {k.replace("clf__", "").replace("selector__", "selector_"): (v if v is not None else "None")
                       for k, v in search.best_params_.items()}
        results.append({
            "algorithm": algo, "model": model, "best_params": best_params, "cv": cv_metrics,
            "selection_score": selection, "test": test_eval, "importance": importance,
            "model_file": model_file,
        })
        print(f"  {algo:<24} CV-F1={cv_metrics['f1_mean']:.3f}±{cv_metrics['f1_std']:.3f} "
              f"CV-recall={cv_metrics['recall_mean']:.3f} CV-AUC={cv_metrics['roc_auc_mean']:.3f} | "
              f"test acc={test_eval['accuracy']:.3f} f1={test_eval['f1']:.3f} "
              f"auc={(test_eval['roc_auc'] or 0):.3f}  sel={selection:.3f}")

    best = max(results, key=lambda r: r["selection_score"])
    trained_at = now_local()
    print(f"  -> active model: {best['algorithm']}")

    stats = feature_stats(X, y, disease)
    samples_pos = X[y == 1].sample(min(5, int((y == 1).sum())), random_state=SEED)
    samples_neg = X[y == 0].sample(min(5, int((y == 0).sum())), random_state=SEED)

    rationale = (
        f"{best['algorithm']} was selected because it achieved the highest selection score "
        f"({best['selection_score']:.3f}) = mean of cross-validated F1 ({best['cv']['f1_mean']:.3f}), "
        f"recall ({best['cv']['recall_mean']:.3f}) and ROC-AUC ({best['cv']['roc_auc_mean']:.3f}) minus "
        f"0.5 x CV F1 standard deviation ({best['cv']['f1_std']:.3f}). Selection used only the training "
        "data; the test set was used once for the final report."
    )

    # ---- Save pipelines (FR-ML-11) --------------------------------------
    ALL_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    for r in results:
        r_meta = {
            "disease": disease, "algorithm": r["algorithm"], "feature_list": features,
            "trained_at": trained_at.isoformat(), "sklearn_version": sklearn.__version__,
            "model_version": f"v{MODEL_VERSION}-{trained_at:%Y%m%d}", "best_params": r["best_params"],
        }
        joblib.dump({"pipeline": r["model"], "metadata": r_meta}, ROOT / r["model_file"])

    metadata = {
        "disease": disease,
        "disease_label": DISEASE_LABEL[disease],
        "algorithm": best["algorithm"],
        "model_name": best["algorithm"],
        "model_version": f"v{MODEL_VERSION}-{trained_at:%Y%m%d}",
        "feature_list": features,
        "trained_at": trained_at.isoformat(),
        "sklearn_version": sklearn.__version__,
        "best_params": best["best_params"],
        "test_metrics": {k: v for k, v in best["test"].items() if k != "roc_curve"},
        "cv_metrics": best["cv"],
        "selection_score": best["selection_score"],
        "selection_rationale": rationale,
        "feature_importance": best["importance"],
        "importance_method": IMPORTANCE_METHOD[best["algorithm"]],
        "feature_stats": stats,
        "sample_rows": {"positive": samples_pos.to_dict(orient="records"),
                        "negative": samples_neg.to_dict(orient="records")},
        "split_note": split_note,
        "dataset": {"rows": eda["rows"], "features": eda["features"],
                    "class_distribution": eda["class_distribution"],
                    "file": str(DATASET_FILES[disease].relative_to(ROOT))},
    }
    joblib.dump({"pipeline": best["model"], "metadata": metadata}, MODELS_DIR / f"{disease}_pipeline.joblib")
    (MODELS_DIR / f"{disease}_metadata.json").write_text(json.dumps(metadata, indent=2, default=str))

    save_figures(disease, results, X, y)

    return {
        "disease": disease,
        "eda": eda,
        "split_note": split_note,
        "train_size": int(len(X_train)), "test_size": int(len(X_test)),
        "feature_selection": fs.to_dict(orient="records"),
        "baseline": {k: v for k, v in base_eval.items()},
        "active_algorithm": best["algorithm"],
        "selection_rationale": rationale,
        "trained_at": trained_at.isoformat(),
        "models": [{
            "algorithm": r["algorithm"], "best_params": r["best_params"], "cv": r["cv"],
            "selection_score": r["selection_score"], "test": r["test"], "importance": r["importance"],
            "model_file": r["model_file"], "is_active": r is best,
        } for r in results],
    }


# ---------------------------------------------------------------------------
# Database export (FR-ML-12, FR-MPM-04)
# ---------------------------------------------------------------------------
def r4(v):
    return None if v is None else round(float(v), 4)


def write_to_db(summary: dict) -> None:
    from db.connection import transaction

    with transaction() as cur:
        for d in summary["diseases"]:
            disease = d["disease"]
            eda = d["eda"]
            cur.execute(
                "UPDATE datasets SET row_count=%s, feature_count=%s, class_distribution=%s, updated_at=%s "
                "WHERE disease_category=%s",
                (eda["rows"], eda["features"], json.dumps(eda["class_distribution"]),
                 now_local(), disease),
            )
            cur.execute("SELECT dataset_id FROM datasets WHERE disease_category=%s", (disease,))
            row = cur.fetchone()
            if not row:
                raise RuntimeError(f"No datasets row for '{disease}'. Import db/schema.sql first.")
            dataset_id = row["dataset_id"]
            cur.execute("DELETE FROM model_metrics WHERE disease=%s", (disease,))
            trained_at = datetime.fromisoformat(d["trained_at"])
            sql = (
                "INSERT INTO model_metrics (dataset_id, disease, algorithm, accuracy, precision_score, "
                "recall_score, f1_score, roc_auc, specificity, tn, fp, fn, tp, cv_mean_f1, cv_std_f1, "
                "cv_mean_recall, cv_mean_auc, selection_score, best_params, roc_curve, trained_at, "
                "model_file, is_active, is_baseline) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,"
                "%s,%s,%s,%s,%s,%s,%s,%s,%s)"
            )
            for m in d["models"]:
                t, cvm = m["test"], m["cv"]
                cur.execute(sql, (
                    dataset_id, disease, m["algorithm"], r4(t["accuracy"]), r4(t["precision"]),
                    r4(t["recall"]), r4(t["f1"]), r4(t["roc_auc"]), r4(t["specificity"]),
                    t["tn"], t["fp"], t["fn"], t["tp"], r4(cvm["f1_mean"]), r4(cvm["f1_std"]),
                    r4(cvm["recall_mean"]), r4(cvm["roc_auc_mean"]), r4(m["selection_score"]),
                    json.dumps(m["best_params"]), json.dumps(t["roc_curve"]), trained_at,
                    m["model_file"], int(m["is_active"]), 0,
                ))
            b = d["baseline"]
            cur.execute(sql, (
                dataset_id, disease, "Majority-class baseline", r4(b["accuracy"]), r4(b["precision"]),
                r4(b["recall"]), r4(b["f1"]), r4(b["roc_auc"]), r4(b["specificity"]),
                b["tn"], b["fp"], b["fn"], b["tp"], None, None, None, None, None, None, None,
                trained_at, None, 0, 1,
            ))
    print("Results written to the model_metrics and datasets tables.")


def write_markdown_report(summary: dict) -> None:
    lines = ["# Model Training and Evaluation Report", "",
             f"Generated: {summary['generated_at']}  |  scikit-learn {summary['sklearn_version']}  |  seed {SEED}", "",
             "## Data cleaning decisions", ""]
    lines += [f"- {c}" for c in summary["cleaning_log"]]
    for d in summary["diseases"]:
        e = d["eda"]
        lines += ["", f"## {DISEASE_LABEL[d['disease']]}", "",
                  f"- Rows: {e['rows']}, features: {e['features']}, class distribution: {e['class_distribution']} "
                  f"(positive rate {e['positive_rate']:.1%})",
                  f"- Missing values after cleaning (imputed in pipeline): {e['missing_after_cleaning'] or 'none'}",
                  f"- IQR outliers per feature: {e['iqr_outliers'] or 'none'}. {e['outlier_decision']}",
                  f"- Split: {d['split_note']} (train {d['train_size']}, test {d['test_size']})", "",
                  "| Algorithm | CV F1 (mean±sd) | CV Recall | CV ROC-AUC | Test Acc | Test Prec | Test Recall | Test F1 | Test ROC-AUC | Selection | Active |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for m in d["models"]:
            t, c = m["test"], m["cv"]
            lines.append(
                f"| {m['algorithm']} | {c['f1_mean']:.3f}±{c['f1_std']:.3f} | {c['recall_mean']:.3f} | "
                f"{c['roc_auc_mean']:.3f} | {t['accuracy']:.3f} | {t['precision']:.3f} | {t['recall']:.3f} | "
                f"{t['f1']:.3f} | {(t['roc_auc'] or 0):.3f} | {m['selection_score']:.3f} | "
                f"{'Yes' if m['is_active'] else ''} |")
        b = d["baseline"]
        lines.append(f"| Majority-class baseline | - | - | - | {b['accuracy']:.3f} | {b['precision']:.3f} | "
                     f"{b['recall']:.3f} | {b['f1']:.3f} | {(b['roc_auc'] or 0.5):.3f} | - | |")
        lines += ["", f"**Selection rationale:** {d['selection_rationale']}", "",
                  f"Feature-selection analysis: `reports/feature_selection_{d['disease']}.csv`. "
                  "All dataset features are kept as model inputs (the forms require them); for Parkinson's, "
                  "SelectKBest is tuned inside the pipeline (k = 8, 12 or all)."]
    lines += ["", "## Limitations", "",
              "- Small datasets (768, 303 and 195 rows) give unstable estimates; see the CV standard deviations.",
              "- Pima data covers only female patients of Pima Indian heritage aged 21+; Cleveland data comes from one clinic; "
              "Parkinson's data has 32 subject IDs (the documentation states 31 people).",
              "- Probabilities are not clinically calibrated risk estimates.",
              "- Feature importance describes the model, not causation."]
    (REPORTS_DIR / "model_training_report.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-db", action="store_true", help="do not write results to MySQL")
    parser.add_argument("--db-only", action="store_true", help="only load models/metrics.json into MySQL")
    args = parser.parse_args()
    metrics_path = MODELS_DIR / "metrics.json"

    if args.db_only:
        write_to_db(json.loads(metrics_path.read_text()))
        return

    np.random.seed(SEED)
    cleaning_log: list[str] = []
    summary = {"generated_at": now_local().isoformat(), "sklearn_version": sklearn.__version__,
               "seed": SEED, "cleaning_log": cleaning_log, "diseases": []}
    for disease in ["diabetes", "heart", "parkinson"]:
        summary["diseases"].append(train_disease(disease, cleaning_log))

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(summary, indent=2, default=str))
    write_markdown_report(summary)
    print(f"\nSaved pipelines to {MODELS_DIR}, metrics to {metrics_path}, report to "
          f"{REPORTS_DIR / 'model_training_report.md'}")

    if not args.no_db:
        try:
            write_to_db(summary)
        except Exception as exc:  # noqa: BLE001
            print(f"\n[warning] Could not write results to MySQL ({exc}).\n"
                  "Start MySQL in XAMPP, import db/schema.sql, then run:  python ml/train_models.py --db-only")


if __name__ == "__main__":
    main()
