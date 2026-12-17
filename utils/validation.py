"""Server-side validation for accounts, profiles and prediction forms (FR-PRED-02, NFR-SEC-02)."""
from __future__ import annotations

import math
import re
from datetime import date

from utils.feature_specs import FIELDS
from utils.helpers import today_local

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
PHONE_RE = re.compile(r"^\+?[0-9 \-]{6,20}$")


def validate_email(email: str) -> str | None:
    if not email:
        return "Enter your email address."
    if not EMAIL_RE.match(email) or len(email) > 120:
        return "Enter a valid email address, for example name@example.com."
    return None


def validate_password(password: str) -> str | None:
    if not password or len(password) < 8:
        return "Use at least 8 characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Use both letters and digits in the password."
    if len(password) > 72:
        return "Use 72 characters or fewer."
    return None


def validate_registration(full_name: str, username: str, email: str, password: str, confirm: str,
                          date_of_birth: date | None = None) -> dict[str, str]:
    """Return field -> message for every problem found (FR-AUTH-02). Uniqueness is checked by the caller."""
    errors: dict[str, str] = {}
    if not full_name or len(full_name.strip()) < 2:
        errors["full_name"] = "Enter your full name."
    elif len(full_name) > 100:
        errors["full_name"] = "Use 100 characters or fewer."
    if not USERNAME_RE.match(username or ""):
        errors["username"] = "Use 3-30 letters, digits or underscores."
    if (msg := validate_email(email)):
        errors["email"] = msg
    if (msg := validate_password(password)):
        errors["password"] = msg
    if password != confirm:
        errors["confirm"] = "The two passwords do not match."
    if date_of_birth and date_of_birth > today_local():
        errors["date_of_birth"] = "Date of birth cannot be in the future."
    return errors


def validate_profile(full_name: str, email: str, date_of_birth: date | None, phone: str) -> dict[str, str]:
    """FR-PRO-03."""
    errors: dict[str, str] = {}
    if not full_name or len(full_name.strip()) < 2:
        errors["full_name"] = "Enter your full name."
    if (msg := validate_email(email)):
        errors["email"] = msg
    if date_of_birth and date_of_birth > today_local():
        errors["date_of_birth"] = "Date of birth cannot be in the future."
    if date_of_birth and date_of_birth.year < 1900:
        errors["date_of_birth"] = "Enter a date of birth after 1900."
    if phone and not PHONE_RE.match(phone):
        errors["phone"] = "Use 6-20 digits; spaces, dashes and a leading + are allowed."
    return errors


def validate_prediction(disease: str, raw: dict, unknown: dict | None = None,
                        feature_stats: dict | None = None) -> tuple[dict, dict, dict]:
    """Validate a prediction form.

    Returns ``(clean, errors, warnings)``. ``clean`` maps each dataset column to a float,
    or ``None`` when the user marked the value unknown. No prediction may run when
    ``errors`` is not empty.
    """
    unknown = unknown or {}
    clean, errors, warnings = {}, {}, {}
    for spec in FIELDS[disease]:
        name = spec["name"]
        value = raw.get(name)

        if spec["kind"] == "select":
            if value not in spec["options"]:
                errors[name] = f"Choose a value for {spec['label'].lower()}."
            else:
                code = spec["options"][value]
                clean[name] = None if code is None else float(code)
            continue

        if spec.get("allow_unknown") and unknown.get(name):
            clean[name] = None
            continue
        if value is None or (isinstance(value, str) and not value.strip()):
            errors[name] = f"Enter a value for {spec['label'].lower()}" + \
                           (" or tick Unknown." if spec.get("allow_unknown") else ".")
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            errors[name] = "Enter a number."
            continue
        if math.isnan(number) or math.isinf(number):
            errors[name] = "Enter a finite number."
            continue
        if spec["kind"] == "int" and not float(number).is_integer():
            errors[name] = "Enter a whole number."
            continue
        if spec.get("zero_invalid") and number == 0:
            errors[name] = "0 is not a valid measurement here (it marks a missing value in the dataset)."
            continue
        if spec.get("strictly_positive") and number <= 0:
            errors[name] = "Enter a value greater than 0."
            continue
        lo, hi = spec.get("min"), spec.get("max")
        if lo is not None and hi is not None and not (lo <= number <= hi):
            errors[name] = f"Enter a value between {lo:g} and {hi:g}."
            continue
        clean[name] = number

        if spec.get("range_warning") and feature_stats and name in feature_stats:
            st = feature_stats[name]
            if number < st["min"] or number > st["max"]:
                warnings[name] = (f"Outside the range seen in training data "
                                  f"({st['min']:.6g} - {st['max']:.6g}); the estimate may be unreliable.")
    return clean, errors, warnings
