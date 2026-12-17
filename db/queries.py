"""All SQL used by the application, as parameterised queries (NFR-SEC-01).

Functions that serve users always filter by ``user_id`` so that a user can only
read their own rows (FR-HIS-03, NFR-SEC-03). Password hashes are only selected by
:func:`get_auth_record` and never returned to any page (FR-USR-05).
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta

from db.connection import execute, fetch_all, fetch_one, transaction
from utils.helpers import now_local

USER_PUBLIC_COLS = (
    "u.user_id, u.full_name, u.username, u.email, u.role, u.status, u.is_deleted, "
    "u.created_at, u.last_login_at"
)


# ---------------------------------------------------------------------------
# Users and authentication
# ---------------------------------------------------------------------------
def get_auth_record(identifier: str) -> dict | None:
    """Return the login record (including the password hash) by username or email."""
    return fetch_one(
        "SELECT user_id, full_name, username, email, password_hash, role, status, is_deleted, "
        "failed_attempts, locked_until FROM users WHERE username=%s OR email=%s LIMIT 1",
        (identifier, identifier.lower()),
    )


def get_password_hash(user_id: int) -> str | None:
    row = fetch_one("SELECT password_hash FROM users WHERE user_id=%s", (user_id,))
    return row["password_hash"] if row else None


def get_user(user_id: int) -> dict | None:
    return fetch_one(
        f"SELECT {USER_PUBLIC_COLS}, p.patient_id, p.date_of_birth, p.gender, p.phone "
        "FROM users u LEFT JOIN patients p ON p.user_id = u.user_id WHERE u.user_id=%s",
        (user_id,),
    )


def username_exists(username: str) -> bool:
    return fetch_one("SELECT 1 AS x FROM users WHERE username=%s", (username,)) is not None


def email_exists(email: str, exclude_user_id: int | None = None) -> bool:
    if exclude_user_id:
        row = fetch_one("SELECT 1 AS x FROM users WHERE email=%s AND user_id<>%s",
                        (email.lower(), exclude_user_id))
    else:
        row = fetch_one("SELECT 1 AS x FROM users WHERE email=%s", (email.lower(),))
    return row is not None


def create_user(full_name: str, username: str, email: str, password_hash: str,
                date_of_birth: date | None = None, gender: str | None = None,
                role: str = "user") -> int:
    """Create a user and the linked patient profile in one transaction (UC-01, A-1)."""
    now = now_local()
    with transaction() as cur:
        cur.execute(
            "INSERT INTO users (full_name, username, email, password_hash, role, status, created_at) "
            "VALUES (%s,%s,%s,%s,%s,'active',%s)",
            (full_name, username, email.lower(), password_hash, role, now),
        )
        user_id = cur.lastrowid
        cur.execute(
            "INSERT INTO patients (user_id, date_of_birth, gender, created_at) VALUES (%s,%s,%s,%s)",
            (user_id, date_of_birth, gender, now),
        )
    return user_id


def record_failed_login(user_id: int, attempts: int, locked_until: datetime | None) -> None:
    execute("UPDATE users SET failed_attempts=%s, locked_until=%s WHERE user_id=%s",
            (attempts, locked_until, user_id))


def record_successful_login(user_id: int) -> None:
    execute("UPDATE users SET failed_attempts=0, locked_until=NULL, last_login_at=%s WHERE user_id=%s",
            (now_local(), user_id))


def update_profile(user_id: int, full_name: str, email: str, date_of_birth: date | None,
                   gender: str | None, phone: str | None) -> None:
    now = now_local()
    with transaction() as cur:
        cur.execute("UPDATE users SET full_name=%s, email=%s, updated_at=%s WHERE user_id=%s",
                    (full_name, email.lower(), now, user_id))
        cur.execute(
            "UPDATE patients SET date_of_birth=%s, gender=%s, phone=%s, updated_at=%s WHERE user_id=%s",
            (date_of_birth, gender, phone or None, now, user_id),
        )


def update_password(user_id: int, password_hash: str) -> None:
    execute("UPDATE users SET password_hash=%s, updated_at=%s WHERE user_id=%s",
            (password_hash, now_local(), user_id))


def _user_filter(search: str, status: str, role: str = "user") -> tuple[str, list]:
    where, params = ["u.is_deleted=0", "u.role=%s"], [role]
    if search:
        where.append("(u.full_name LIKE %s OR u.username LIKE %s OR u.email LIKE %s)")
        like = f"%{search}%"
        params += [like, like, like]
    if status in ("active", "inactive"):
        where.append("u.status=%s")
        params.append(status)
    return " AND ".join(where), params


def list_users(search: str = "", status: str = "all", limit: int = 15, offset: int = 0) -> list[dict]:
    where, params = _user_filter(search, status)
    return fetch_all(
        f"SELECT {USER_PUBLIC_COLS}, (SELECT COUNT(*) FROM predictions pr WHERE pr.user_id=u.user_id) "
        f"AS prediction_count FROM users u WHERE {where} ORDER BY u.created_at DESC LIMIT %s OFFSET %s",
        params + [limit, offset],
    )


def count_users(search: str = "", status: str = "all") -> int:
    where, params = _user_filter(search, status)
    return fetch_one(f"SELECT COUNT(*) AS n FROM users u WHERE {where}", params)["n"]


def set_user_status(user_id: int, status: str) -> None:
    execute("UPDATE users SET status=%s, updated_at=%s WHERE user_id=%s AND role='user'",
            (status, now_local(), user_id))


def soft_delete_user(user_id: int) -> None:
    """Mark a user deleted and inactive; prediction history stays consistent (A-3)."""
    execute("UPDATE users SET is_deleted=1, status='inactive', deleted_at=%s WHERE user_id=%s AND role='user'",
            (now_local(), user_id))


# ---------------------------------------------------------------------------
# Patients
# ---------------------------------------------------------------------------
def get_patient_by_user(user_id: int) -> dict | None:
    return fetch_one("SELECT * FROM patients WHERE user_id=%s", (user_id,))


def list_patients(search: str = "", limit: int = 15, offset: int = 0) -> list[dict]:
    where, params = "u.is_deleted=0 AND u.role='user'", []
    if search:
        where += " AND u.full_name LIKE %s"
        params.append(f"%{search}%")
    return fetch_all(
        "SELECT p.patient_id, p.user_id, u.full_name, u.username, u.status, p.date_of_birth, p.gender, "
        "p.phone, p.created_at, COUNT(pr.prediction_id) AS prediction_count, "
        "MAX(pr.created_at) AS last_prediction_at "
        "FROM patients p JOIN users u ON u.user_id=p.user_id "
        "LEFT JOIN predictions pr ON pr.patient_id=p.patient_id "
        f"WHERE {where} GROUP BY p.patient_id ORDER BY u.full_name LIMIT %s OFFSET %s",
        params + [limit, offset],
    )


def count_patients(search: str = "") -> int:
    where, params = "u.is_deleted=0 AND u.role='user'", []
    if search:
        where += " AND u.full_name LIKE %s"
        params.append(f"%{search}%")
    return fetch_one(f"SELECT COUNT(*) AS n FROM patients p JOIN users u ON u.user_id=p.user_id WHERE {where}",
                     params)["n"]


# ---------------------------------------------------------------------------
# Predictions
# ---------------------------------------------------------------------------
def insert_prediction(user_id: int, patient_id: int, disease: str, inputs: dict, label: int,
                      probability: float | None, model_name: str, model_version: str) -> int:
    """Store a prediction atomically (FR-PRED-08, NFR-REL-02)."""
    with transaction() as cur:
        cur.execute(
            "INSERT INTO predictions (user_id, patient_id, disease, input_data, result_label, probability, "
            "model_name, model_version, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (user_id, patient_id, disease, json.dumps(inputs), int(label),
             None if probability is None else round(float(probability), 4),
             model_name, model_version, now_local()),
        )
        return cur.lastrowid


def _parse(row: dict | None) -> dict | None:
    if row is not None:
        if isinstance(row.get("input_data"), (str, bytes, bytearray)):
            row["input_data"] = json.loads(row["input_data"])
        if row.get("probability") is not None:
            row["probability"] = float(row["probability"])
    return row


def get_prediction(prediction_id: int, owner_user_id: int | None = None) -> dict | None:
    """Return one prediction. When ``owner_user_id`` is given, only the owner's row is returned."""
    sql = (
        "SELECT pr.*, u.full_name, u.username, u.email, p.date_of_birth, p.gender "
        "FROM predictions pr JOIN users u ON u.user_id=pr.user_id JOIN patients p ON p.patient_id=pr.patient_id "
        "WHERE pr.prediction_id=%s"
    )
    params: list = [prediction_id]
    if owner_user_id is not None:
        sql += " AND pr.user_id=%s"
        params.append(owner_user_id)
    return _parse(fetch_one(sql, params))


SORTS = {
    "Newest first": "pr.created_at DESC",
    "Oldest first": "pr.created_at ASC",
    "Highest probability": "pr.probability DESC",
    "Lowest probability": "pr.probability ASC",
}


def _prediction_filter(user_id: int | None = None, disease: str | None = None, result: int | None = None,
                       date_from: date | None = None, date_to: date | None = None,
                       user_search: str = "") -> tuple[str, list]:
    where, params = ["1=1"], []
    if user_id is not None:
        where.append("pr.user_id=%s")
        params.append(user_id)
    if disease:
        where.append("pr.disease=%s")
        params.append(disease)
    if result in (0, 1):
        where.append("pr.result_label=%s")
        params.append(result)
    if date_from:
        where.append("pr.created_at >= %s")
        params.append(datetime.combine(date_from, datetime.min.time()))
    if date_to:
        where.append("pr.created_at < %s")
        params.append(datetime.combine(date_to + timedelta(days=1), datetime.min.time()))
    if user_search:
        where.append("(u.full_name LIKE %s OR u.username LIKE %s)")
        params += [f"%{user_search}%", f"%{user_search}%"]
    return " AND ".join(where), params


def list_predictions(limit: int | None = 10, offset: int = 0, sort: str = "Newest first",
                     **filters) -> list[dict]:
    where, params = _prediction_filter(**filters)
    order = SORTS.get(sort, SORTS["Newest first"])
    sql = (
        "SELECT pr.prediction_id, pr.user_id, pr.patient_id, pr.disease, pr.input_data, pr.result_label, "
        "pr.probability, pr.model_name, pr.model_version, pr.created_at, u.full_name, u.username "
        f"FROM predictions pr JOIN users u ON u.user_id=pr.user_id WHERE {where} ORDER BY {order}, "
        "pr.prediction_id DESC"
    )
    if limit is not None:
        sql += " LIMIT %s OFFSET %s"
        params += [limit, offset]
    return [_parse(r) for r in fetch_all(sql, params)]


def count_predictions(**filters) -> int:
    where, params = _prediction_filter(**filters)
    return fetch_one(f"SELECT COUNT(*) AS n FROM predictions pr JOIN users u ON u.user_id=pr.user_id "
                     f"WHERE {where}", params)["n"]


def disease_counts(user_id: int | None = None) -> dict:
    sql = "SELECT disease, COUNT(*) AS n, SUM(result_label) AS positives FROM predictions"
    params: list = []
    if user_id is not None:
        sql += " WHERE user_id=%s"
        params.append(user_id)
    rows = fetch_all(sql + " GROUP BY disease", params)
    return {r["disease"]: {"total": int(r["n"]), "positives": int(r["positives"] or 0)} for r in rows}


def latest_per_disease(user_id: int) -> dict:
    rows = fetch_all(
        "SELECT pr.* FROM predictions pr JOIN (SELECT disease, MAX(prediction_id) AS mid FROM predictions "
        "WHERE user_id=%s GROUP BY disease) x ON x.mid=pr.prediction_id",
        (user_id,),
    )
    return {r["disease"]: _parse(r) for r in rows}


def monthly_trend(user_id: int | None = None, months: int = 12) -> list[dict]:
    sql = ("SELECT DATE_FORMAT(created_at, '%Y-%m') AS month, disease, COUNT(*) AS n FROM predictions "
           "WHERE created_at >= %s")
    start = (now_local().replace(day=1) - timedelta(days=31 * (months - 1))).replace(day=1)
    params: list = [start]
    if user_id is not None:
        sql += " AND user_id=%s"
        params.append(user_id)
    return fetch_all(sql + " GROUP BY month, disease ORDER BY month", params)


# ---------------------------------------------------------------------------
# Admin statistics
# ---------------------------------------------------------------------------
def overview_counts() -> dict:
    return fetch_one(
        "SELECT "
        "(SELECT COUNT(*) FROM users WHERE role='user' AND is_deleted=0) AS total_users, "
        "(SELECT COUNT(*) FROM users WHERE role='user' AND is_deleted=0 AND status='active') AS active_users, "
        "(SELECT COUNT(*) FROM patients p JOIN users u ON u.user_id=p.user_id "
        "  WHERE u.role='user' AND u.is_deleted=0) AS total_patients, "
        "(SELECT COUNT(*) FROM predictions) AS total_predictions, "
        "(SELECT COUNT(*) FROM predictions WHERE created_at >= %s) AS predictions_30d",
        (now_local() - timedelta(days=30),),
    )


def disease_statistics() -> list[dict]:
    rows = fetch_all(
        "SELECT disease, COUNT(*) AS total, SUM(result_label) AS positives, AVG(probability) AS avg_probability, "
        "COUNT(DISTINCT user_id) AS users, MIN(created_at) AS first_at, MAX(created_at) AS last_at "
        "FROM predictions GROUP BY disease")
    for r in rows:
        r["positives"] = int(r["positives"] or 0)
        r["avg_probability"] = None if r["avg_probability"] is None else float(r["avg_probability"])
    return rows


def registrations_by_month(months: int = 12) -> list[dict]:
    start = (now_local().replace(day=1) - timedelta(days=31 * (months - 1))).replace(day=1)
    return fetch_all(
        "SELECT DATE_FORMAT(created_at, '%Y-%m') AS month, COUNT(*) AS n FROM users "
        "WHERE role='user' AND created_at >= %s GROUP BY month ORDER BY month", (start,))


def gender_age_summary() -> list[dict]:
    return fetch_all(
        "SELECT p.gender, p.date_of_birth FROM patients p JOIN users u ON u.user_id=p.user_id "
        "WHERE u.role='user' AND u.is_deleted=0")


# ---------------------------------------------------------------------------
# Datasets, metrics, recommendations
# ---------------------------------------------------------------------------
def list_datasets() -> list[dict]:
    rows = fetch_all("SELECT * FROM datasets ORDER BY dataset_id")
    for r in rows:
        if isinstance(r.get("class_distribution"), (str, bytes, bytearray)):
            r["class_distribution"] = json.loads(r["class_distribution"])
    return rows


def update_dataset_metadata(dataset_id: int, name: str, source_name: str, source_url: str,
                            version_note: str, target_description: str, description: str) -> None:
    execute(
        "UPDATE datasets SET name=%s, source_name=%s, source_url=%s, version_note=%s, "
        "target_description=%s, description=%s, updated_at=%s WHERE dataset_id=%s",
        (name, source_name, source_url, version_note, target_description, description, now_local(), dataset_id),
    )


def list_model_metrics(disease: str | None = None, include_baseline: bool = True) -> list[dict]:
    sql, params = "SELECT * FROM model_metrics WHERE 1=1", []
    if disease:
        sql += " AND disease=%s"
        params.append(disease)
    if not include_baseline:
        sql += " AND is_baseline=0"
    rows = fetch_all(sql + " ORDER BY disease, is_baseline, metric_id", params)
    for r in rows:
        for k in ("best_params", "roc_curve"):
            if isinstance(r.get(k), (str, bytes, bytearray)):
                r[k] = json.loads(r[k])
        for k in ("accuracy", "precision_score", "recall_score", "f1_score", "roc_auc", "specificity",
                  "cv_mean_f1", "cv_std_f1", "cv_mean_recall", "cv_mean_auc", "selection_score"):
            if r.get(k) is not None:
                r[k] = float(r[k])
    return rows


def get_recommendations(disease: str, result_label: int) -> list[dict]:
    return fetch_all("SELECT title, text FROM recommendations WHERE disease=%s AND result_label=%s "
                     "ORDER BY sort_order", (disease, int(result_label)))


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------
def log_action(user_id: int | None, action: str, details: str = "") -> None:
    """Write an audit entry; never raises (logging must not break the app)."""
    try:
        execute("INSERT INTO audit_log (user_id, action, details, created_at) VALUES (%s,%s,%s,%s)",
                (user_id, action[:60], (details or "")[:255], now_local()))
    except Exception:  # noqa: BLE001
        pass


def list_audit(action: str = "", limit: int = 50, offset: int = 0) -> list[dict]:
    where, params = "1=1", []
    if action:
        where = "a.action=%s"
        params.append(action)
    return fetch_all(
        "SELECT a.log_id, a.created_at, a.action, a.details, u.username, u.role FROM audit_log a "
        f"LEFT JOIN users u ON u.user_id=a.user_id WHERE {where} ORDER BY a.log_id DESC LIMIT %s OFFSET %s",
        params + [limit, offset],
    )


def count_audit(action: str = "") -> int:
    if action:
        return fetch_one("SELECT COUNT(*) AS n FROM audit_log WHERE action=%s", (action,))["n"]
    return fetch_one("SELECT COUNT(*) AS n FROM audit_log")["n"]


def audit_actions() -> list[str]:
    return [r["action"] for r in fetch_all("SELECT DISTINCT action FROM audit_log ORDER BY action")]
