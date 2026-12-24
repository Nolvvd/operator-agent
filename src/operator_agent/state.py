"""What the gate must remember between runs: stop flag, opt-outs, approvals, decisions.

It is SQLite so that a restart, or a second process, sees the same facts.
"""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS stop_flag (id INTEGER PRIMARY KEY CHECK (id = 1), stopped INTEGER NOT NULL);
INSERT OR IGNORE INTO stop_flag VALUES (1, 0);
CREATE TABLE IF NOT EXISTS opt_outs (person TEXT PRIMARY KEY, source TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS approvals (
    fingerprint TEXT PRIMARY KEY,
    action TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'refused', 'used')),
    decided_by TEXT,
    used_by TEXT,
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
    n INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL, agent TEXT NOT NULL, kind TEXT NOT NULL, person TEXT,
    fingerprint TEXT, tier TEXT NOT NULL, rule TEXT, reason TEXT NOT NULL
);
"""


def person_key(person: str) -> str:
    return person.strip().lower()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class State:
    def __init__(self, path: Path | str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, isolation_level=None)  # every statement commits at once
        self.db.execute("PRAGMA busy_timeout = 5000")
        self.db.executescript(SCHEMA)

    # Kill switch
    def set_stopped(self, stopped: bool) -> None:
        self.db.execute("UPDATE stop_flag SET stopped = ?", (int(stopped),))

    def is_stopped(self) -> bool:
        return bool(self.db.execute("SELECT stopped FROM stop_flag").fetchone()[0])

    # Opt-outs
    def opt_out(self, person: str, source: str) -> None:
        self.db.execute("INSERT OR IGNORE INTO opt_outs VALUES (?, ?, ?)", (person_key(person), source, _now()))

    def has_opted_out(self, person: str) -> bool:
        row = self.db.execute("SELECT 1 FROM opt_outs WHERE person = ?", (person_key(person),)).fetchone()
        return row is not None

    # Approvals
    def ask_owner(self, fingerprint: str, action_json: str) -> None:
        self.db.execute(
            "INSERT OR IGNORE INTO approvals VALUES (?, ?, 'pending', NULL, NULL, ?)", (fingerprint, action_json, _now())
        )

    def approval_status(self, fingerprint: str) -> str | None:
        row = self.db.execute("SELECT status FROM approvals WHERE fingerprint = ?", (fingerprint,)).fetchone()
        return row[0] if row else None

    def decide(self, fingerprint: str, by: str, approved: bool) -> bool:
        changed = self.db.execute(
            "UPDATE approvals SET status = ?, decided_by = ?, at = ? WHERE fingerprint = ? AND status = 'pending'",
            ("approved" if approved else "refused", by, _now(), fingerprint),
        )
        return changed.rowcount == 1

    def use_approval(self, fingerprint: str, key: str) -> bool:
        """Spend an approval on one action key. The same key may ask again after a crash; no other key can."""
        self.db.execute(
            "UPDATE approvals SET status = 'used', used_by = ? WHERE fingerprint = ? AND status = 'approved'",
            (key, fingerprint),
        )
        row = self.db.execute("SELECT used_by FROM approvals WHERE fingerprint = ?", (fingerprint,)).fetchone()
        return row is not None and row[0] == key

    # Decision log
    def log(self, *, agent, kind, person, fingerprint, tier, rule, reason) -> None:
        self.db.execute(
            "INSERT INTO decisions (at, agent, kind, person, fingerprint, tier, rule, reason) VALUES (?,?,?,?,?,?,?,?)",
            (_now(), agent, kind, person, fingerprint, tier, rule, reason),
        )

    def decisions(self) -> list[tuple]:
        return self.db.execute("SELECT agent, kind, person, tier, rule, reason FROM decisions ORDER BY n").fetchall()
