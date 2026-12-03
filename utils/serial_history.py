"""
Serial movement audit trail — shared helpers used by serial_modal and customer_history_modal.

Every time a serial changes status or customer the caller should invoke
log_serial_action() so the full lifecycle is visible in the history dialog.

Table schema (auto-created on first use):
  serial_history(id, serial_id, action, from_status, to_status,
                 from_customer_id, to_customer_id, location, notes, timestamp)
"""

import sqlite3
from datetime import datetime
from typing import List, Optional


def _ensure_table(cursor: sqlite3.Cursor) -> None:
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS serial_history (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            serial_id        INTEGER NOT NULL,
            action           TEXT    NOT NULL,
            from_status      TEXT,
            to_status        TEXT,
            from_customer_id INTEGER,
            to_customer_id   INTEGER,
            location         TEXT,
            notes            TEXT,
            timestamp        TEXT    NOT NULL
        )
    """)


def log_serial_action(
    cursor: sqlite3.Cursor,
    serial_id: int,
    action: str,
    from_status: Optional[str] = None,
    to_status: Optional[str] = None,
    from_customer_id: Optional[int] = None,
    to_customer_id: Optional[int] = None,
    location: Optional[str] = None,
    notes: Optional[str] = None,
) -> None:
    """Insert one audit row.  Call this inside the same transaction as the
    UPDATE/INSERT that changes the serial, before conn.commit()."""
    _ensure_table(cursor)
    cursor.execute(
        """
        INSERT INTO serial_history
            (serial_id, action, from_status, to_status,
             from_customer_id, to_customer_id, location, notes, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            serial_id, action, from_status, to_status,
            from_customer_id, to_customer_id, location, notes,
            datetime.now().isoformat(),
        ),
    )


def get_serial_history(db_path: str, serial_id: int) -> List[dict]:
    """Return all history rows for a serial, newest first.
    Each row is a plain dict with keys matching the table columns plus
    from_customer (name str) and to_customer (name str)."""
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        _ensure_table(cur)
        cur.execute(
            """
            SELECT h.*,
                   c_from.name AS from_customer,
                   c_to.name   AS to_customer
            FROM serial_history h
            LEFT JOIN customers c_from ON c_from.id = h.from_customer_id
            LEFT JOIN customers c_to   ON c_to.id   = h.to_customer_id
            WHERE h.serial_id = ?
            ORDER BY h.timestamp DESC
            """,
            (serial_id,),
        )
        return [dict(r) for r in cur.fetchall()]
