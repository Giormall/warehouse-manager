"""
Schema repair for fresh installs.

setup.py, main.py and the API server each grew their own table definitions,
so a brand-new warehouse.db could miss tables or columns that the screens use
(for example products.image_url or the tasks table behind the Reports tab).
ensure_schema() brings any database up to the full schema. It is idempotent:
it only creates what is missing and never drops or rewrites data.
"""

import sqlite3
from pathlib import Path

# Columns that some code paths read or write but not every CREATE TABLE has.
_EXTRA_COLUMNS = [
    ("products", "image_url", "TEXT"),
    ("products", "image_path", "TEXT"),
    ("quotations", "pdf_path", "TEXT"),
    ("quotations", "total_amount", "REAL DEFAULT 0"),
    ("quotations", "kls_visible", "INTEGER DEFAULT 0"),
    ("quotation_items", "image_path", "TEXT"),
]

_TASKS_TABLE = """
CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    description TEXT,
    status      TEXT    DEFAULT 'ΕΚΚΡΕΜΗΣ' CHECK(status IN ('ΕΚΚΡΕΜΗΣ','ΣΕ ΕΞΕΛΙΞΗ','ΟΛΟΚΛΗΡΩΜΕΝΗ')),
    priority    TEXT    DEFAULT 'LOW' CHECK(priority IN ('HIGH','MEDIUM','LOW')),
    due_date    TEXT,
    created_at  TEXT,
    updated_at  TEXT
)
"""


def _columns(conn: sqlite3.Connection, table: str) -> set:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def ensure_schema(db_path) -> None:
    """Create missing tables/columns in the database at db_path."""
    db_path = str(Path(db_path))

    # Core tables, reports, metadata and the manager's own migrations.
    try:
        from database import DatabaseManager
        DatabaseManager(db_path)
    except Exception as exc:  # keep startup alive; the checks below still run
        print(f"[WARN] DatabaseManager init failed: {exc}")

    conn = sqlite3.connect(db_path)
    try:
        conn.execute(_TASKS_TABLE)
        for table, column, decl in _EXTRA_COLUMNS:
            existing = _columns(conn, table)
            if existing and column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")
        conn.commit()
    finally:
        conn.close()
