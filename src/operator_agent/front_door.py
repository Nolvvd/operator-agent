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

ANSWER_WITHIN_S = 50  # deliver has 60 s; the rest is spare for the network
STOP_WITHIN_S = 10  # stop has 15 s


async def record_only(run: Run, event: Event) -> str:
    """Saves the event and sends nothing. Used to look at a new market safely."""
    if event.kind == "session.started":
        log.info("the world offers: %s", ", ".join(sorted(await run.world.tools())))
    return f"Recorded {event.kind}. Recording only: no agent is connected."


class FrontDoor:
    def __init__(self, data: Path, handler: Handler = record_only, *, make_world=World, answer_within_s=ANSWER_WITHIN_S, retry_after_s=None):
        self._runs_folder = data / "runs"
        self._owner = State(data / "state.db")  # the owner's own stop switch, across all runs
        self._owner.db.execute(
            "CREATE TABLE IF NOT EXISTS runs (n INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT UNIQUE)"
        )
        self._handler = handler
        self._make_world = make_world
        self._answer_within_s = answer_within_s
        self._retry_after_s = retry_after_s  # look again at open work this often; None: only when an event comes
        self._locks: dict[str, asyncio.Lock] = {}
        self._tasks: set[asyncio.Task] = set()
        self._opened: dict[str, Run] = {}
        self.run = self._last_run()  # the session started last

    # The five tools

    async def describe(self) -> dict:
        return {"contract": "operator", "contract_version": "1", "name": "addisflow-operator", "version": "0.3.0"}

    async def start_session(self, args: dict) -> dict:
        run_id = args["run_id"]
        async with self._lock(f"start:{run_id}"):
            run = self._open(run_id, args)
            first = run.first_answer("start")
            if first:
                if first["accepted"]:
                    self._make_current(run_id, run)
                return first
            if self._owner.is_stopped():
                answer = {"accepted": False, "message": "The owner has stopped this agent. Run: operator-agent resume"}
                return run.keep_answer("start", answer)
            self._make_current(run_id, run)
            if not args["world"].get("operator_token"):
                # The contract check leaves the token out. In a real run this line is the first clue.
                log.warning("start_session came without operator_token; world fields: %s", sorted(args["world"]))
            goal = args.get("goal") or {}
            for topic, text in (
                ("brief", args.get("brief")),
                ("goal", goal.get("text")),
                ("goal measure", goal.get("measure")),
            ):
                if text:
                    run.memory.remember("business", "owner", topic, text, source="start_session", at=args["virtual_now"])
            opening = Event("session.started", "session.started", args["virtual_now"], {})
            run.record(opening)
            self._background(self._work(run, opening))
            return run.keep_answer("start", {"accepted": True, "message": "Session open."})

    async def deliver(self, args: dict, run_id: str | None = None) -> dict:
        event = Event(args["event_id"], args["kind"], args["virtual_now"], args.get("payload") or {})
        run = self._pick(run_id)
        if run is None:
            return {"event_id": event.id, "status": "ignored", "summary": "No session is open."}
        key = f"event:{event.id}"
        async with self._lock(key):
            first = run.first_answer(key)
            if first:
                return first
            if run.stopped():
                return run.keep_answer(key, {"event_id": event.id, "status": "ignored", "summary": "Stopped."})
            if event.kind == "owner.changed":
                run.state.hold_prices(event.id)  # before anything else, even work that already started
            run.record(event)
            if event.kind != "owner.changed":
                self.finish_open_work(run, except_for=event.id)
            work = self._background(self._work(run, event))
            done, _ = await asyncio.wait({work}, timeout=self._answer_within_s)
            finished, note = work.result() if done else (False, "Still working on it.")
            if event.kind == "owner.changed" and finished:
                self.finish_open_work(run)  # work that was waiting for the change can go on
            answer = {"event_id": event.id, "status": "handled" if finished else "deferred", "summary": note[:2000]}
            return run.keep_answer(key, answer)

    async def status(self, run_id: str | None = None) -> dict:
        run = self._pick(run_id)
        if self._owner.is_stopped() or (run and run.stopped()):
            return {"state": "stopped"}
        return {"state": "working" if run and run.busy else "idle"}

    async def stop(self, args: dict, run_id: str | None = None) -> dict:
        run = self._pick(run_id)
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
            # The switch is on, so nothing new can start. A write that left before it and has no answer yet is counted as open.
            answer = {"stopped": True, "open_actions": run.outbox.unfinished()}
            return run.keep_answer(key, answer)

    # Behind the tools

    def finish_open_work(self, run: Run | None = None, except_for: str | None = None) -> None:
        """Pick up events that a crash or a failure left open. Called at start and on every tick."""
        run = run or self.run
        if run is None or run.stopped():
            return
        for event in run.open_events():
            if event.id != except_for and event.id not in run.busy:
                self._background(self._work(run, event))

    async def _work(self, run: Run, event: Event) -> tuple[bool, str]:
        result = await run.handle(event, self._handler)
        self._use_quiet_time(run)
        return result

    def _use_quiet_time(self, run: Run | None) -> None:
        """Questions to people wait until nobody waits for us."""
        when_idle = getattr(self._handler, "when_idle", None)
        if when_idle and run and not run.busy and not run.stopped():
            self._background(when_idle(run))

    async def keep_trying(self) -> None:
        """Runs beside the relay, so an outage in the world does not leave work lying until the next event."""
        while self._retry_after_s:
            await asyncio.sleep(self._retry_after_s)
            self.finish_open_work()
            self._use_quiet_time(self.run)

    async def settle(self) -> None:
        """Wait for background work."""
        while self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)

    def _open(self, run_id: str, envelope: dict | None) -> Run:
        if run_id not in self._opened:
            safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in run_id)
            self._opened[run_id] = Run(self._runs_folder / safe, envelope, self._owner.is_stopped, self._make_world)
        return self._opened[run_id]

    def _make_current(self, run_id: str, run: Run) -> None:
        self._owner.db.execute("INSERT OR REPLACE INTO runs (run_id) VALUES (?)", (run_id,))
        self.run = run

    def _pick(self, run_id: str | None) -> Run | None:
        """The run a call names, or the last one started when it names none we know.

        The relay says which run a call belongs to, so a contract check cannot stop a market run.
        """
        if run_id and self._owner.db.execute("SELECT 1 FROM runs WHERE run_id = ?", (run_id,)).fetchone():
            return self._open(run_id, None)
        return self.run

    def _last_run(self) -> Run | None:
        row = self._owner.db.execute("SELECT run_id FROM runs ORDER BY n DESC LIMIT 1").fetchone()
        return self._open(row[0], None) if row else None

    def _lock(self, key: str) -> asyncio.Lock:
        return self._locks.setdefault(key, asyncio.Lock())

    def _background(self, work) -> asyncio.Task:
        task = asyncio.create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task
