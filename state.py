import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).parent / "bot.db"


def init_db() -> None:
    with _conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS seen_messages (
                message_id TEXT PRIMARY KEY,
                seen_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS conversations (
                phone TEXT NOT NULL,
                role TEXT NOT NULL,
                body TEXT NOT NULL,
                ts INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS conv_phone_ts ON conversations(phone, ts DESC);
            CREATE TABLE IF NOT EXISTS players (
                phone TEXT PRIMARY KEY,
                player_id TEXT,
                display_name TEXT,
                last_invite_code TEXT,
                updated_at INTEGER NOT NULL
            );
            """
        )


@contextmanager
def _conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def already_seen(message_id: str) -> bool:
    with _conn() as c:
        row = c.execute(
            "SELECT 1 FROM seen_messages WHERE message_id = ?", (message_id,)
        ).fetchone()
        if row:
            return True
        c.execute(
            "INSERT INTO seen_messages(message_id, seen_at) VALUES (?, ?)",
            (message_id, int(time.time())),
        )
        return False


def record_message(phone: str, role: str, body: str) -> None:
    with _conn() as c:
        c.execute(
            "INSERT INTO conversations(phone, role, body, ts) VALUES (?, ?, ?, ?)",
            (phone, role, body, int(time.time())),
        )


def recent_history(phone: str, limit: int = 10) -> list[dict]:
    with _conn() as c:
        rows = c.execute(
            "SELECT role, body, ts FROM conversations WHERE phone = ? ORDER BY ts DESC LIMIT ?",
            (phone, limit),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]


def upsert_player(phone: str, player_id: str | None, display_name: str | None,
                  last_invite_code: str | None) -> None:
    with _conn() as c:
        c.execute(
            """
            INSERT INTO players(phone, player_id, display_name, last_invite_code, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(phone) DO UPDATE SET
                player_id      = COALESCE(excluded.player_id, players.player_id),
                display_name   = COALESCE(excluded.display_name, players.display_name),
                last_invite_code = COALESCE(excluded.last_invite_code, players.last_invite_code),
                updated_at     = excluded.updated_at
            """,
            (phone, player_id, display_name, last_invite_code, int(time.time())),
        )


def get_player(phone: str) -> dict | None:
    with _conn() as c:
        row = c.execute(
            "SELECT phone, player_id, display_name, last_invite_code FROM players WHERE phone = ?",
            (phone,),
        ).fetchone()
        return dict(row) if row else None
