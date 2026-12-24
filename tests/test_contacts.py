import asyncio
import sqlite3

import pytest
from fake_market import Market, Script, act
from test_team import REGISTRY, hand, mail, office  # noqa: F401

from operator_agent.contacts import company_of, company_problem, contact_instead_of
from operator_agent.pipeline import Person, Pipeline
from operator_agent.policy import Action
from operator_agent.registry import Kind

NOW = "2027-02-01T09:00:00Z"
TWO = ({"id": "Yonas", "company": "Habesha Home"}, {"id": "Liya", "company": "habesha home PLC."})


@pytest.fixture
def pipeline():
    pipeline = Pipeline(sqlite3.connect(":memory:"))
    for person in (*TWO, {"id": "Abel", "company": "Merkato"}, {"id": "Nobody"}, {"id": "Noone"}):
        pipeline.meet(person["id"], person)
    return pipeline


def say(pipeline, person, direction, day, n=1):
    for k in range(n):
        pipeline.add_message(f"{person}{direction}{day}{k}", person, direction, "text", f"2027-01-{day + k:02}T09:00:00Z")


def problem(pipeline, person, kind=Kind.SEND_FIRST_EMAIL):
    return company_problem(pipeline, Action(key="k", agent="outreach", kind=kind, person=person), NOW)


def test_company_names_are_compared_without_case_or_legal_form():
    for name in ("Habesha Home", "habesha home PLC.", "Habesha  Home, P.L.C"):
        assert company_of(Person("a", "A", {"company": name}, "new", "")) == "habesha home"


def test_the_first_person_we_wrote_to_is_the_contact(pipeline):
    assert problem(pipeline, "Liya") is None
    say(pipeline, "Yonas", "out", 4)
    assert "already talk with yonas" in problem(pipeline, "Liya")
    assert problem(pipeline, "Yonas", Kind.SEND_FOLLOW_UP) is None
    assert problem(pipeline, "Abel") is None


def test_people_without_a_known_company_are_not_colleagues(pipeline):
    say(pipeline, "Nobody", "out", 4)
    assert problem(pipeline, "Noone") is None


@pytest.mark.parametrize("kind", [Kind.SEND_ANSWER, Kind.SEND_QUOTE, Kind.BOOK_CALL])
def test_another_name_for_the_mail_does_not_help(pipeline, kind):
    say(pipeline, "Yonas", "out", 4)
    assert problem(pipeline, "Liya", kind)


def test_a_silent_contact_makes_room_only_after_the_last_reminder(pipeline):
    say(pipeline, "Yonas", "out", 4, n=3)
    assert contact_instead_of(pipeline, "liya", NOW) == "yonas"
    say(pipeline, "Yonas", "out", 12)
    assert contact_instead_of(pipeline, "liya", "2027-01-13T09:00:00Z") == "yonas"  # still has time to answer
    assert contact_instead_of(pipeline, "liya", NOW) is None


@pytest.mark.parametrize("stage", ["opted_out", "declined", "handed_to_owner", "pilot_ordered", "paused"])
def test_an_answer_holds_for_the_whole_company(pipeline, stage):
    say(pipeline, "Yonas", "out", 4)
    say(pipeline, "Yonas", "in", 5)
    pipeline.move("Yonas", stage)
    assert problem(pipeline, "Liya")


def test_a_colleague_who_writes_is_answered_and_becomes_the_contact(pipeline):
    say(pipeline, "Yonas", "out", 4)
    say(pipeline, "Yonas", "in", 5)
    say(pipeline, "Liya", "in", 6)
    assert problem(pipeline, "Liya", Kind.SEND_ANSWER) is None
    assert problem(pipeline, "Yonas", Kind.SEND_ANSWER) is None  # Yonas asked something too
    assert "liya" in problem(pipeline, "Yonas", Kind.SEND_FOLLOW_UP)


def test_a_company_orders_one_pilot(pipeline):
    pipeline.move("Yonas", "pilot_ordered")
    assert "already ordered" in problem(pipeline, "Liya", Kind.ORDER_PILOT)
    assert problem(pipeline, "Yonas", Kind.ORDER_PILOT) is None
    assert problem(pipeline, "Abel", Kind.ORDER_PILOT) is None


def test_the_gate_stops_a_mail_the_team_wants_to_send(office):  # noqa: F811
    async def go():
        market = Market(TWO)
        script = Script(conversation=[act("send_answer", "Hi Yonas")])
        async with office(market, script) as door:
            await door.deliver(mail())
            desk = door._handler._desks["run-1"]
            assert "liya" not in desk._due(NOW)
            action = Action(key="x", agent="outreach", kind=Kind.SEND_FIRST_EMAIL, person="Liya", body="Hi")
            assert (await desk.gate.run(action, desk._perform)).decision.rule == "R9"
            assert market.mails("Liya") == []

    asyncio.run(go())


def test_two_new_colleagues_in_one_heartbeat_get_one_mail(office):  # noqa: F811
    async def go():
        market = Market(TWO)
        both = {"tasks": [hand("outreach", "send_first_email") | {"person": p["id"]} for p in TWO]}
        script = Script(lead=[both], outreach=[act("send_first_email", "Hi"), act("send_first_email", "Hi")])
        async with office(market, script):
            pass
        assert len(market.done["mail_send"]) == 1 and script.count("outreach") == 1

    asyncio.run(go())
