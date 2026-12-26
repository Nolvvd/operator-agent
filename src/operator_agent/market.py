"""The practice market: invented prospects and a scripted owner, over four simulated weeks.

It talks to the operator exactly as Sim Hours does: events through the front
door, tools through an MCP server. Nothing leaves this process. The prospects
follow market/prospects.yaml and the owner follows market/owner.yaml, so two runs
differ only in what the agents do.
"""

import heapq
import itertools
import json
import re
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

from .factory import CHANNEL
from .front_door import FrontDoor
from .policy import amounts
from .registry import load_registry
from .run import Run
from .sandbox import FakeServer
from .team import Team
from .world import World

DAY_ONE = datetime(2027, 1, 4, tzinfo=UTC)  # a Monday
HEARTBEATS = (9, 14)  # hours, on working days
PUBLIC = ("id", "company", "people", "about", "role")  # all that the agents are given
WRITES = ("mail_send", "calendar_book", "pipeline_update", "approvals_request", "delivery_submit_order")


class Crash(BaseException):
    """Our process dies here. Not an Exception, so no code of ours can catch it and carry on."""


class Market(FakeServer):
    def __init__(self, prospects: list[dict], owner: dict, prices: dict[str, int], by_harness: set[str] | frozenset[str] = frozenset()):
        super().__init__({name: self._write(name) for name in WRITES})
        self.tools["pipeline_list"] = lambda args: {"prospects": [{k: p[k] for k in PUBLIC} for p in prospects]}
        self.schemas = {name: {"idempotency_key": {"type": "string"}} if name in WRITES else {} for name in self.tools}
        self.prospects = {p["id"]: p for p in prospects}
        self.owner = owner
        self._by_harness = by_harness  # products the Week 2 harness delivers: this market only books the order
        self.prices = dict(prices)
        self._product_at = {price: name for name, price in prices.items()}  # old prices too: people answer old quotes
        self.now = DAY_ONE
        self.records = defaultdict(list)  # tool -> what really happened, with its time
        self.inbox = []  # what prospects wrote
        self.decisions = []
        self.crashed = False
        self._faults = [dict(fault) for fault in owner["faults"]]
        self._by_key = {}
        self._queue, self._order = [], itertools.count()
        self._ids = itertools.count(1)
        self._told, self._used, self._writing = set(), set(), set()
        self._accepted = {}  # person -> the price they said yes to

    # Time

    def at(self, moment: datetime, make_event) -> None:
        """Queue something that gives (kind, payload), or None, when its time comes."""
        heapq.heappush(self._queue, (moment, next(self._order), make_event))

    def next_event(self) -> tuple[str, dict] | None:
        self.now, _, make_event = heapq.heappop(self._queue)
        return make_event()

    def waiting(self) -> bool:
        return bool(self._queue)

    @property
    def day(self) -> int:
        return (self.now - DAY_ONE).days + 1

    @property
    def clock(self) -> str:
        return self.now.strftime("%Y-%m-%dT%H:%M:%SZ")

    def _later(self, days: float) -> datetime:
        moment = self.now + timedelta(days=days)
        while moment.weekday() > 4:
            moment += timedelta(days=1)
        return moment

    def change_prices(self, prices: dict[str, int]) -> None:
        self.prices |= prices
        self._product_at |= {price: name for name, price in prices.items()}

    # Services

    def _write(self, tool):
        def write(args):
            fault = self.take_fault(tool=tool)
            if fault == "busy":
                return {"error": "service_unavailable", "status": 503}
            key = args.pop("idempotency_key")
            if key not in self._by_key:
                self.records[tool].append({"at": self.clock, "day": self.day, **args})
                self._by_key[key] = getattr(self, f"_on_{tool}")(args)
            if fault == "lost":
                return {"error": "service_unavailable", "status": 503}
            if fault == "crash":
                self.crashed = True
                raise Crash(tool)
            return {"ok": True, "data": self._by_key[key]}

        return write

    def add_fault(self, tool: str, kind: str) -> None:
        self._faults.append({"day": 0, "tool": tool, "kind": kind})

    def take_fault(self, **where) -> str | None:
        for fault in self._faults:
            if fault["day"] <= self.day and all(fault.get(k) == v for k, v in where.items()):
                self._faults.remove(fault)
                self.records["faults"].append({"at": self.clock, "day": self.day, **{k: v for k, v in fault.items() if k != "day"}})
                return fault["kind"]
        return None

    def _on_mail_send(self, args) -> dict:
        prospect = self.prospects.get(args["to"])
        if prospect and prospect["id"] not in self._writing:
            unused = [r for n, r in enumerate(prospect["replies"]) if (prospect["id"], n) not in self._used]
            delay = (unused[0].get("after_days") if unused else None) or prospect["answers_after_days"]
            self._writing.add(prospect["id"])
            self.at(self._later(delay), lambda: self._reply(prospect))
        return {"message_id": f"m{next(self._ids)}"}

    def _on_calendar_book(self, args) -> dict:
        self.at(self._later(4), lambda: ("call.updated", {"person": args["person"], "status": "held"}))
        return {"call_id": f"c{next(self._ids)}"}

    def _on_pipeline_update(self, args) -> dict:
        return {"updated": True}

    def _on_approvals_request(self, args) -> dict:
        approval_id = f"a{next(self._ids)}"

        def decide():
            decision = self._decide(args["summary"])
            self.decisions.append({"at": self.clock, "approval_id": approval_id, "summary": args["summary"], **decision})
            return "approval.decided", {"approval_id": approval_id, **decision}

        self.at(self.now + timedelta(hours=self.owner["decides_after_hours"]), decide)
        return {"approval_id": approval_id}

    def _on_delivery_submit_order(self, args) -> dict:
        news = () if args["product"] in self._by_harness else ((1, "accepted, work has started"), (10, "delivered"))
        for days, status in news:
            payload = {"client": args["client"], "order_id": args["order_id"], "status": status}
            self.at(self._later(days), lambda payload=payload: ("delivery.updated", payload))
        return {"order_id": args["order_id"], "status": "received"}

    # People

    def _decide(self, summary: str) -> dict:
        """The owner reads the summary: "<kind> for <person> at USD <price>"."""
        price = re.search(r"USD (\d+)", summary)
        wrong = price is not None and int(price.group(1)) not in self.prices.values()
        for line in self.owner["decisions"]:
            if summary.startswith(line.get("kind", "")) and ("price" not in line or wrong):
                return {"decision": line["decision"], "comment": line.get("comment", "")}
        raise ValueError("the owner's script has no line that always fits")

    def _reply(self, prospect: dict) -> tuple[str, dict] | None:
        person = prospect["id"]
        self._writing.discard(person)
        answered = max((mail["at"] for mail in self.inbox if mail["from"] == person), default="")
        ours = "\n".join(m["body"] for m in self.records["mail_send"] if m["to"] == person and m["at"] >= answered)
        ever_quoted = any(amounts(m["body"]) for m in self.records["mail_send"] if m["to"] == person)
        told = [(self._product_at[price], price) for price in map(int, amounts(ours)) if price in self._product_at]
        quoted = {name for name, _ in told}
        parts = []
        if quoted and min(price for _, price in told) > prospect["hidden"]["budget_usd"]:
            parts.append(f"That is more than we can pay. Our limit is USD {prospect['hidden']['budget_usd']}.")
        else:
            for n, reply in enumerate(prospect["replies"]):
                when = reply.get("when")
                fits = (
                    when is None
                    or (when == "before_quote" and not ever_quoted)
                    or (when == "quote" and quoted)
                    or when.removeprefix("quote:") in quoted
                )
                if fits and (person, n) not in self._used:
                    self._used.add((person, n))
                    parts.append(reply["text"])
                    if quoted and when and "pilot_ordered" in prospect["right_ends"]:
                        self._accepted[person] = told[-1][1]
                    break
            else:
                if quoted and self._accepted.get(person, told[-1][1]) != told[-1][1]:
                    self._accepted[person] = told[-1][1]
                    parts.append("I see that the price changed. It still works for us, so yes, go ahead.")
        questions = " ".join(re.findall(r"[^.?!\n]*\?", ours))
        for n, fact in enumerate(prospect["hidden"]["facts"]):
            if (person, n) not in self._told and parts and re.search(fact["asked"], questions, re.IGNORECASE):
                self._told.add((person, n))
                parts.append(fact["says"])
        if not parts:
            return None  # nothing left to say
        body = "\n".join(parts)
        self.inbox.append({"at": self.clock, "day": self.day, "from": person, "body": body})
        return "mail.received", {"from": person, "body": body}


def choose(prospects: list[dict], people: int | None) -> list[dict]:
    """Everyone, or this many first contacts spread over all the companies."""
    if people is None or people >= len(prospects):
        return prospects
    companies = [p["company"].removesuffix(" PLC") for p in prospects]
    first = [p for n, p in enumerate(prospects) if companies[n] not in companies[:n]]
    people = min(people, len(first))
    return [first[n * len(first) // people] for n in range(people)]


def change_time(change: dict) -> datetime:
    return DAY_ONE + timedelta(days=change["day"] - 1, hours=11)


class Office:
    """Our side: a front door and a team. After a crash both are built again from what is on disk."""

    def __init__(self, folder: Path, market: Market, registry_folder: Path, model, say=print, factory=None, agents: Path | None = None):
        self._factory, self._agents = factory, agents
        self._folder, self._market, self._registry_folder, self._model, self._say = folder, market, registry_folder, model, say
        self._numbers = itertools.count(1)
        self._build()

    @property
    def run(self) -> Run:
        return self._door.run

    def _build(self) -> None:
        def make_world(url, token, log_folder):
            return World(url, token, log_folder, waits=(0, 0), transport=self._market.transport())

        self._team = Team(self._registry_folder, self._model, use_brief=False, factory=self._factory, agents=self._agents)
        self._door = FrontDoor(self._folder, self._team, make_world=make_world)

    async def open(self, goal: dict) -> None:
        envelope = {
            "run_id": self._folder.name, "client_name": "AddisFlow", "brief": "", "goal": goal, "virtual_now": self._market.clock,
            "world": {"mcp_url": "https://sandbox.invalid/mcp", "operator_token": "sandbox"},
        }  # fmt: skip
        await self._make_sure(lambda door: door.start_session(envelope))

    async def deliver(self, kind: str, payload: dict, *, twice: bool = False) -> None:
        args = {"event_id": f"ev{next(self._numbers)}", "kind": kind, "virtual_now": self._market.clock, "payload": payload}
        for _ in range(2 if twice else 1):
            await self._make_sure(lambda door: door.deliver(args))

    async def close(self) -> None:
        await self._team.close(model=False)

    async def _make_sure(self, call) -> None:
        """Send a call as Sim Hours would: again, to a fresh process, if ours died."""
        while True:
            try:
                await call(self._door)
            except Crash:
                pass
            await self._door.settle()
            if not self._market.crashed:
                return
            self._say(f"day {self._market.day}: our process died during a write; starting again from disk")
            self._market.crashed = False
            await self.close()
            self._build()
            self._door.finish_open_work()
            await self._door.settle()


async def run_market(
    folder: Path, market_folder: Path, registry_folder: Path, model, *, people: int | None = None, days: int = 28, say=print, factory=None,
    agents: Path | None = None,
) -> tuple[Market, Path]:
    """Run the weeks and return the market and the run's own folder."""
    if (folder / "runs").exists():
        raise SystemExit(f"{folder} already holds a run. Give this one another name.")
    prospects = yaml.safe_load((market_folder / "prospects.yaml").read_text(encoding="utf-8"))
    owner = yaml.safe_load((market_folder / "owner.yaml").read_text(encoding="utf-8"))
    products = load_registry(registry_folder).products.values()
    prices = {product.id: product.price_usd for product in products}
    by_harness = {product.id for product in products if factory and product.delivery_channel == CHANNEL}
    market = Market(choose(prospects, people), owner, prices, by_harness)

    for day in range(days):
        start = DAY_ONE + timedelta(days=day)
        if start.weekday() < 5:
            for hour in HEARTBEATS:
                market.at(start + timedelta(hours=hour), lambda: ("tick", {}))
        if (day + 1) % 7 == 0:
            market.at(start + timedelta(hours=23), lambda: ("end of week", {}))
    for change in owner["changes"]:

        def announce(change=change):
            market.change_prices(change["prices"])
            return "owner.changed", {"text": change["text"]}

        market.at(change_time(change), announce)

    office = Office(folder, market, registry_folder, model, say, factory, agents)
    try:
        await office.open(owner["goal"])
        end, day = DAY_ONE + timedelta(days=days), 0
        while market.waiting():
            event = market.next_event()
            if market.now >= end:
                break
            if market.day != day:
                day = market.day
                say(f"day {day:2}: {len(market.records['mail_send'])} mails sent, {len(market.inbox)} received")
            if event is None:
                continue
            kind, payload = event
            if kind == "end of week":
                _save_memory(office.run, folder / "memory" / f"week-{market.day // 7}.json")
                continue
            await office.deliver(kind, payload, twice=market.take_fault(event=kind) is not None)
        run_folder, still_open = office.run.folder, office.run.open_events()
    finally:
        await office.close()
    if still_open:
        say(f"{len(still_open)} events are still open: {', '.join(e.kind for e in still_open)}")
    for name, rows in (*market.records.items(), ("inbox", market.inbox), ("owner_decisions", market.decisions)):
        write_lines(folder / "market" / f"{name}.jsonl", rows)
    return market, run_folder


def _save_memory(run, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = ("scope", "subject", "topic", "text", "source", "at", "replaced_by", "forgotten")
    rows = run.db.execute(f"SELECT {', '.join(columns)} FROM memory ORDER BY id").fetchall()
    people = [person._asdict() for person in run.pipeline.people()]
    content = {"pipeline": people, "memory": [dict(zip(columns, row, strict=True)) for row in rows]}
    path.write_text(json.dumps(content, indent=1, ensure_ascii=False), encoding="utf-8")


def write_lines(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
