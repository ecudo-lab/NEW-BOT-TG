from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class ChatRecord:
    chat_id: int
    title: str
    username: str | None
    chat_type: str
    status: str
    added_by_user_id: int | None
    added_by_username: str | None
    approved_at: str | None
    rejected_at: str | None
    activated_by_owner_id: int | None
    created_at: str
    updated_at: str


class Database:
    def __init__(self, path: str) -> None:
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                '''
                PRAGMA journal_mode=WAL;

                CREATE TABLE IF NOT EXISTS chats (
                    chat_id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    username TEXT,
                    chat_type TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    added_by_user_id INTEGER,
                    added_by_username TEXT,
                    approved_at TEXT,
                    rejected_at TEXT,
                    activated_by_owner_id INTEGER,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS welcome_settings (
                    chat_id INTEGER PRIMARY KEY,
                    enabled INTEGER NOT NULL DEFAULT 0,
                    text_html TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY(chat_id) REFERENCES chats(chat_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS triggers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL,
                    trigger_text TEXT NOT NULL,
                    response_html TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(chat_id, trigger_text)
                );

                CREATE TABLE IF NOT EXISTS warns (
                    chat_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    warn_count INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY(chat_id, user_id)
                );

                CREATE TABLE IF NOT EXISTS system_rules (
                    chat_id INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    mode TEXT NOT NULL DEFAULT 'off',
                    delay_seconds INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY(chat_id, event_type)
                );
                '''
            )

    def ensure_defaults(self, conn: sqlite3.Connection, chat_id: int) -> None:
        conn.execute(
            "INSERT OR IGNORE INTO welcome_settings (chat_id, enabled, text_html) VALUES (?, 0, '')",
            (chat_id,),
        )
        for event_type in ("join", "left", "pinned"):
            conn.execute(
                "INSERT OR IGNORE INTO system_rules (chat_id, event_type, mode, delay_seconds) VALUES (?, ?, 'off', 0)",
                (chat_id, event_type),
            )

    def upsert_chat_pending(
        self,
        chat_id: int,
        title: str,
        username: str | None,
        chat_type: str,
        added_by_user_id: int | None,
        added_by_username: str | None,
    ) -> None:
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                '''
                INSERT INTO chats (
                    chat_id, title, username, chat_type, status,
                    added_by_user_id, added_by_username,
                    approved_at, rejected_at, activated_by_owner_id,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'pending', ?, ?, NULL, NULL, NULL, ?, ?)
                ON CONFLICT(chat_id) DO UPDATE SET
                    title=excluded.title,
                    username=excluded.username,
                    chat_type=excluded.chat_type,
                    status='pending',
                    added_by_user_id=excluded.added_by_user_id,
                    added_by_username=excluded.added_by_username,
                    updated_at=excluded.updated_at
                ''',
                (chat_id, title, username, chat_type, added_by_user_id, added_by_username, now, now),
            )
            self.ensure_defaults(conn, chat_id)

    def get_chat(self, chat_id: int) -> ChatRecord | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM chats WHERE chat_id = ?", (chat_id,)).fetchone()
        if row is None:
            return None
        return ChatRecord(
            chat_id=row["chat_id"],
            title=row["title"],
            username=row["username"],
            chat_type=row["chat_type"],
            status=row["status"],
            added_by_user_id=row["added_by_user_id"],
            added_by_username=row["added_by_username"],
            approved_at=row["approved_at"],
            rejected_at=row["rejected_at"],
            activated_by_owner_id=row["activated_by_owner_id"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def set_chat_status(self, chat_id: int, status: str, owner_id: int) -> None:
        now = utc_now()
        with self.connect() as conn:
            if status == "approved":
                conn.execute(
                    "UPDATE chats SET status=?, approved_at=?, rejected_at=NULL, activated_by_owner_id=?, updated_at=? WHERE chat_id=?",
                    (status, now, owner_id, now, chat_id),
                )
            elif status == "rejected":
                conn.execute(
                    "UPDATE chats SET status=?, rejected_at=?, updated_at=? WHERE chat_id=?",
                    (status, now, now, chat_id),
                )
            else:
                conn.execute("UPDATE chats SET status=?, updated_at=? WHERE chat_id=?", (status, now, chat_id))

    def is_chat_approved(self, chat_id: int) -> bool:
        with self.connect() as conn:
            row = conn.execute("SELECT status FROM chats WHERE chat_id = ?", (chat_id,)).fetchone()
        return row is not None and row["status"] == "approved"

    def get_welcome(self, chat_id: int) -> dict[str, object]:
        with self.connect() as conn:
            row = conn.execute("SELECT enabled, text_html FROM welcome_settings WHERE chat_id=?", (chat_id,)).fetchone()
        if row is None:
            return {"enabled": False, "text_html": ""}
        return {"enabled": bool(row["enabled"]), "text_html": row["text_html"]}

    def toggle_welcome(self, chat_id: int) -> bool:
        current = self.get_welcome(chat_id)
        new_enabled = not bool(current["enabled"])
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO welcome_settings (chat_id, enabled, text_html) VALUES (?, ?, ?) ON CONFLICT(chat_id) DO UPDATE SET enabled=excluded.enabled",
                (chat_id, int(new_enabled), str(current["text_html"])),
            )
        return new_enabled

    def set_welcome_text(self, chat_id: int, text_html: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO welcome_settings (chat_id, enabled, text_html) VALUES (?, 1, ?) ON CONFLICT(chat_id) DO UPDATE SET text_html=excluded.text_html",
                (chat_id, text_html),
            )

    def add_trigger(self, chat_id: int, trigger_text: str, response_html: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO triggers (chat_id, trigger_text, response_html, created_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(chat_id, trigger_text) DO UPDATE SET response_html=excluded.response_html",
                (chat_id, trigger_text, response_html, utc_now()),
            )

    def delete_trigger(self, chat_id: int, trigger_text: str) -> bool:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM triggers WHERE chat_id=? AND trigger_text=?", (chat_id, trigger_text))
        return cur.rowcount > 0

    def list_triggers(self, chat_id: int) -> list[str]:
        with self.connect() as conn:
            rows = conn.execute("SELECT trigger_text FROM triggers WHERE chat_id=? ORDER BY trigger_text", (chat_id,)).fetchall()
        return [str(r["trigger_text"]) for r in rows]

    def find_trigger(self, chat_id: int, trigger_text: str) -> str | None:
        with self.connect() as conn:
            row = conn.execute("SELECT response_html FROM triggers WHERE chat_id=? AND trigger_text=?", (chat_id, trigger_text)).fetchone()
        return None if row is None else str(row["response_html"])

    def add_warn(self, chat_id: int, user_id: int) -> int:
        with self.connect() as conn:
            row = conn.execute("SELECT warn_count FROM warns WHERE chat_id=? AND user_id=?", (chat_id, user_id)).fetchone()
            if row is None:
                count = 1
                conn.execute("INSERT INTO warns (chat_id, user_id, warn_count) VALUES (?, ?, ?)", (chat_id, user_id, count))
            else:
                count = int(row["warn_count"]) + 1
                conn.execute("UPDATE warns SET warn_count=? WHERE chat_id=? AND user_id=?", (count, chat_id, user_id))
        return count

    def remove_warn(self, chat_id: int, user_id: int) -> int:
        with self.connect() as conn:
            row = conn.execute("SELECT warn_count FROM warns WHERE chat_id=? AND user_id=?", (chat_id, user_id)).fetchone()
            if row is None:
                return 0
            current = int(row["warn_count"])
            new_count = max(0, current - 1)
            if new_count == 0:
                conn.execute("DELETE FROM warns WHERE chat_id=? AND user_id=?", (chat_id, user_id))
            else:
                conn.execute("UPDATE warns SET warn_count=? WHERE chat_id=? AND user_id=?", (new_count, chat_id, user_id))
        return new_count

    def get_rules(self, chat_id: int) -> dict[str, dict[str, int | str]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT event_type, mode, delay_seconds FROM system_rules WHERE chat_id=?", (chat_id,)).fetchall()
        result = {
            str(r["event_type"]): {"mode": str(r["mode"]), "delay_seconds": int(r["delay_seconds"])}
            for r in rows
        }
        for event_type in ("join", "left", "pinned"):
            result.setdefault(event_type, {"mode": "off", "delay_seconds": 0})
        return result

    def get_rule(self, chat_id: int, event_type: str) -> dict[str, int | str]:
        with self.connect() as conn:
            row = conn.execute("SELECT mode, delay_seconds FROM system_rules WHERE chat_id=? AND event_type=?", (chat_id, event_type)).fetchone()
        if row is None:
            return {"mode": "off", "delay_seconds": 0}
        return {"mode": str(row["mode"]), "delay_seconds": int(row["delay_seconds"])}

    def cycle_rule(self, chat_id: int, event_type: str) -> dict[str, int | str]:
        states = [("off", 0), ("instant", 0), ("delayed", 5), ("delayed", 30)]
        current = self.get_rule(chat_id, event_type)
        idx = 0
        for i, state in enumerate(states):
            if current["mode"] == state[0] and current["delay_seconds"] == state[1]:
                idx = i
                break
        mode, delay = states[(idx + 1) % len(states)]
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO system_rules (chat_id, event_type, mode, delay_seconds) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(chat_id, event_type) DO UPDATE SET mode=excluded.mode, delay_seconds=excluded.delay_seconds",
                (chat_id, event_type, mode, delay),
            )
        return {"mode": mode, "delay_seconds": delay}
