"""Tiny SQLite store for saved inputs. Results are never stored, only recomputed."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(os.environ.get("SEED_DB_PATH", "data/seeds.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS inputs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL,
    n          REAL    NOT NULL,
    i          REAL    NOT NULL,
    d          INTEGER NOT NULL,
    f          REAL    NOT NULL,
    note       TEXT    NOT NULL DEFAULT '',
    created_at TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)


def list_inputs() -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM inputs ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def add_input(name: str, n: float, i: float, d: int, f: float, note: str = "") -> dict:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO inputs (name, n, i, d, f, note) VALUES (?, ?, ?, ?, ?, ?)",
            (name, n, i, d, f, note),
        )
        row = conn.execute("SELECT * FROM inputs WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)


def delete_input(input_id: int) -> bool:
    with connect() as conn:
        cur = conn.execute("DELETE FROM inputs WHERE id = ?", (input_id,))
    return cur.rowcount > 0
