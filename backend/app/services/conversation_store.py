"""SQLite-backed persistence for conversations and messages.

Single-file database. Survives restarts. Swap for Postgres later by
re-implementing this class against the same interface.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Conversation:
    id: str
    student_id: str
    title: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class StoredMessage:
    id: str
    conversation_id: str
    role: str  # 'user' or 'assistant'
    content: str
    entities: dict[str, list[str]]
    created_at: str


_SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id          TEXT PRIMARY KEY,
    student_id  TEXT NOT NULL,
    title       TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_conv_student
    ON conversations(student_id, updated_at DESC);

CREATE TABLE IF NOT EXISTS messages (
    id              TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    role            TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content         TEXT NOT NULL,
    entities_json   TEXT,
    created_at      TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_msg_conv
    ON messages(conversation_id, created_at);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _make_title(first_message: str, max_chars: int = 60) -> str:
    """Generate a conversation title from the first user message."""
    text = " ".join(first_message.strip().split())
    return text if len(text) <= max_chars else text[:max_chars].rstrip() + "..."


class ConversationStore:
    """SQLite-backed store for conversations and messages."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = Path(db_path)
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        logger.info("ConversationStore using %s", self._db_path)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._db_path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
        finally:
            conn.close()

    # ---- conversations ----

    def create_conversation(self, student_id: str, first_message: str) -> Conversation:
        now = _now()
        conv = Conversation(
            id=str(uuid.uuid4()),
            student_id=student_id,
            title=_make_title(first_message),
            created_at=now,
            updated_at=now,
        )
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO conversations (id, student_id, title, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (conv.id, conv.student_id, conv.title, conv.created_at, conv.updated_at),
            )
        return conv

    def get_conversation(self, conversation_id: str) -> Conversation | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, student_id, title, created_at, updated_at "
                "FROM conversations WHERE id = ?",
                (conversation_id,),
            ).fetchone()
        return Conversation(**dict(row)) if row else None

    def list_conversations(self, student_id: str) -> list[Conversation]:
        """All conversations for a student, most recent first."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, student_id, title, created_at, updated_at "
                "FROM conversations WHERE student_id = ? "
                "ORDER BY updated_at DESC",
                (student_id,),
            ).fetchall()
        return [Conversation(**dict(row)) for row in rows]

    def touch_conversation(self, conversation_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (_now(), conversation_id),
            )

    # ---- messages ----

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        entities: dict[str, list[str]] | None = None,
    ) -> StoredMessage:
        msg = StoredMessage(
            id=str(uuid.uuid4()),
            conversation_id=conversation_id,
            role=role,
            content=content,
            entities=entities or {},
            created_at=_now(),
        )
        entities_json = json.dumps(msg.entities) if msg.entities else None
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO messages "
                "(id, conversation_id, role, content, entities_json, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (msg.id, msg.conversation_id, msg.role, msg.content,
                 entities_json, msg.created_at),
            )
        return msg

    def get_messages(
        self, conversation_id: str, limit: int | None = None
    ) -> list[StoredMessage]:
        """Messages in chronological order. If `limit` is given, returns the LAST N."""
        with self._connect() as conn:
            if limit is None:
                rows = conn.execute(
                    "SELECT id, conversation_id, role, content, entities_json, created_at "
                    "FROM messages WHERE conversation_id = ? "
                    "ORDER BY created_at ASC",
                    (conversation_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM ("
                    "  SELECT id, conversation_id, role, content, entities_json, created_at "
                    "  FROM messages WHERE conversation_id = ? "
                    "  ORDER BY created_at DESC LIMIT ?"
                    ") ORDER BY created_at ASC",
                    (conversation_id, limit),
                ).fetchall()

        return [
            StoredMessage(
                id=row["id"],
                conversation_id=row["conversation_id"],
                role=row["role"],
                content=row["content"],
                entities=json.loads(row["entities_json"]) if row["entities_json"] else {},
                created_at=row["created_at"],
            )
            for row in rows
        ]