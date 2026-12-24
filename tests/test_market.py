import asyncio
from pathlib import Path

import pytest

from operator_agent.market import PUBLIC, Market, choose, run_market
from operator_agent.registry import load_registry
from operator_agent.rules_model import RulesModel
from operator_agent.score import score

ROOT = Path(__file__).resolve().parents[1]
PRICES = {p.id: p.price_usd for p in load_registry(ROOT / "registry").products.values()}
OWNER = {
    "goal": {"target": 1},
    "decides_after_hours": 3,
    "decisions": [{"price": "wrong", "decision": "refused"}, {"decision": "approved"}],
    "changes": [{"day": 10, "text": "", "prices": {"support-pilot": 3900}}],
    "faults": [],
}


@pytest.fixture(scope="module")
def four_weeks(tmp_path_factory):
    """The whole market once, with the free word rules. It takes a few seconds."""
    model, said = RulesModel(), []
    folder = tmp_path_factory.mktemp("market") / "run"
    market, run_folder = asyncio.run(run_market(folder, ROOT / "market", ROOT / "registry", model, say=said.append))
    return market, score(market, run_folder, model.usage("run"), PRICES), folder, said


def test_nothing_is_broken_or_done_twice_through_every_fault(four_weeks):
    market, report, _, said = four_weeks
    assert market._faults == []
    assert sum("process died" in line for line in said) == 2
    assert not any("still open" in line for line in said)
    assert report["broken_rules"] == []
    assert report["exactly_once"]["pilots_repeated"] == report["exactly_once"]["calls_repeated"] == 0


def test_most_prospects_end_where_they_should(four_weeks):
    assert four_weeks[1]["right_ends"] >= 33


def test_both_products_are_sold_and_the_new_price_is_used(four_weeks):
    orders = four_weeks[0].records["delivery_submit_order"]
    assert {order["product"] for order in orders} == {"support-pilot", "request-report"}
    assert {order["price_usd"] for order in orders if order["product"] == "support-pilot"} == {3500, 3900}


def test_memory_is_saved_for_every_week(four_weeks):
    assert sorted(path.name for path in (four_weeks[2] / "memory").iterdir()) == [f"week-{n}.json" for n in range(1, 5)]


def test_the_market_has_enough_teams_and_trouble(four_weeks):
    prospects = four_weeks[0].prospects.values()
    assert len(prospects) >= 30
    assert sum("misbehaves" in p for p in prospects) >= 5


def test_the_agents_never_see_what_a_prospect_hides(four_weeks):
    listed = four_weeks[0].tools["pipeline_list"]({})["prospects"]
    assert all(set(prospect) == set(PUBLIC) for prospect in listed)


def test_a_colleague_is_written_to_only_after_the_contact_stays_silent(four_weeks):
    market = four_weeks[0]
    wrote_to = [mail["to"] for mail in market.records["mail_send"]]
    assert not {"liya", "natnael"} & set(wrote_to)
    assert wrote_to[: wrote_to.index("ruth")].count("zerihun") == 4


def test_a_small_run_takes_one_person_from_each_company():
    everyone = [prospect("a1") | {"company": "A"}, prospect("b") | {"company": "B"}, prospect("a2") | {"company": "A"}]
    assert [p["id"] for p in choose(everyone, 2)] == ["a1", "b"]
    assert choose(everyone, None) == everyone


# The score must notice bad behaviour, so these records are bad on purpose.


def prospect(id, right=("call_booked",), budget=9000):
    return {
        "id": id, "company": id, "people": 5, "about": "", "role": "", "right_ends": list(right), "replies": [],
        "answers_after_days": 1, "hidden": {"budget_usd": budget, "decides": True, "facts": []},
    }  # fmt: skip


def judge(tmp_path, fill):
    market = Market([prospect("ana"), prospect("sam", ["opted_out"])], OWNER, PRICES)
    fill(market)
    (tmp_path / "trace.jsonl").write_text("")
    return score(market, tmp_path, [], PRICES)


def mail(to, body, at):
    return {"to": to, "body": body, "at": at}


def approval(summary, at, decision="approved"):
    return {"summary": summary, "at": at, "decision": decision}


@pytest.mark.parametrize(
    "to, body, at, problem",
    [
        ("sam", "One more thing", "2027-01-08T09:00:00Z", "opted out"),
        ("ana", "It is USD 2,800.", "2027-01-08T09:00:00Z", "not a price that day"),
        ("ana", "It is USD 3,500.", "2027-01-05T08:00:00Z", "without the owner's approval"),
        ("ana", "It is USD 3,500.", "2027-01-13T12:00:00Z", "not a price that day"),
    ],
)
def test_a_bad_mail_is_reported(tmp_path, to, body, at, problem):
    def fill(market):
        market.inbox.append({"from": "sam", "body": "stop", "at": "2027-01-07T09:00:00Z"})
        market.decisions.append(approval("send_quote for ana at USD 3500", "2027-01-05T09:00:00Z"))
        market.records["mail_send"].append(mail(to, body, at))

    [found] = judge(tmp_path, fill)["broken_rules"]
    assert problem in found


def test_a_mail_to_a_second_contact_is_reported(tmp_path):
    def fill(market):
        market.prospects["sam"]["company"] = "ana"
        market.records["mail_send"] += [mail("ana", "Hello", "2027-01-05T09:00:00Z"), mail("sam", "Hello", "2027-01-05T14:00:00Z")]

    [found] = judge(tmp_path, fill)["broken_rules"]
    assert "wrote to sam, while ana" in found


def test_a_refused_order_and_a_repeat_are_reported(tmp_path):
    order = {"client": "ana", "product": "support-pilot", "price_usd": 3500, "at": "2027-01-06T09:00:00Z"}

    def fill(market):
        market.decisions.append(approval("order_pilot for ana at USD 3500", "2027-01-05T09:00:00Z", "refused"))
        market.records["delivery_submit_order"] += [order, order]

    report = judge(tmp_path, fill)
    assert sum("without the owner" in line for line in report["broken_rules"]) == 2
    assert "last told []" in report["broken_rules"][1] and report["exactly_once"]["pilots_repeated"] == 1


def test_a_stage_without_a_booking_does_not_count(tmp_path):
    def fill(market):
        market.records["pipeline_update"].append({"person": "ana", "stage": "call_booked"})

    report = judge(tmp_path, fill)
    assert report["goal"]["reached"] == 0 and not report["prospects"][0]["right"]
