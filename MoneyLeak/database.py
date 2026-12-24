"""Small SQLite persistence layer."""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).with_name("money_leak.db")


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_connection() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                description TEXT NOT NULL,
                amount REAL NOT NULL,
                source TEXT NOT NULL
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS uploads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                uploaded_at TEXT NOT NULL,
                transaction_count INTEGER NOT NULL
            )
        """)
        con.commit()


def replace_transactions(rows, filename):
    """Replace the active dataset so the dashboard always reflects one upload."""
    from datetime import datetime, timezone

    with get_connection() as con:
        con.execute("DELETE FROM transactions")
        con.executemany(
            "INSERT INTO transactions(date, description, amount, source) VALUES (?, ?, ?, ?)",
            rows,
        )
        con.execute(
            "INSERT INTO uploads(filename, uploaded_at, transaction_count) VALUES (?, ?, ?)",
            (filename, datetime.now(timezone.utc).isoformat(timespec="seconds"), len(rows)),
        )
        con.commit()


def get_transactions():
    with get_connection() as con:
        rows = con.execute(
            "SELECT date, description, amount FROM transactions ORDER BY date"
        ).fetchall()
    return [dict(row) for row in rows]


def get_upload_history(limit=8):
    with get_connection() as con:
        rows = con.execute(
            "SELECT filename, uploaded_at, transaction_count FROM uploads "
            "ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]
