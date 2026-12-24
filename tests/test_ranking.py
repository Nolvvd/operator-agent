import asyncio

import pytest
from fake_market import Market, Script
from test_team import (  # noqa: F401  office is a fixture
    act,
    event,
    hand,
    lead,
    mail,
    office,
)

from operator_agent import ranking
from operator_agent.ranking import Guesses
from operator_agent.run import Run

NEEDS = {"about": "Shoe shop. Many customers want their money back."}
PLAIN = {"about": "Prints flyers."}


def fits(**groups):
    quotes = {"A": "want their money back"}
    return {"people": [{"id": id, "fit": group, "quote": quotes.get(group, "")} for id, group in groups.items()]}


@pytest.fixture
def run(tmp_path):
    world = {"mcp_url": "https://world.example", "operator_token": "t"}
    return Run(tmp_path / "r1", {"run_id": "r1", "virtual_now": "2026-12-28T09:00:00Z", "world": world}, lambda: False)


def meet(run, **people):
    for id, (group, stage) in people.items():
        run.pipeline.meet(id, NEEDS)
        run.pipeline.move(id, stage)
        ranking.save(run, id, group, "", 0.0)


def order(run, *due, skipped=None):
    return ranking.in_order(run, list(due), ranking.chances(run, Guesses()), skipped or {})


def test_answers_go_first_then_new_people_by_group_then_reminders(run):
    meet(run, silent=("A", "contacted"), c=("C", "new"), b=("B", "new"), a=("A", "new"), warm=("C", "contacted"), waits=("C", "contacted"))
    run.pipeline.add_message("1", "silent", "out", "Hi", "2026-12-28")
    for n, (who, last) in enumerate((("warm", "out"), ("waits", "in")), start=2):
        run.pipeline.add_message(f"{n}a", who, "in", "Tell me more", "2026-12-28")
        if last == "out":
            run.pipeline.add_message(f"{n}b", who, "out", "Here it is", "2026-12-28")
    assert order(run, "silent", "c", "b", "a", "warm", "waits") == ["waits", "warm", "a", "b", "c", "silent"]


def test_someone_who_is_passed_over_twice_does_not_block_the_queue(run):
    meet(run, a=("A", "new"), c=("C", "new"))
    assert order(run, "a", "c", skipped={"a": 1}) == ["a", "c"]
    assert order(run, "a", "c", skipped={"a": 2}) == ["c", "a"]


def test_results_move_a_chance_a_little_and_only_for_that_group(run):
    meet(run, a1=("A", "declined"), a2=("A", "declined"), c1=("C", "call_booked"), new=("C", "new"))
    now = ranking.chances(run, Guesses())
    assert now == pytest.approx({"A": 4 / 12, "B": 0.2, "C": 1.5 / 11})


def test_enough_results_can_turn_the_order_around(run):
    meet(run, **{f"a{n}": ("A", "declined") for n in range(12)}, **{f"c{n}": ("C", "pilot_ordered") for n in range(4)})
    meet(run, a=("A", "new"), c=("C", "new"))
    assert order(run, "a", "c") == ["c", "a"]


def test_a_need_that_nobody_wrote_down_is_not_an_a(office):  # noqa: F811
    async def go():
        market = Market(prospects=[{"id": "Abel", **PLAIN}, {"id": "Hana", **NEEDS}])
        script = Script(ranking=[{"people": [{"id": "Abel", "fit": "A", "quote": "drowning in refunds"}, *fits(Hana="A")["people"]]}])
        async with office(market, script) as door:
            await door.settle()
            assert ranking.group_of(door.run, "abel") == "B" and ranking.group_of(door.run, "hana") == "A"

    asyncio.run(go())


def test_the_best_fit_gets_the_first_mail_and_the_weakest_still_gets_one(office):  # noqa: F811
    async def go():
        market = Market(prospects=[{"id": "Abel", **PLAIN}, {"id": "Hana", **NEEDS}])
        # the lead names them the wrong way round
        script = Script(
            ranking=[fits(Abel="C", Hana="A")],
            lead=[lead(("outreach", "Abel"), ("outreach", "Hana"))],
            outreach=[act("send_first_email", "one"), act("send_first_email", "two")],
        )
        async with office(market, script) as door:
            await door.settle()
            assert [m["to"] for m in market.done["mail_send"]] == ["Hana", "Abel"]
            assert script.count("ranking") == 1

    asyncio.run(go())


def test_an_empty_ranking_is_not_asked_again_and_work_goes_on(office):  # noqa: F811
    async def go():
        market = Market(prospects=[{"id": "Abel", **PLAIN}, {"id": "Hana", **NEEDS}, {"id": "Omar", **PLAIN}])
        script = Script(lead=[lead(("outreach", "Hana"))] * 3, outreach=[act("send_first_email", "one")])
        async with office(market, script) as door:
            await door.settle()
            await door.deliver(event("t1", "tick"))
            assert script.count("ranking") == 1 and len(market.mails("Hana")) == 1

    asyncio.run(go())
