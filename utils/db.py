"""Shared SQLite connection factory for desktop tabs.

All desktop code should open connections through get_conn() so that:
  - PRAGMA foreign_keys = ON  is always enforced
  - Row factory is set consistently

Usage:
    from utils.db import get_conn

    with get_conn(self.db_path) as conn:
        cur = conn.cursor()
        ...
"""
import sqlite3


def get_conn(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn
