"""The pipeline: who the prospects are, where each one stands, and every message with them."""

import json
import sqlite3
from typing import NamedTuple

from .state import person_key

SCHEMA = """
CREATE TABLE IF NOT EXISTS people (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, details TEXT NOT NULL, stage TEXT NOT NULL DEFAULT 'new', reason TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS messages (
    n INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL UNIQUE, person TEXT NOT NULL, direction TEXT NOT NULL CHECK (direction IN ('in', 'out')),
    text TEXT NOT NULL, at TEXT NOT NULL
);
"""

ENDED = {"declined", "opted_out", "handed_to_owner", "pilot_ordered"}


class Person(NamedTuple):
    id: str  # lower case, for matching
    name: str  # exactly as the world writes it, for its tools
    details: dict
    stage: str
    reason: str


class Message(NamedTuple):
    direction: str
    text: str
    at: str


class Pipeline:
    def __init__(self, db: sqlite3.Connection):
        self._db = db
        self._db.executescript(SCHEMA)

    def meet(self, person: str, details: dict | None = None) -> None:
        """Add a person, or update what the world says about them. Their stage stays."""
        self._db.execute("INSERT OR IGNORE INTO people (id, name, details) VALUES (?, ?, '{}')", (person_key(person), person))
        if details:
            self._db.execute("UPDATE people SET details = ? WHERE id = ?", (json.dumps(details), person_key(person)))

    def move(self, person: str, stage: str, reason: str = "") -> None:
        self.meet(person)
        self._db.execute("UPDATE people SET stage = ?, reason = ? WHERE id = ?", (stage, reason, person_key(person)))

    def person(self, person: str) -> Person | None:
        return next((p for p in self.people() if p.id == person_key(person)), None)

    def people(self) -> list[Person]:
        rows = self._db.execute("SELECT id, name, details, stage, reason FROM people ORDER BY rowid")
        return [Person(id, name, json.loads(details), stage, reason) for id, name, details, stage, reason in rows]

    def add_message(self, key: str, person: str, direction: str, text: str, at: str) -> None:
        self.meet(person)
        self._db.execute(
            "INSERT OR IGNORE INTO messages (key, person, direction, text, at) VALUES (?, ?, ?, ?, ?)",
            (key, person_key(person), direction, text, at),
        )

    def thread(self, person: str) -> list[Message]:
        rows = self._db.execute(
            "SELECT direction, text, at FROM messages WHERE person = ? ORDER BY n", (person_key(person),)
        )
        return [Message(*row) for row in rows]
