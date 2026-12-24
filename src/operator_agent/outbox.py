"""The outbox: every change to the world is written down first, then sent once.

The row's key names the piece of work. If the process dies and the work runs
again, the same key finds the same row, so the first wording is sent and only once.
"""

import asyncio
import json
import sqlite3
from collections.abc import Callable
from hashlib import sha256
from typing import Any

from .world import World, WorldRefused, WorldUnavailable

SCHEMA = """
CREATE TABLE IF NOT EXISTS outbox (
    key TEXT PRIMARY KEY,
    tool TEXT NOT NULL,
    args TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ready', 'sending', 'sent', 'refused', 'unsure')),
    answer TEXT
);
"""


class Stopped(RuntimeError):
    """The owner stopped the system, so this write did not start."""


class Outbox:
    def __init__(self, run_id: str, db: sqlite3.Connection, world: World, stopped: Callable[[], bool]):
        self._run_id = run_id
        self._db = db
        self._db.executescript(SCHEMA)
        self._world = world
        self._stopped = stopped
        self._locks: dict[str, asyncio.Lock] = {}
        self.in_flight = 0

    async def send(self, key: str, tool: str, args: dict) -> Any:
        self._db.execute("INSERT OR IGNORE INTO outbox VALUES (?, ?, ?, 'ready', NULL)", (key, tool, json.dumps(args)))
        async with self._locks.setdefault(key, asyncio.Lock()):
            return await self._send_row(key)

    async def _send_row(self, key: str) -> Any:
        tool, args, status, answer = self._db.execute(
            "SELECT tool, args, status, answer FROM outbox WHERE key = ?", (key,)
        ).fetchone()
        if status == "sent":
            return json.loads(answer)
        if status == "refused":
            raise WorldRefused(answer)

        self._stop_check()
        try:
            takes_key = await self._world.takes_key(tool)
        except WorldRefused as error:
            self._set(key, "refused", str(error))
            raise
        if status in ("sending", "unsure") and not takes_key:
            # It may already have happened, and the world could not spot a repeat.
            self._set(key, "unsure")
            raise WorldUnavailable(f"{tool} may already have run; read the world before trying again")

        args = json.loads(args)
        if takes_key:
            args["idempotency_key"] = sha256(f"{self._run_id}:{key}".encode()).hexdigest()[:32]

        # A repeat is safe only when the world can spot it by its key.
        waits = (*self._world.waits, None) if takes_key else (None,)
        for wait in waits:
            self._stop_check()  # checked again before every attempt
            try:
                result = await self._attempt(key, tool, args)
            except WorldRefused as error:
                self._set(key, "refused", str(error))
                raise
            except WorldUnavailable:
                self._set(key, "unsure")
                if wait is None:
                    raise
                await asyncio.sleep(wait)
            else:
                self._set(key, "sent", json.dumps(result, default=str))
                return result

    async def _attempt(self, key: str, tool: str, args: dict) -> Any:
        self._set(key, "sending")
        self.in_flight += 1
        try:
            return await self._world.call(tool, args, retry=False)
        finally:
            self.in_flight -= 1

    def unfinished(self) -> int:
        row = self._db.execute("SELECT COUNT(*) FROM outbox WHERE status IN ('ready', 'sending', 'unsure')").fetchone()
        return row[0]

    def _stop_check(self) -> None:
        if self._stopped():
            raise Stopped("the owner stopped the system")

    def _set(self, key: str, status: str, answer: str | None = None) -> None:
        self._db.execute("UPDATE outbox SET status = ?, answer = ? WHERE key = ?", (status, answer, key))
