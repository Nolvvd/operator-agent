"""A pretend market and a scripted model, to run the whole team without a network."""

import json
from collections import defaultdict

import httpx
from fakes import FakeServer

from operator_agent.model import Model, Route
from operator_agent.state import State

BRIEF = """You work for Lemlem Books. The owner is Lemlem.
We sell the Shelf Audit: a two-day check of a shop's stock records. The price is USD 900.
It does not include repairs. In March we found 212 missing titles for a shop in Adama."""

BRIEF_READ = {
    "business": "Lemlem Books",
    "owner_name": "Lemlem",
    "products": [{
        "id": "shelf-audit", "name": "Shelf Audit", "delivers": "A two-day check of stock records",
        "price_usd": 900, "price_quote": "The price is USD 900", "does_not_do": ["repairs"],
        "claims": [
            {"text": "Found 212 missing titles for one shop.", "quote": "we found 212 missing titles", "evidence": "owner's brief"},
            {"text": "Used by 40 shops.", "quote": "used by 40 shops", "evidence": "none"},
        ],
    }],
    "rules": [{"text": "Repairs are not included.", "quote": "It does not include repairs"}],
}  # fmt: skip


class Market(FakeServer):
    """Mail, calendar, pipeline, approvals and delivery. Every write takes an idempotency key."""

    WRITES = ("mail_send", "calendar_book", "pipeline_update", "approvals_request", "delivery_submit_order")

    def __init__(self, prospects=("Yonas",)):
        super().__init__({name: self._write(name) for name in self.WRITES})
        self.tools["pipeline_list"] = lambda args: {
            "prospects": [p if isinstance(p, dict) else {"id": p, "company": f"{p}'s shop"} for p in prospects]
        }
        self.schemas = {name: {"idempotency_key": {}} if name in self.WRITES else {} for name in self.tools}
        self.done = defaultdict(list)  # tool -> the writes that really happened
        self.crash_on = None  # a tool that acts and then takes our process down, once
        self._by_key = {}

    def _write(self, name):
        def write(args):
            key = args.pop("idempotency_key")
            if key not in self._by_key:
                self.done[name].append(args)
                self._by_key[key] = {"id": f"{name}-{len(self.done[name])}", "approval_id": f"A{len(self.done[name])}"}
            if self.crash_on == name:
                self.crash_on = None
                raise KeyboardInterrupt
            return {"ok": True, "data": self._by_key[key]}

        return write

    def mails(self, person="Yonas"):
        return [mail["body"] for mail in self.done["mail_send"] if mail["to"] == person]


class Script:
    """Stands in for the model. Each agent has a list of answers; with none left it proposes nothing."""

    def __init__(self, **answers):
        self.answers = defaultdict(list, {agent: list(given) for agent, given in answers.items()})
        self.asked = []  # (agent, system, user)
        self.down = False

    def _answer(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            return httpx.Response(503)
        system, user = (m["content"] for m in json.loads(request.content)["messages"])
        agent = system.split()[3] if system.startswith("You are the") else "ranking" if system.startswith("You sort") else "intake"
        self.asked.append((agent, system, user))
        answer = self.answers[agent].pop(0) if self.answers[agent] else {}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(answer)}}]})

    def model(self) -> Model:
        route = Route("https://model.example", "key", "scripted", paid=False)
        return Model(State(":memory:").db, routes=lambda tier: [route], transport=httpx.MockTransport(self._answer))

    def count(self, agent):
        return sum(asked[0] == agent for asked in self.asked)


def act(kind, body="", **fields):
    return {"reason": "test", "actions": [{"kind": kind, "body": body, **fields}]}
