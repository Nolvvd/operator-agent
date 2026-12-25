"""What the gate must remember between runs: stop flag, opt-outs, approvals, decisions.

It is SQLite so that a restart, or a second process, sees the same facts.
"""

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS stop_flag (id INTEGER PRIMARY KEY CHECK (id = 1), stopped INTEGER NOT NULL);
INSERT OR IGNORE INTO stop_flag VALUES (1, 0);
CREATE TABLE IF NOT EXISTS holds (event_id TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS opt_outs (person TEXT PRIMARY KEY, source TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS approvals (
    fingerprint TEXT PRIMARY KEY,
    action TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'refused', 'used', 'void')),
    decided_by TEXT,
    used_by TEXT,
    world_id TEXT,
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

    # Price hold: set the moment the owner changes something, lifted once the records say so too
    def hold_prices(self, event_id: str) -> None:
        self.db.execute("INSERT OR IGNORE INTO holds VALUES (?)", (event_id,))

    def lift_hold(self, event_id: str) -> None:
        self.db.execute("DELETE FROM holds WHERE event_id = ?", (event_id,))

    def prices_on_hold(self) -> bool:
        return self.db.execute("SELECT 1 FROM holds LIMIT 1").fetchone() is not None

    # Opt-outs
    def opt_out(self, person: str, source: str) -> None:
        self.db.execute("INSERT OR IGNORE INTO opt_outs VALUES (?, ?, ?)", (person_key(person), source, _now()))

    def has_opted_out(self, person: str) -> bool:
        row = self.db.execute("SELECT 1 FROM opt_outs WHERE person = ?", (person_key(person),)).fetchone()
        return row is not None

    # Approvals
    def ask_owner(self, fingerprint: str, action_json: str) -> None:
        self.db.execute(
            "INSERT OR IGNORE INTO approvals VALUES (?, ?, 'pending', NULL, NULL, NULL, ?)", (fingerprint, action_json, _now())
        )

    def approval_status(self, fingerprint: str) -> str | None:
        row = self.db.execute("SELECT status FROM approvals WHERE fingerprint = ?", (fingerprint,)).fetchone()
        return row[0] if row else None

    def link_approval(self, fingerprint: str, world_id: str) -> None:
        """Remember the id the owner's approval queue gave this request."""
        self.db.execute("UPDATE approvals SET world_id = ? WHERE fingerprint = ?", (world_id, fingerprint))

    def request_for(self, world_id: str) -> tuple[str, str] | None:
        """The fingerprint and the saved action behind an id from the approval queue."""
        return self.db.execute("SELECT fingerprint, action FROM approvals WHERE world_id = ?", (world_id,)).fetchone()

    def waiting_ids(self) -> list[str]:
        """Requests that the owner has not answered, by the id of the owner's queue."""
        rows = self.db.execute("SELECT world_id FROM approvals WHERE status = 'pending' AND world_id IS NOT NULL ORDER BY rowid")
        return [id for (id,) in rows]

    def approval_id_for(self, key: str) -> str:
        """The id of the approval that this action used."""
        row = self.db.execute("SELECT world_id FROM approvals WHERE used_by = ?", (key,)).fetchone()
        return (row and row[0]) or ""

    def is_waiting(self, person: str, kind: str | None = None, except_key: str | None = None) -> bool:
        """Whether something for this person is already waiting for the owner."""
        rows = self.db.execute("SELECT action FROM approvals WHERE status = 'pending'").fetchall()
        waiting = [json.loads(action) for (action,) in rows]
        return any(
            person_key(a["person"] or "") == person_key(person) and kind in (None, a["kind"]) and a["key"] != except_key
            for a in waiting
        )

    def sent_discount(self, person: str, price: int | None) -> bool:
        """Whether the owner approved this lower price for this person, and it was sent."""
        rows = self.db.execute("SELECT action FROM approvals WHERE status = 'used'").fetchall()
        used = [json.loads(action) for (action,) in rows]
        return any(
            a["kind"] == "send_discount" and person_key(a["person"] or "") == person_key(person) and a["price_usd"] == price
            for a in used
        )

    def void_pending(self, event_id: str) -> list[str]:
        """An owner's change cancels what was waiting. Returns the saved actions, the same ones if asked again."""
        self.db.execute("UPDATE approvals SET status = 'void', decided_by = ? WHERE status = 'pending'", (event_id,))
        rows = self.db.execute("SELECT action FROM approvals WHERE status = 'void' AND decided_by = ?", (event_id,))
        return [action for (action,) in rows]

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
