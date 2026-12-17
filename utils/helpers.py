"""Small shared helpers (time, ages, formatting)."""
from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from config import TIMEZONE


def now_local() -> datetime:
    """Current Asia/Dhaka time as a naive datetime (A-9: stored and shown in local time)."""
    return datetime.now(ZoneInfo(TIMEZONE)).replace(tzinfo=None, microsecond=0)


def today_local() -> date:
    return now_local().date()


def age_from_dob(dob: date | None) -> int | None:
    if not dob:
        return None
    today = today_local()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def fmt_dt(value: datetime | None, with_time: bool = True) -> str:
    if not value:
        return "-"
    return value.strftime("%d %b %Y, %I:%M %p") if with_time else value.strftime("%d %b %Y")


def fmt_pct(prob: float | None, digits: int = 1) -> str:
    return "-" if prob is None else f"{float(prob) * 100:.{digits}f}%"
