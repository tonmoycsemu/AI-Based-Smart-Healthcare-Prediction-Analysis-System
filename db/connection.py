"""MySQL / MariaDB connection helper (MySQL Connector/Python).

* A small connection pool is created lazily and re-created automatically if the
  database was unavailable earlier (NFR-REL-01).
* All queries in the project go through :func:`fetch_all`, :func:`fetch_one`,
  :func:`execute` or :func:`transaction`, which only accept parameterised SQL
  (NFR-SEC-01).
"""
from __future__ import annotations

import logging
import threading
from contextlib import contextmanager

import mysql.connector
from mysql.connector import pooling

from config import DB_CONFIG, DB_UNIX_SOCKET

logger = logging.getLogger("healthcare.db")

_pool: pooling.MySQLConnectionPool | None = None
_lock = threading.Lock()


class DatabaseUnavailable(Exception):
    """Raised when the database server cannot be reached."""


def _connection_kwargs() -> dict:
    kwargs = dict(DB_CONFIG)
    if DB_UNIX_SOCKET:
        kwargs.pop("host", None)
        kwargs.pop("port", None)
        kwargs["unix_socket"] = DB_UNIX_SOCKET
    kwargs.update(
        charset="utf8mb4",
        collation="utf8mb4_unicode_ci",
        autocommit=False,
        connection_timeout=5,
        use_pure=True,
    )
    return kwargs


def _get_pool() -> pooling.MySQLConnectionPool:
    global _pool
    if _pool is None:
        with _lock:
            if _pool is None:
                _pool = pooling.MySQLConnectionPool(
                    pool_name="healthcare_pool", pool_size=10, pool_reset_session=True,
                    **_connection_kwargs(),
                )
    return _pool


def get_connection():
    """Return a pooled connection; raise :class:`DatabaseUnavailable` on failure."""
    global _pool
    try:
        conn = _get_pool().get_connection()
        conn.ping(reconnect=True, attempts=2, delay=0)
        return conn
    except pooling.PoolError:
        # Pool exhausted: fall back to a direct (non-pooled) connection.
        try:
            return mysql.connector.connect(**_connection_kwargs())
        except mysql.connector.Error as exc:
            logger.error("Database connection failed: %s", exc)
            raise DatabaseUnavailable(str(exc)) from exc
    except mysql.connector.Error as exc:
        logger.error("Database connection failed: %s", exc)
        with _lock:
            _pool = None  # force re-creation on the next request
        raise DatabaseUnavailable(str(exc)) from exc


@contextmanager
def transaction():
    """Yield a dictionary cursor inside one atomic transaction (NFR-REL-02)."""
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def fetch_all(sql: str, params: tuple | list | dict = ()) -> list[dict]:
    """Run a parameterised SELECT and return all rows as dictionaries."""
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        cur.close()
        conn.close()


def fetch_one(sql: str, params: tuple | list | dict = ()) -> dict | None:
    """Run a parameterised SELECT and return the first row (or None)."""
    rows = fetch_all(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params: tuple | list | dict = ()) -> int:
    """Run a parameterised INSERT/UPDATE/DELETE and return lastrowid (or rowcount)."""
    with transaction() as cur:
        cur.execute(sql, params)
        return cur.lastrowid or cur.rowcount


def check_connection() -> tuple[bool, str]:
    """Return (ok, message) describing whether the database is reachable."""
    try:
        row = fetch_one("SELECT VERSION() AS v")
        return True, f"Connected ({row['v']})"
    except DatabaseUnavailable as exc:
        return False, str(exc)
    except mysql.connector.Error as exc:
        return False, str(exc)
