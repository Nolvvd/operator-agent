"""Pilot orders that go to the Week 2 harness. A small copy of its front door stands in for it here."""

import asyncio
import base64
import hashlib
import hmac
import json
from pathlib import Path

import httpx
import pytest
from fake_market import BRIEF, Script, act
from fake_market import Market as FakeWorld

from operator_agent.factory import Factory, run_harness, shared_secret
from operator_agent.front_door import FrontDoor
from operator_agent.market import run_market
from operator_agent.rules_model import RulesModel
from operator_agent.team import Team
from operator_agent.world import World, WorldRefused, WorldUnavailable

ROOT = Path(__file__).resolve().parents[1]
SECRET = "whsec_" + base64.b64encode(b"a key for the tests only").decode()


class Harness:
    """Checks the signature as the real one does, keeps one order per id, and can be made to fail."""

    def __init__(self, states=("building", "live"), lost=0, down=0, accepts=True):
        self.states, self.lost, self.down, self.accepts = list(states), lost, down, accepts
        self.orders, self.message_ids, self.asked = {}, [], 0

    def transport(self):
        return httpx.MockTransport(self._answer)

    def _answer(self, request):
        id, at = request.headers["webhook-id"], request.headers["webhook-timestamp"]
        digest = hmac.new(b"a key for the tests only", f"{id}.{at}.".encode() + request.content, hashlib.sha256).digest()
        if request.headers["webhook-signature"] != "v1," + base64.b64encode(digest).decode():
            return httpx.Response(401)
        if self.down:
            self.down -= 1
            raise httpx.ConnectError("closed")
        call = json.loads(request.content)["params"]
        args = call["arguments"]
        if call["name"] == "submit_order":
            self.message_ids.append(id)
            if self.accepts:
                self.orders.setdefault(args["order_id"], args)
            if self.lost:
                self.lost -= 1
                raise httpx.ReadTimeout("the answer got lost")
            return self._ok({"accepted": self.accepts, "product_id": "p1", "message": "ok" if self.accepts else "too busy"})
        self.asked += 1
        state = self.states.pop(0) if len(self.states) > 1 else self.states[0]
        if state == "unknown":  # the real one says it this way
            return self._ok({"state": "failed", "note": "unknown order_id", "release": None})
        return self._ok({"order_id": args["order_id"], "state": state, "note": "", "release": "1.0.0" if state == "live" else None})

    @staticmethod
    def _ok(answer):
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {"structuredContent": answer, "isError": False}})


def connect(harness, secret=SECRET):
    factory = Factory(secret, transport=harness.transport())
    factory.waits = (0, 0)
    return factory


def one_buyer(folder, harness):
    """Four weeks with the one buyer who orders a pilot, and the lines of every mail and order."""

    async def go():
        factory = connect(harness)
        try:
            await run_market(folder, ROOT / "market", ROOT / "registry", RulesModel(), people=1, say=lambda _: None, factory=factory)
        finally:
            await factory.close()

    asyncio.run(go())
    read = lambda name: [json.loads(line) for line in (folder / "market" / name).read_text().splitlines()]
    return read("mail_send.jsonl"), read("delivery_submit_order.jsonl")


def test_a_pilot_is_built_by_the_harness_and_the_customer_hears_of_it_once(tmp_path):
    harness = Harness()
    mails, booked = one_buyer(tmp_path / "run", harness)
    assert list(harness.orders) == ["pilot-yonas-support-pilot"] and len(booked) == 1
    order = harness.orders["pilot-yonas-support-pilot"]
    assert order["client_name"] == "Habesha Home" and not order["world"]["mcp_url"].startswith("http")
    assert sum("a first version, 1.0.0, is running" in m["body"] for m in mails) == 1
    assert sum("does not follow their own rules yet" in m["body"] for m in mails) == 1
    assert not any("building" in m["body"] for m in mails)
    assert harness.asked == 2  # nobody asks again after "live"


def test_a_lost_answer_repeats_the_same_message_and_makes_one_order(tmp_path):
    harness = Harness(lost=1)
    _, booked = one_buyer(tmp_path / "run", harness)
    assert len(harness.message_ids) == 2 and len(set(harness.message_ids)) == 1
    assert len(harness.orders) == len(booked) == 1


def test_a_closed_harness_loses_no_order(tmp_path):
    harness = Harness(down=7)  # longer than one round of tries
    _, booked = one_buyer(tmp_path / "run", harness)
    assert len(harness.orders) == len(booked) == 1


def test_an_order_the_harness_turns_down_is_not_booked(tmp_path):
    async def go():
        market, harness = FakeWorld(), Harness(accepts=False)
        hand = {"to": "pilot", "goal": "a goal", "reason": "a reason", "give_back": "order_pilot", "their_words": "Yes, go ahead"}
        script = Script(conversation=[{"hand_to": hand}], pilot=[act("order_pilot", product="support-pilot", price_usd=3500, note="yes")])
        factory = connect(harness)
        team = Team(ROOT / "registry", script.model(), use_brief=False, factory=factory)
        door = FrontDoor(tmp_path / "data", team, make_world=lambda url, token, folder: World(url, token, folder, waits=(0,), transport=market.transport()))
        event = {"virtual_now": "2026-12-28T09:00:00Z"}
        try:
            await door.start_session({
                "run_id": "run-1", "brief": BRIEF, "goal": {"text": "Book calls"}, "virtual_now": "2026-12-28T08:00:00Z",
                "world": {"mcp_url": "https://world.example", "operator_token": "t"},
            })  # fmt: skip
            door.run.pipeline.add_message("quote", "Yonas", "out", "The pilot is USD 3,500.", "2026-12-28T08:30:00Z")
            await door.deliver(event | {"event_id": "e1", "kind": "mail.received", "payload": {"from": "Yonas", "body": "Yes, go ahead"}})
            await door.deliver(event | {"event_id": "a1", "kind": "approval.decided", "payload": {"approval_id": "A1", "decision": "approved"}})
            await door.settle()
            assert len(harness.message_ids) == 1 and not market.done["delivery_submit_order"]
        finally:
            await team.close()

    asyncio.run(go())


@pytest.mark.parametrize(("state", "limit", "said"), [("failed", 600, "failed"), ("unknown", 600, "not found"), ("building", -1, "too slow")])
def test_an_order_that_ends_badly_is_never_called_running(tmp_path, monkeypatch, state, limit, said):
    monkeypatch.setattr("operator_agent.team.BUILD_WITHIN_S", limit)
    harness = Harness(states=(state,))
    mails, _ = one_buyer(tmp_path / "run", harness)
    assert not any("is running" in m["body"] for m in mails)
    trace = (tmp_path / "run" / "runs" / "run" / "trace.jsonl").read_text()
    assert f"The pilot order is now: {said}. Promise nothing. Propose hand_to_owner" in trace
    assert harness.asked == 1  # it is over, so nobody asks again


def test_a_wrong_key_is_refused_and_a_closed_harness_is_only_unavailable():
    async def go():
        with pytest.raises(WorldRefused, match="401"):
            await connect(Harness(), "whsec_" + base64.b64encode(b"another key").decode()).call("describe", {})
        with pytest.raises(WorldUnavailable, match="operator-agent harness"):
            await connect(Harness(down=1)).call("describe", {})

    asyncio.run(go())


def test_the_harness_starts_without_accounts_and_writes_only_in_our_folder(tmp_path, monkeypatch):
    code, data, seen = tmp_path / "harness", tmp_path / "data", {}
    (code / "src" / "week_2_harness").mkdir(parents=True)
    (code / "src" / "week_2_harness" / "server.py").write_text("")
    for name in ("BOT_GITHUB_TOKEN", "OPENROUTER_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.setenv(name, "a real key")

    class Done:
        returncode = 0

    monkeypatch.setattr("operator_agent.factory.subprocess.run", lambda *_, **more: seen.update(more) or Done())
    run_harness(code, data)
    env = seen["env"]
    assert not (env["BOT_GITHUB_TOKEN"] or env["OPENROUTER_API_KEY"] or env["GEMINI_API_KEY"] or env["PRODUCT_GIT_BASE"])
    for name in ("HARNESS_DB", "HARNESS_LOG_DIR", "HARNESS_LEDGER_DIR", "PRODUCTS_DIR"):
        assert Path(env[name]).is_relative_to(data)
    assert env["SIMHOURS_SIGNING_SECRET"] == shared_secret(data)
