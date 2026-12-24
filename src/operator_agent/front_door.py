"""The front door: the five tools of Operator contract v1.

Sim Hours calls describe, start_session, deliver, status and stop. A repeated
call gets the first answer back and does nothing new.
"""

import asyncio
import logging
from pathlib import Path

from .run import Event, Handler, Run
from .state import State
from .world import World

log = logging.getLogger(__name__)

ANSWER_WITHIN_S = 40  # deliver has 60 s; the rest is spare for the network
STOP_WITHIN_S = 10  # stop has 15 s


async def record_only(run: Run, event: Event) -> str:
    """Stands in until the agents exist: the event is saved, and nothing is sent."""
    return f"Recorded {event.kind}. No agent is connected yet."


class FrontDoor:
    def __init__(self, data: Path, handler: Handler = record_only, *, make_world=World, answer_within_s=ANSWER_WITHIN_S):
        self._runs_folder = data / "runs"
        self._owner = State(data / "state.db")  # the owner's own stop switch, across all runs
        self._owner.db.execute(
            "CREATE TABLE IF NOT EXISTS runs (n INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT UNIQUE)"
        )
        self._handler = handler
        self._make_world = make_world
        self._answer_within_s = answer_within_s
        self._locks: dict[str, asyncio.Lock] = {}
        self._tasks: set[asyncio.Task] = set()
        self.run = self._last_run()

    # The five tools

    async def describe(self) -> dict:
        return {"contract": "operator", "contract_version": "1", "name": "addisflow-operator", "version": "0.2.0"}

    async def start_session(self, args: dict) -> dict:
        run_id = args["run_id"]
        async with self._lock(f"start:{run_id}"):
            known = self._owner.db.execute("SELECT 1 FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            run = self._open(run_id, args)
            first = run.first_answer("start")
            if first:
                return first
            if self._owner.is_stopped():
                answer = {"accepted": False, "message": "The owner has stopped this agent. Run: operator-agent resume"}
                return run.keep_answer("start", answer)
            if not known:
                self._owner.db.execute("INSERT INTO runs (run_id) VALUES (?)", (run_id,))
            self.run = run
            goal = args.get("goal") or {}
            for topic, text in (
                ("brief", args.get("brief")),
                ("goal", goal.get("text")),
                ("goal measure", goal.get("measure")),
            ):
                if text:
                    run.memory.remember("business", "owner", topic, text, source="start_session", at=args["virtual_now"])
            self._background(self._read_tool_list(run))
            return run.keep_answer("start", {"accepted": True, "message": "Session open."})

    async def deliver(self, args: dict) -> dict:
        event = Event(args["event_id"], args["kind"], args["virtual_now"], args.get("payload") or {})
        run = self.run
        if run is None:
            return {"event_id": event.id, "status": "ignored", "summary": "No session is open."}
        key = f"event:{event.id}"
        async with self._lock(key):
            first = run.first_answer(key)
            if first:
                return first
            if run.stopped():
                return run.keep_answer(key, {"event_id": event.id, "status": "ignored", "summary": "Stopped."})
            run.record(event)
            if event.kind == "tick":
                self.finish_open_work(except_for=event.id)
            work = self._background(run.handle(event, self._handler))
            done, _ = await asyncio.wait({work}, timeout=self._answer_within_s)
            finished, note = work.result() if done else (False, "Still working on it.")
            answer = {"event_id": event.id, "status": "handled" if finished else "deferred", "summary": note[:2000]}
            return run.keep_answer(key, answer)

    async def status(self) -> dict:
        if self._owner.is_stopped() or (self.run and self.run.stopped()):
            return {"state": "stopped"}
        return {"state": "working" if self.run and self.run.busy else "idle"}

    async def stop(self, args: dict) -> dict:
        run = self.run
        if run is None:
            return {"stopped": True, "open_actions": 0}
        run.state.set_stopped(True)  # first, before any waiting
        key = f"stop:{args['stop_id']}"
        async with self._lock(key):
            first = run.first_answer(key)
            if first:
                return first
            for _ in range(STOP_WITHIN_S * 20):  # let a write that already left come back
                if run.outbox.in_flight == 0:
                    break
                await asyncio.sleep(0.05)
            answer = {"stopped": run.outbox.in_flight == 0, "open_actions": run.outbox.unfinished()}
            return run.keep_answer(key, answer)

    # Behind the tools

    def finish_open_work(self, except_for: str | None = None) -> None:
        """Pick up events that a crash or a failure left open. Called at start and on every tick."""
        if self.run is None or self.run.stopped():
            return
        for event in self.run.open_events():
            if event.id != except_for and event.id not in self.run.busy:
                self._background(self.run.handle(event, self._handler))

    async def settle(self) -> None:
        """Wait for background work."""
        while self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)

    async def _read_tool_list(self, run: Run) -> None:
        try:
            tools = await run.world.tools()
            log.info("the world offers: %s", ", ".join(sorted(tools)))
        except Exception as error:
            log.warning("could not read the world's tool list yet: %s", error)

    def _open(self, run_id: str, envelope: dict | None) -> Run:
        if self.run is not None and self.run.envelope["run_id"] == run_id:
            return self.run
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in run_id)
        return Run(self._runs_folder / safe, envelope, self._owner.is_stopped, self._make_world)

    def _last_run(self) -> Run | None:
        row = self._owner.db.execute("SELECT run_id FROM runs ORDER BY n DESC LIMIT 1").fetchone()
        self.run = None
        return self._open(row[0], None) if row else None

    def _lock(self, key: str) -> asyncio.Lock:
        return self._locks.setdefault(key, asyncio.Lock())

    def _background(self, work) -> asyncio.Task:
        task = asyncio.create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task
