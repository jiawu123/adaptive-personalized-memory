from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Dict, List, Optional, Union

from .models import Memory, MemoryStatus, MemoryType


SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    memory_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    memory_type TEXT NOT NULL,
    content TEXT NOT NULL,
    subject TEXT NOT NULL,
    scope TEXT NOT NULL,
    embedding_json TEXT NOT NULL,
    created_at REAL NOT NULL,
    valid_from REAL NOT NULL,
    valid_to REAL,
    last_confirmed REAL NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('active', 'superseded')),
    importance REAL NOT NULL,
    confidence REAL NOT NULL,
    utility REAL NOT NULL,
    source_turn_id TEXT NOT NULL,
    supersedes TEXT,
    superseded_by TEXT,
    FOREIGN KEY(supersedes) REFERENCES memories(memory_id),
    FOREIGN KEY(superseded_by) REFERENCES memories(memory_id)
);
CREATE INDEX IF NOT EXISTS idx_memories_user_status
    ON memories(user_id, status);
CREATE INDEX IF NOT EXISTS idx_memories_subject_scope
    ON memories(user_id, subject, scope);
CREATE TABLE IF NOT EXISTS memory_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    memory_id TEXT NOT NULL,
    related_memory_id TEXT,
    created_at REAL NOT NULL,
    payload_json TEXT NOT NULL
);
"""


class SQLiteMemoryStore:
    def __init__(self, path: Union[str, Path] = ":memory:"):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.executescript(SCHEMA)
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "SQLiteMemoryStore":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    def add(self, memory: Memory) -> Memory:
        with self.connection:
            self._insert(memory)
            self._event("INSERT", memory.memory_id)
        return memory

    def get(self, memory_id: str) -> Optional[Memory]:
        row = self.connection.execute(
            "SELECT * FROM memories WHERE memory_id = ?", (memory_id,)
        ).fetchone()
        return self._from_row(row) if row else None

    def list(
        self,
        user_id: str,
        status: Optional[MemoryStatus] = None,
        subject: Optional[str] = None,
    ) -> List[Memory]:
        clauses = ["user_id = ?"]
        parameters: List[object] = [user_id]
        if status is not None:
            clauses.append("status = ?")
            parameters.append(status.value)
        if subject is not None:
            clauses.append("subject = ?")
            parameters.append(subject)
        rows = self.connection.execute(
            f"SELECT * FROM memories WHERE {' AND '.join(clauses)} ORDER BY created_at",
            parameters,
        ).fetchall()
        return [self._from_row(row) for row in rows]

    def active(self, user_id: str) -> List[Memory]:
        return self.list(user_id=user_id, status=MemoryStatus.ACTIVE)

    def confirm(self, memory_id: str, timestamp: float, confidence: float) -> Memory:
        memory = self._require(memory_id)
        with self.connection:
            self.connection.execute(
                """
                UPDATE memories
                SET last_confirmed = ?, confidence = MAX(confidence, ?)
                WHERE memory_id = ?
                """,
                (timestamp, confidence, memory_id),
            )
            self._event("CONFIRM", memory_id)
        return self._require(memory_id)

    def supersede(self, old_id: str, new_memory: Memory) -> Memory:
        old = self._require(old_id)
        if old.status != MemoryStatus.ACTIVE:
            raise ValueError(f"Memory {old_id} is not active")
        new_memory.supersedes = old_id
        with self.connection:
            self._insert(new_memory)
            self.connection.execute(
                """
                UPDATE memories
                SET status = 'superseded', valid_to = ?, superseded_by = ?
                WHERE memory_id = ?
                """,
                (new_memory.valid_from, new_memory.memory_id, old_id),
            )
            self._event("SUPERSEDE", old_id, new_memory.memory_id)
        return new_memory

    def delete(self, memory_id: str) -> None:
        self._require(memory_id)
        with self.connection:
            self.connection.execute(
                "UPDATE memories SET supersedes = NULL WHERE supersedes = ?", (memory_id,)
            )
            self.connection.execute(
                "UPDATE memories SET superseded_by = NULL WHERE superseded_by = ?", (memory_id,)
            )
            self.connection.execute("DELETE FROM memories WHERE memory_id = ?", (memory_id,))
            self._event("DELETE", memory_id)

    def events(self) -> List[Dict[str, object]]:
        rows = self.connection.execute(
            "SELECT * FROM memory_events ORDER BY event_id"
        ).fetchall()
        return [
            {
                "event_type": row["event_type"],
                "memory_id": row["memory_id"],
                "related_memory_id": row["related_memory_id"],
                "created_at": row["created_at"],
                "payload": json.loads(row["payload_json"]),
            }
            for row in rows
        ]

    def _insert(self, memory: Memory) -> None:
        self.connection.execute(
            """
            INSERT INTO memories (
                memory_id, user_id, memory_type, content, subject, scope,
                embedding_json, created_at, valid_from, valid_to, last_confirmed,
                status, importance, confidence, utility, source_turn_id,
                supersedes, superseded_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                memory.memory_id,
                memory.user_id,
                memory.memory_type.value,
                memory.content,
                memory.subject,
                memory.scope,
                json.dumps(memory.embedding),
                memory.created_at,
                memory.valid_from,
                memory.valid_to,
                memory.last_confirmed,
                memory.status.value,
                memory.importance,
                memory.confidence,
                memory.utility,
                memory.source_turn_id,
                memory.supersedes,
                memory.superseded_by,
            ),
        )

    def _event(
        self,
        event_type: str,
        memory_id: str,
        related_memory_id: Optional[str] = None,
        payload: Optional[Dict[str, object]] = None,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO memory_events (
                event_type, memory_id, related_memory_id, created_at, payload_json
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (event_type, memory_id, related_memory_id, time.time(), json.dumps(payload or {})),
        )

    def _require(self, memory_id: str) -> Memory:
        memory = self.get(memory_id)
        if memory is None:
            raise KeyError(f"Unknown memory: {memory_id}")
        return memory

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Memory:
        return Memory(
            memory_id=row["memory_id"],
            user_id=row["user_id"],
            memory_type=MemoryType(row["memory_type"]),
            content=row["content"],
            subject=row["subject"],
            scope=row["scope"],
            embedding=json.loads(row["embedding_json"]),
            created_at=row["created_at"],
            valid_from=row["valid_from"],
            valid_to=row["valid_to"],
            last_confirmed=row["last_confirmed"],
            status=MemoryStatus(row["status"]),
            importance=row["importance"],
            confidence=row["confidence"],
            utility=row["utility"],
            source_turn_id=row["source_turn_id"],
            supersedes=row["supersedes"],
            superseded_by=row["superseded_by"],
        )
