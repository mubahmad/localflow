"""SQLite history store for LocalFlow.

One row per successful dictation. Retention is applied after each insert. All
access goes through ``paths.db_path()``. Thread-safe via a per-call connection.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timedelta

from . import paths

logger = logging.getLogger("localflow.history")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS dictations (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at  TEXT NOT NULL,
  text        TEXT NOT NULL,
  language    TEXT,
  duration_s  REAL,
  word_count  INTEGER,
  target_app  TEXT
);
CREATE INDEX IF NOT EXISTS idx_dictations_created ON dictations(created_at);
"""


class History:
    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or paths.db_path()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        try:
            with self._connect() as conn:
                conn.executescript(_SCHEMA)
        except Exception as exc:
            logger.error("Could not initialise history DB: %s", exc)

    def add(self, text, language=None, duration_s=None, target_app=None) -> None:
        word_count = len(text.split())
        created = datetime.now().isoformat(timespec="seconds")
        try:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO dictations "
                    "(created_at, text, language, duration_s, word_count, target_app) "
                    "VALUES (?,?,?,?,?,?)",
                    (created, text, language, duration_s, word_count, target_app),
                )
        except Exception as exc:
            logger.error("Could not write history record: %s", exc)

    def apply_retention(self, mode: str, value: int) -> None:
        try:
            with self._connect() as conn:
                if mode == "last_n" and value > 0:
                    conn.execute(
                        "DELETE FROM dictations WHERE id NOT IN "
                        "(SELECT id FROM dictations ORDER BY id DESC LIMIT ?)",
                        (value,),
                    )
                elif mode == "last_days" and value > 0:
                    cutoff = (datetime.now() - timedelta(days=value)).isoformat()
                    conn.execute(
                        "DELETE FROM dictations WHERE created_at < ?", (cutoff,)
                    )
        except Exception as exc:
            logger.warning("Retention pass failed: %s", exc)

    def list(self, search: str = "", limit: int = 1000) -> list[sqlite3.Row]:
        try:
            with self._connect() as conn:
                if search:
                    cur = conn.execute(
                        "SELECT * FROM dictations WHERE text LIKE ? "
                        "ORDER BY id DESC LIMIT ?",
                        (f"%{search}%", limit),
                    )
                else:
                    cur = conn.execute(
                        "SELECT * FROM dictations ORDER BY id DESC LIMIT ?",
                        (limit,),
                    )
                return cur.fetchall()
        except Exception as exc:
            logger.error("History query failed: %s", exc)
            return []

    def all_rows(self) -> list[sqlite3.Row]:
        return self.list(limit=10_000_000)

    def delete(self, row_id: int) -> None:
        try:
            with self._connect() as conn:
                conn.execute("DELETE FROM dictations WHERE id=?", (row_id,))
        except Exception as exc:
            logger.warning("Delete failed: %s", exc)

    def clear(self) -> None:
        try:
            with self._connect() as conn:
                conn.execute("DELETE FROM dictations")
        except Exception as exc:
            logger.warning("Clear failed: %s", exc)
