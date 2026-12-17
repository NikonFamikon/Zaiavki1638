"""Работа с базой данных SQLite."""

import os
import sqlite3
from datetime import datetime
from config import DB_PATH


def get_conn() -> sqlite3.Connection:
    # Создаём родительскую папку БД, если её ещё нет
    # (важно для постоянного volume /app/data на Bothost).
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location TEXT NOT NULL,
                event_tomorrow INTEGER NOT NULL,
                author_id INTEGER NOT NULL,
                author_name TEXT,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS admins (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                name TEXT
            )
            """
        )


def add_request(location: str, event_tomorrow: bool, author_id: int,
                author_name: str, content: str) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO requests
                (location, event_tomorrow, author_id, author_name, content, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (location, int(event_tomorrow), author_id, author_name,
             content, datetime.now().isoformat(timespec="seconds")),
        )
        return cur.lastrowid


def list_requests(limit: int = 20):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM requests ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


def add_admin(user_id: int, username: str | None, name: str | None) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO admins (user_id, username, name) VALUES (?, ?, ?)",
            (user_id, username, name),
        )


def remove_admin(user_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM admins WHERE user_id = ?", (user_id,))


def list_admins():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM admins ORDER BY user_id").fetchall()
        return [dict(r) for r in rows]


def is_admin(user_id: int) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM admins WHERE user_id = ?", (user_id,)
        ).fetchone()
        return row is not None
