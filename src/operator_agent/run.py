"""One run: its own database, world, outbox, memory and event list.

A new run starts empty, because Sim Hours uses the same names again in every run.
"""

import asyncio
import json
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import NamedTuple

from .memory import Memory
from .outbox import Outbox, Stopped
from .pipeline import Pipeline
from .state import State
from .world import NotYet, World

SCHEMA = """
CREATE TABLE IF NOT EXISTS session (id INTEGER PRIMARY KEY CHECK (id = 1), envelope TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS answers (key TEXT PRIMARY KEY, answer TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events (
    n INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    virtual_now TEXT NOT NULL,
    payload TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done', 'failed')),
    attempts INTEGER NOT NULL DEFAULT 0,
    note TEXT
);
"""
OUR_ROUNDS = ("session.started", "tick")  # work nobody outside waits for
MAX_ATTEMPTS = 3


class Event(NamedTuple):
    id: str
    kind: str
    virtual_now: str
    payload: dict


Handler = Callable[["Run", Event], Awaitable[str]]


class Run:
    def __init__(self, folder: Path, envelope: dict | None, owner_stopped: Callable[[], bool], make_world=World):
        self.folder = folder
        self.state = State(folder / "run.db")
        self.db = self.state.db
        self.db.executescript(SCHEMA)
        if envelope is not None:
            self.db.execute("INSERT OR IGNORE INTO session VALUES (1, ?)", (json.dumps(envelope),))
        self.envelope = json.loads(self.db.execute("SELECT envelope FROM session").fetchone()[0])
        self._owner_stopped = owner_stopped
        world = self.envelope["world"]
        self.world = make_world(world["mcp_url"], world.get("operator_token"), folder)
        self.outbox = Outbox(self.envelope["run_id"], self.db, self.world, self.stopped)
        self.memory = Memory(self.db)
        self.pipeline = Pipeline(self.db)
        self._one_at_a_time = asyncio.Lock()
        self.busy: set[str] = set()

    def stopped(self) -> bool:
        return self.state.is_stopped() or self._owner_stopped()

    # First answers
    def first_answer(self, key: str) -> dict | None:
        row = self.db.execute("SELECT answer FROM answers WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def keep_answer(self, key: str, answer: dict) -> dict:
        self.db.execute("INSERT OR IGNORE INTO answers VALUES (?, ?)", (key, json.dumps(answer)))
        return self.first_answer(key)

    def now(self) -> str:
        """The run's own clock: the time on the newest event."""
        row = self.db.execute("SELECT virtual_now FROM events ORDER BY n DESC LIMIT 1").fetchone()
        return row[0] if row else self.envelope["virtual_now"]

    # Events
    def record(self, event: Event) -> bool:
        """Save an event before anything acts on it. False means it came before."""
        saved = self.db.execute(
            "INSERT OR IGNORE INTO events (event_id, kind, virtual_now, payload) VALUES (?, ?, ?, ?)",
            (event.id, event.kind, event.virtual_now, json.dumps(event.payload)),
        )
        return saved.rowcount == 1

    def open_events(self) -> list[Event]:
        rows = self.db.execute(
            "SELECT event_id, kind, virtual_now, payload FROM events WHERE status = 'open' ORDER BY n"
        ).fetchall()
        return [Event(id, kind, now, json.loads(payload)) for id, kind, now, payload in rows]

    def unfinished(self) -> list[str]:
        """Events that are still open or were given up on, with the last reason."""
        rows = self.db.execute("SELECT kind, status, note FROM events WHERE status != 'done' ORDER BY n")
        return [f"{kind} ({status}: {(note or 'no reason noted')[:300]})" for kind, status, note in rows]

    async def handle(self, event: Event, handler: Handler) -> tuple[bool, str]:
        """Work on one event at a time, in order. Returns (finished, note)."""
        self.busy.add(event.id)
        try:
            async with self._one_at_a_time:
                return await self._handle(event, handler)
        finally:
            self.busy.discard(event.id)

    async def make_way(self, event_id: str) -> None:
        """Called between the steps of our own rounds (start, tick): whoever waits for an answer goes first.

        The lock serves its queue in order, so we get it back after everybody who was already waiting.
        """
        while self.is_our_round(event_id) and any(not self.is_our_round(id) for id in self.busy):
            self._one_at_a_time.release()
            await self._one_at_a_time.acquire()

    def is_our_round(self, event_id: str) -> bool:
        row = self.db.execute("SELECT kind FROM events WHERE event_id = ?", (event_id,)).fetchone()
        return bool(row) and row[0] in OUR_ROUNDS

    def mails_after(self, event_id: str) -> list[Event]:
        rows = self.db.execute(
            "SELECT event_id, kind, virtual_now, payload FROM events WHERE kind = 'mail.received'"
            " AND n > (SELECT n FROM events WHERE event_id = ?)", (event_id,)
        ).fetchall()  # fmt: skip
        return [Event(id, kind, now, json.loads(payload)) for id, kind, now, payload in rows]

    async def _handle(self, event: Event, handler: Handler) -> tuple[bool, str]:
        status, attempts, note = self.db.execute(
            "SELECT status, attempts, note FROM events WHERE event_id = ?", (event.id,)
        ).fetchone()
        if status != "open":
            return status == "done", note or ""
        if self.stopped():
            return False, "stopped"
        try:
            note = await handler(self, event)
        except Stopped:
            return False, "stopped"  # stays open, so a resume can finish it
        except NotYet as error:  # stays open and uses up no attempt
            note = f"{type(error).__name__}: {error}"[:500]
            self.db.execute("UPDATE events SET note = ? WHERE event_id = ?", (note, event.id))
            return False, note
        except Exception as error:
            note = f"{type(error).__name__}: {error}"[:500]
            status = "failed" if attempts + 1 >= MAX_ATTEMPTS else "open"
        else:
            status = "done"
        self.db.execute(
            "UPDATE events SET status = ?, attempts = attempts + 1, note = ? WHERE event_id = ?", (status, note, event.id)
        )
        return status == "done", note
