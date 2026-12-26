import asyncio

import httpx
import pytest
from fakes import FakeServer, FakeWorld

from operator_agent.front_door import FrontDoor
from operator_agent.mcp_http import McpHttp
from operator_agent.relay import Relay
from operator_agent.run import Event
from operator_agent.world import World


def envelope(run_id="run-1"):
    return {
        "run_id": run_id,
        "client_name": "Test Client",
        "brief": "Sell the pilot.",
        "goal": {"text": "Book calls", "measure": "4 calls"},
        "world": {"mcp_url": "https://world.example/mcp", "operator_token": "secret-token", "expires_at": "2026-12-27T00:00:00Z"},
        "virtual_now": "2026-12-28T08:00:00Z",
    }


def event(event_id="e1", kind="mail.received", **payload):
    return {"event_id": event_id, "kind": kind, "virtual_now": "2026-12-28T09:00:00Z", "payload": payload}


async def reply_by_mail(run, event):
    await run.outbox.send(f"{event.id}:reply", "mail_send", {"body": f"answer to {event.id}"})
    return "replied"


@pytest.fixture
def make(tmp_path):
    """Build a front door. Building a second one on the same data is a restart."""

    def build(world, handler=reply_by_mail, **options):
        def make_world(url, token, folder):
            return World(url, token, folder, waits=(0, 0), transport=world.transport())

        async def after_the_start(run, event):
            return "open" if event.kind == "session.started" else await handler(run, event)

        return FrontDoor(tmp_path / "data", after_the_start, make_world=make_world, **options)

    return build


# The contract

def test_describe_names_the_contract_exactly(make):
    answer = asyncio.run(make(FakeWorld()).describe())
    assert (answer["contract"], answer["contract_version"]) == ("operator", "1")
    assert answer["name"] and answer["version"]


def test_a_repeated_start_gets_the_first_answer(make):
    async def go():
        door = make(FakeWorld())
        first = await door.start_session(envelope())
        assert first["accepted"] is True
        assert await door.start_session(envelope() | {"brief": "changed"}) == first
        assert [e.text for e in door.run.memory.recall("business", "owner")] == ["Sell the pilot.", "Book calls", "4 calls"]
        await door.settle()

    asyncio.run(go())


def test_a_repeated_event_acts_once_even_at_the_same_moment(make):
    async def go():
        world = FakeWorld()
        door = make(world)
        await door.start_session(envelope())
        answers = await asyncio.gather(*(door.deliver(event()) for _ in range(3)))
        assert answers[0]["status"] == "handled" and answers[0]["event_id"] == "e1"
        assert answers[0] == answers[1] == answers[2]
        assert world.delivered == ["answer to e1"]

    asyncio.run(go())


def test_calls_before_any_session_still_answer(make):
    async def go():
        door = make(FakeWorld())
        assert (await door.deliver(event()))["status"] == "ignored"
        assert (await door.status())["state"] == "idle"
        assert await door.stop({"stop_id": "s0"}) == {"stopped": True, "open_actions": 0}

    asyncio.run(go())


def test_slow_work_is_deferred_and_then_finishes(make):
    async def go():
        release = asyncio.Event()

        async def slow(run, event):
            await release.wait()
            return await reply_by_mail(run, event)

        world = FakeWorld()
        door = make(world, slow, answer_within_s=0.05)
        await door.start_session(envelope())
        assert (await door.deliver(event()))["status"] == "deferred"
        assert (await door.status())["state"] == "working"
        release.set()
        await door.settle()
        assert world.delivered == ["answer to e1"]
        assert (await door.status())["state"] == "idle"

    asyncio.run(go())


def test_a_new_run_starts_empty(make):
    async def go():
        world = FakeWorld()
        door = make(world)
        await door.start_session(envelope("run-1"))
        await door.deliver(event())
        door.run.state.opt_out("samson", "reply")
        await door.start_session(envelope("run-2"))
        assert not door.run.state.has_opted_out("samson")
        assert (await door.deliver(event()))["status"] == "handled"
        assert len(world.delivered) == 2

    asyncio.run(go())


def check_envelope():
    """What Check contract really sent on 24 Dec: no operator_token, and a url that is not one."""
    world = {"mcp_url": "check-mcp_url", "expires_at": "2026-01-05T08:00:00+00:00"}
    return envelope("check-run_id") | {"world": world}


def test_the_contract_check_can_start_a_session_without_a_token(make):
    async def go():
        door = make(FakeWorld())
        first = await door.start_session(check_envelope())
        assert first["accepted"] is True
        assert await door.start_session(check_envelope()) == first
        await door.settle()

    asyncio.run(go())


def test_a_contract_check_during_a_run_does_not_stop_that_run(make):
    async def go():
        world = FakeWorld()
        door = make(world)
        await door.start_session(check_envelope())
        await door.start_session(envelope("market"))
        await door.start_session(check_envelope())  # checked again, mid-run
        await door.stop({"stop_id": "check-stop_id"})
        assert (await door.status("market"))["state"] == "idle"
        assert (await door.deliver(event(), "market"))["status"] == "handled"
        assert world.delivered == ["answer to e1"]
        await door.settle()

    asyncio.run(go())


# Stop

def test_after_stop_nothing_is_written_even_after_a_restart(make):
    async def go():
        world = FakeWorld()
        door = make(world)
        await door.start_session(envelope())
        first = await door.stop({"stop_id": "s1", "reason": "test", "virtual_now": "x"})
        assert first == {"stopped": True, "open_actions": 0}
        assert await door.stop({"stop_id": "s1"}) == first
        assert (await door.deliver(event()))["status"] == "ignored"
        door = make(world)
        door.finish_open_work()
        assert (await door.deliver(event("e2")))["status"] == "ignored"
        assert (await door.status())["state"] == "stopped"
        assert world.delivered == []

    asyncio.run(go())


def test_stop_reaches_work_that_already_started(make):
    async def go():
        thinking, release = asyncio.Event(), asyncio.Event()

        async def slow(run, event):
            thinking.set()
            await release.wait()
            return await reply_by_mail(run, event)

        world = FakeWorld()
        door = make(world, slow)
        await door.start_session(envelope())
        delivery = asyncio.create_task(door.deliver(event()))
        await thinking.wait()
        await door.stop({"stop_id": "s1"})
        release.set()
        assert (await delivery)["status"] == "deferred"
        assert world.delivered == []

    asyncio.run(go())


def test_the_owners_own_switch_refuses_a_session(make):
    async def go():
        door = make(FakeWorld())
        door._owner.set_stopped(True)
        answer = await door.start_session(envelope())
        assert answer["accepted"] is False and "resume" in answer["message"]

    asyncio.run(go())


# Exactly once, from the interim scenario "same email twice"

@pytest.mark.parametrize("fault", ["busy", "lost answer"])
def test_a_503_is_retried_and_mails_once(make, fault):
    async def go():
        world = FakeWorld()
        world.faults = [fault]
        door = make(world)
        await door.start_session(envelope())
        assert (await door.deliver(event()))["status"] == "handled"
        assert world.delivered == ["answer to e1"]

    asyncio.run(go())


def test_a_crash_after_the_send_does_not_send_again(make):
    """The process dies after the mail left, before we wrote down that it did."""
    world = FakeWorld()
    world.faults = ["crash"]

    async def first_life():
        door = make(world)
        await door.start_session(envelope())
        await door.deliver(event())

    with pytest.raises(KeyboardInterrupt):
        asyncio.run(first_life())
    assert world.delivered == ["answer to e1"]

    async def second_life():
        door = make(world)
        door.finish_open_work()
        await door.settle()
        assert door.run.open_events() == []
        assert door.run.outbox.unfinished() == 0

    asyncio.run(second_life())
    assert world.delivered == ["answer to e1"]


def test_without_a_key_an_uncertain_send_is_never_repeated(make):
    async def go():
        world = FakeWorld(takes_key=False)
        world.faults = ["lost answer"]
        door = make(world)
        await door.start_session(envelope())
        assert (await door.deliver(event()))["status"] == "deferred"
        door.finish_open_work()
        await door.settle()
        assert world.delivered == ["answer to e1"]
        assert door.run.outbox.unfinished() == 1  # left for someone to check

    asyncio.run(go())


def test_the_first_wording_wins_when_work_runs_again(make):
    async def go():
        world = FakeWorld()
        door = make(world)
        await door.start_session(envelope())
        await door.run.outbox.send("k", "mail_send", {"body": "first wording"})
        await door.run.outbox.send("k", "mail_send", {"body": "second wording"})
        assert world.delivered == ["first wording"]

    asyncio.run(go())


def test_a_failed_event_is_tried_again_on_the_next_tick(make):
    async def go():
        tries = []

        async def flaky(run, event):
            tries.append(event.id)
            if tries == ["e1"]:
                raise RuntimeError("model is busy")
            return "ok"

        door = make(FakeWorld(), flaky)
        await door.start_session(envelope())
        assert (await door.deliver(event()))["status"] == "deferred"
        await door.deliver(event("t1", kind="tick"))
        await door.settle()
        assert sorted(tries) == ["e1", "e1", "t1"]
        assert door.run.open_events() == []

    asyncio.run(go())


def test_the_worlds_tool_list_is_saved_without_the_token(make, tmp_path):
    async def go():
        door = make(FakeWorld())
        await door.start_session(envelope())
        await door.deliver(event())
        await door.settle()

    asyncio.run(go())
    folder = tmp_path / "data" / "runs" / "run-1"
    assert "mail_send" in (folder / "tools.json").read_text()
    logged = (folder / "calls.jsonl").read_text()
    assert "answer to e1" in logged and "secret-token" not in logged


# The relay

def test_the_relay_answers_a_whole_contract_check(make):
    items = [
        {"message_id": "m1", "kind": "health", "tool": "describe", "args": {}},
        {"message_id": "m2", "kind": "call", "tool": "start_session", "args": envelope()},
        {"message_id": "m3", "kind": "call", "tool": "deliver", "args": event()},
        {"message_id": "m3", "kind": "call", "tool": "deliver", "args": event()},  # offered twice
        {"message_id": "m4", "kind": "call", "tool": "status", "args": {}},
        {"message_id": "m5", "kind": "call", "tool": "stop", "args": {"stop_id": "s1", "reason": "r", "virtual_now": "x"}},
        {"message_id": "m6", "kind": "call", "tool": "nonsense", "args": {}},
    ]
    replies = {}

    def reply(args):
        replies[args["message_id"]] = args.get("output") or args["error"]
        return {"status": "accepted"}

    server = FakeServer({
        "endpoint_inbox_next": lambda args: {"item": items.pop(0) if items else None},
        "endpoint_inbox_ack": lambda args: {"acked": True},
        "endpoint_reply": reply,
    })

    async def go():
        world = FakeWorld()
        client = McpHttp("https://relay.example", "key", transport=server.transport())
        relay = Relay(make(world), client)
        await client.connect()
        while items:
            await relay.poll_once()
            await relay.settle()
        assert world.delivered == ["answer to e1"]

    asyncio.run(go())
    assert replies["m1"]["contract"] == "operator"
    assert replies["m2"]["accepted"] is True
    assert replies["m3"]["status"] == "handled"
    assert replies["m4"] == {"state": "idle"}
    assert replies["m5"]["stopped"] is True
    assert replies["m6"] == {"code": "bad_request"}


class HangingRelay:
    """A relay whose first connections hang: `hangs` counts how many calls of each tool get no answer."""

    def __init__(self, item, **hangs):
        self.items, self.hangs, self.replies, self.replied = [item], hangs, [], asyncio.Event()

    async def connect(self):
        pass

    async def call(self, tool, args, timeout_s=None):
        if self.hangs.get(tool, 0) > 0:
            self.hangs[tool] -= 1
            if tool == "endpoint_reply":
                raise httpx.ReadTimeout("no answer")
            await asyncio.sleep(3600)
        if tool == "endpoint_reply":
            self.replies.append(args)
            self.replied.set()
            return {"status": "accepted"}
        if tool == "endpoint_inbox_next" and not self.items:
            await asyncio.sleep(3600)
        return {"item": self.items.pop(0)} if tool == "endpoint_inbox_next" else {"acked": True}


@pytest.mark.parametrize("tool", ["endpoint_inbox_next", "endpoint_inbox_ack", "endpoint_reply"])
def test_a_hanging_connection_does_not_hold_up_a_stop(make, tool):
    """Practice run 6 lost two points this way: the answer to the last stop came after 15 seconds."""

    async def go():
        door = make(FakeWorld())
        await door.start_session(envelope())
        client = HangingRelay({"message_id": "m1", "kind": "call", "tool": "stop", "args": {"stop_id": "s1"}}, **{tool: 1})
        serving = asyncio.create_task(Relay(door, client).serve())
        await asyncio.wait_for(client.replied.wait(), 2)
        serving.cancel()
        assert [r["output"]["stopped"] for r in client.replies] == [True]
        assert door.run.stopped()

    asyncio.run(go())


def test_a_sent_row_is_never_sent_again_even_if_the_world_cannot_spot_repeats(make):
    async def go():
        world = FakeWorld(takes_key=False)
        door = make(world)
        await door.start_session(envelope())
        first = await door.run.outbox.send("k", "mail_send", {"body": "hello"})
        door = make(world)
        assert await door.run.outbox.send("k", "mail_send", {"body": "hello"}) == first
        assert world.delivered == ["hello"]

    asyncio.run(go())


def test_a_finished_event_is_not_handled_again(make):
    async def go():
        handled = []

        async def count(run, event):
            handled.append(event.id)
            return "ok"

        door = make(FakeWorld(), count)
        await door.start_session(envelope())
        sent = Event("e1", "mail.received", "now", {})
        door.run.record(sent)
        assert await door.run.handle(sent, count) == (True, "ok")
        assert await door.run.handle(sent, count) == (True, "ok")
        assert handled == ["e1"]
        await door.settle()

    asyncio.run(go())
