"""Add SYNTHETIC demonstration users and predictions so the dashboards have data to show.

The inputs are rows from the public datasets, run through the saved models; the people
are invented. Every demo account uses the password  Demo@1234  and a username that
starts with  demo_ . Remove them any time with:  python scripts/seed_demo_data.py --remove

Usage (from the project root, after training the models):
    python scripts/seed_demo_data.py
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import bcrypt  # noqa: E402
import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from config import MODELS_DIR  # noqa: E402
from db.connection import transaction  # noqa: E402
from ml.preprocessing import load_diabetes, load_heart, load_parkinsons  # noqa: E402
from utils.helpers import now_local  # noqa: E402

PEOPLE = [
    ("Ayesha Rahman", "Female", date(1988, 3, 14)), ("Tanvir Ahmed", "Male", date(1975, 7, 2)),
    ("Nusrat Jahan", "Female", date(1996, 11, 21)), ("Rafiq Islam", "Male", date(1962, 1, 30)),
    ("Sadia Chowdhury", "Female", date(1981, 5, 9)), ("Mahfuz Hasan", "Male", date(1990, 9, 17)),
    ("Farzana Akter", "Female", date(1970, 12, 3)), ("Imran Hossain", "Male", date(1999, 4, 25)),
    ("Shirin Sultana", "Female", date(1958, 8, 11)), ("Arif Mahmud", "Male", date(1984, 2, 6)),
]


def remove() -> None:
    with transaction() as cur:
        cur.execute("DELETE FROM users WHERE username LIKE 'demo\\_%%' AND role='user'")
        print(f"Removed {cur.rowcount} demo users (and their patients and predictions).")


def seed(seed: int = 7) -> None:
    rng = random.Random(seed)
    data = {"diabetes": load_diabetes()[0], "heart": load_heart()[0], "parkinson": load_parkinsons()[0]}
    bundles = {d: joblib.load(MODELS_DIR / f"{d}_pipeline.joblib") for d in data}
    pw = bcrypt.hashpw(b"Demo@1234", bcrypt.gensalt(12)).decode()
    now = now_local()
    made = 0
    with transaction() as cur:
        for i, (name, gender, dob) in enumerate(PEOPLE, start=1):
            username = f"demo_{name.split()[0].lower()}"
            cur.execute("SELECT user_id FROM users WHERE username=%s", (username,))
            if cur.fetchone():
                continue
            created = now - timedelta(days=rng.randint(60, 200))
            cur.execute(
                "INSERT INTO users (full_name, username, email, password_hash, role, status, created_at, last_login_at) "
                "VALUES (%s,%s,%s,%s,'user','active',%s,%s)",
                (name, username, f"{username}@demo.local", pw, created, now - timedelta(days=rng.randint(0, 20))),
            )
            uid = cur.lastrowid
            cur.execute("INSERT INTO patients (user_id, date_of_birth, gender, created_at) VALUES (%s,%s,%s,%s)",
                        (uid, dob, gender, created))
            pid = cur.lastrowid
            for _ in range(rng.randint(3, 9)):
                disease = rng.choice(["diabetes", "diabetes", "heart", "heart", "parkinson"])
                X = data[disease]
                row = X.iloc[[rng.randrange(len(X))]]
                b = bundles[disease]
                proba = float(b["pipeline"].predict_proba(row)[0, 1])
                inputs = {k: (None if pd.isna(v) else float(v)) for k, v in row.iloc[0].items()}
                if disease == "diabetes":
                    for k in ("SkinThickness", "Insulin"):
                        if inputs[k] == 0:
                            inputs[k] = None
                when = created + timedelta(days=rng.randint(0, max(1, (now - created).days)),
                                           minutes=rng.randint(0, 600))
                cur.execute(
                    "INSERT INTO predictions (user_id, patient_id, disease, input_data, result_label, probability, "
                    "model_name, model_version, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (uid, pid, disease, json.dumps(inputs), int(proba >= 0.5), round(proba, 4),
                     b["metadata"]["model_name"], b["metadata"]["model_version"], min(when, now)),
                )
                made += 1
    print(f"Added {len(PEOPLE)} synthetic demo users and {made} predictions (password: Demo@1234).")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--remove", action="store_true", help="delete all demo_ users and their data")
    args = ap.parse_args()
    np.random.seed(0)
    remove() if args.remove else seed()
