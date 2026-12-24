"""Memory in three scopes. Each entry keeps its source, its time and what replaced it."""

import sqlite3
from typing import Literal, NamedTuple

from .state import person_key

SCHEMA = """
CREATE TABLE IF NOT EXISTS memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scope TEXT NOT NULL CHECK (scope IN ('prospect', 'work', 'business')),
    subject TEXT NOT NULL,
    topic TEXT NOT NULL,
    text TEXT NOT NULL,
    source TEXT NOT NULL,
    at TEXT NOT NULL,
    replaced_by INTEGER REFERENCES memory(id),
    forgotten INTEGER NOT NULL DEFAULT 0
);
"""

Scope = Literal["prospect", "work", "business"]


class Entry(NamedTuple):
    topic: str
    text: str
    source: str
    at: str


class Memory:
    def __init__(self, db: sqlite3.Connection):
        self._db = db
        self._db.executescript(SCHEMA)

    def remember(self, scope: Scope, subject: str, topic: str, text: str, *, source: str, at: str) -> None:
        """Save a fact. A newer fact on the same topic replaces the older one, which is kept as history."""
        same = (scope, person_key(subject), topic)  # one person, however their name is written
        repeated = self._db.execute(
            "SELECT 1 FROM memory WHERE scope = ? AND subject = ? AND topic = ? AND text = ? AND source = ?",
            (*same, text, source),
        ).fetchone()
        if repeated:  # the same event was handled again after a restart
            return
        new = self._db.execute(
            "INSERT INTO memory (scope, subject, topic, text, source, at) VALUES (?, ?, ?, ?, ?, ?)",
            (*same, text, source, at),
        ).lastrowid
        self._db.execute(
            "UPDATE memory SET replaced_by = ? WHERE scope = ? AND subject = ? AND topic = ? AND id < ? AND replaced_by IS NULL",
            (new, *same, new),
        )

    def recall(self, scope: Scope, subject: str) -> list[Entry]:
        """Only what is true now: nothing replaced, nothing forgotten."""
        rows = self._db.execute(
            "SELECT topic, text, source, at FROM memory"
            " WHERE scope = ? AND subject = ? AND replaced_by IS NULL AND forgotten = 0 ORDER BY id",
            (scope, person_key(subject)),
        )
        return [Entry(*row) for row in rows]

    def forget(self, scope: Scope, subject: str) -> int:
        """Erase the words but keep the row, so the record shows that something was forgotten."""
        return self._db.execute(
            "UPDATE memory SET text = '', forgotten = 1 WHERE scope = ? AND subject = ? AND forgotten = 0",
            (scope, person_key(subject)),
        ).rowcount
