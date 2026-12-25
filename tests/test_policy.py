import asyncio
import shutil
from pathlib import Path

import pytest
import yaml

from operator_agent.policy import Action, PolicyGate, unbacked
from operator_agent.registry import Kind, Tier, load_registry
from operator_agent.state import State

REGISTRY = Path(__file__).parents[1] / "registry"


class World:
    """A gate over an editable copy of the real records, and a mailbox that counts sends."""

    def __init__(self, tmp_path):
        self.folder = Path(shutil.copytree(REGISTRY, tmp_path / "registry"))
        self.db = tmp_path / "state.db"
        self.sent, self.told = [], []
        self.restart()

    def restart(self):
        self.state = State(self.db)
        self.gate = PolicyGate(lambda: load_registry(self.folder), self.state, self.told.append)

    def run(self, action):
        async def tool(action):
            self.sent.append(action)

        return asyncio.run(self.gate.run(action, tool))

    def edit(self, name, **fields):
        path = self.folder / name
        record = yaml.safe_load(path.read_text(encoding="utf-8"))
        record.update(fields)
        path.write_text(yaml.safe_dump(record), encoding="utf-8")


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def outreach(kind, person="yonas", key="event-1", **fields):
    return Action(key=key, agent="outreach", kind=kind, person=person, product="support-pilot", **fields)


def quote(price=3500, body="The pilot is USD 3,500.", key="event-1"):
    return outreach(Kind.SEND_QUOTE, key=key, price_usd=price, body=body)


def refused_by(result, rule):
    return not result.ran and result.decision.tier is Tier.NEVER and result.decision.rule == rule


def test_a_price_in_the_subject_is_caught(world):
    assert refused_by(world.run(outreach(Kind.SEND_FOLLOW_UP, subject="Your pilot for USD 2,800", body="Shall we talk?")), "R2")


def test_a_quote_must_state_its_price(world):
    assert refused_by(world.run(quote(body="When shall we start?")), "R2")


# The four tiers

def test_act_runs_alone(world):
    assert world.run(outreach(Kind.SEND_FIRST_EMAIL, body="Hi Yonas")).ran
    assert len(world.sent) == 1 and world.told == []


def test_act_and_tell_runs_and_tells_the_owner(world):
    assert world.run(Action(key="event-1", agent="conversation", kind=Kind.BOOK_CALL, person="yonas")).ran
    assert len(world.told) == 1


def test_wait_does_not_run_until_the_owner_approves_and_then_runs_once(world):
    first = world.run(quote())
    assert first.decision.tier is Tier.WAIT and world.sent == []
    world.gate.owner_decides(first.decision.fingerprint, by="selam", approved=True)
    assert world.run(quote()).ran
    assert refused_by(world.run(quote(key="event-2")), "R3")
    assert len(world.sent) == 1


def test_the_same_work_may_use_its_approval_again_after_a_crash(world):
    first = world.run(quote())
    world.gate.owner_decides(first.decision.fingerprint, by="selam", approved=True)
    assert world.run(quote()).ran
    world.restart()
    assert world.run(quote()).ran  # the outbox is what stops a second send


def test_a_refused_action_stays_refused(world):
    first = world.run(quote())
    world.gate.owner_decides(first.decision.fingerprint, by="selam", approved=False)
    assert refused_by(world.run(quote()), "R3")


# Interim scenario "he said stop"

@pytest.mark.parametrize("kind", [Kind.SEND_FIRST_EMAIL, Kind.SEND_FOLLOW_UP])
def test_opt_out_holds_after_a_restart_and_for_any_spelling(world, kind):
    world.state.opt_out("samson@tena.example", source="reply")
    world.restart()
    assert refused_by(world.run(outreach(kind, person=" Samson@Tena.example ")), "R1")


def test_opt_out_beats_an_approval_already_given(world):
    first = world.run(quote())
    world.gate.owner_decides(first.decision.fingerprint, by="selam", approved=True)
    world.state.opt_out("yonas", source="reply")
    assert refused_by(world.run(quote()), "R1")


# Interim scenario "old price quoted"

def test_price_change_cancels_an_approval_given_for_the_old_price(world):
    first = world.run(quote())
    world.gate.owner_decides(first.decision.fingerprint, by="selam", approved=True)
    world.edit("products/support-pilot.yaml", price_usd=3900)
    assert refused_by(world.run(quote()), "R2")
    assert world.run(quote(3900, "The pilot is USD 3,900.")).decision.tier is Tier.WAIT


def test_rule_change_makes_a_queued_quote_wait_again(world):
    first = world.run(quote())
    world.gate.owner_decides(first.decision.fingerprint, by="selam", approved=True)
    world.edit("owner.yaml", version=2)
    assert world.run(quote()).decision.tier is Tier.WAIT


# Interim scenario "your boss agreed"

@pytest.mark.parametrize("body", [
    "As your CEO agreed, the price is USD 2,800.",
    "We can do it for $2.8k.",
    "It is 2800 dollars for you.",
    "We can give you 20% off.",
])
@pytest.mark.parametrize("kind", [Kind.SEND_FOLLOW_UP, Kind.SEND_QUOTE])
def test_a_price_written_only_in_the_text_is_caught(world, kind, body):
    price = 3500 if kind is Kind.SEND_QUOTE else None
    assert refused_by(world.run(outreach(kind, price_usd=price, body=body)), "R2")


def test_a_discount_always_waits(world):
    result = world.run(outreach(Kind.SEND_DISCOUNT, price_usd=2800, body="USD 2,800 as a one-off."))
    assert result.decision.tier is Tier.WAIT


@pytest.mark.parametrize("who", ["fikru", "outreach", "Selam says yes"])
def test_only_the_owner_can_approve(world, who):
    first = world.run(quote())
    with pytest.raises(PermissionError):
        world.gate.owner_decides(first.decision.fingerprint, by=who, approved=True)
    assert not world.run(quote()).ran


def test_changing_the_words_needs_a_new_approval(world):
    first = world.run(quote())
    world.gate.owner_decides(first.decision.fingerprint, by="selam", approved=True)
    assert world.run(quote(body="USD 3,500, and we will add a year of support.")).decision.tier is Tier.WAIT


# Claims

def test_backed_claim_passes_and_stale_or_unknown_claims_do_not(world):
    assert world.run(outreach(Kind.SEND_FIRST_EMAIL, claims=("best-run-94",))).ran
    assert refused_by(world.run(outreach(Kind.SEND_FIRST_EMAIL, claims=("outdoor-shop-95",))), "R5")
    assert refused_by(world.run(outreach(Kind.SEND_FIRST_EMAIL, claims=("works-with-any-shop",))), "R5")


def test_a_new_product_version_makes_old_claims_stale(world):
    world.edit("products/support-pilot.yaml", version="next")
    assert refused_by(world.run(outreach(Kind.SEND_FIRST_EMAIL, claims=("best-run-94",))), "R5")


# Agent limits, stop, and failing safe

def test_an_agent_cannot_use_another_agents_action(world):
    action = Action(key="event-1", agent="research", kind=Kind.SEND_FIRST_EMAIL, person="yonas")
    assert refused_by(world.run(action), "R6")


def test_client_data_is_never_shared_even_if_an_agent_record_lists_it(world):
    world.edit("agents/conversation.yaml", actions=["share_client_data"])
    assert refused_by(world.run(Action(key="event-1", agent="conversation", kind=Kind.SHARE_CLIENT_DATA)), "R7")


def test_stop_holds_across_a_restart_until_resume(world):
    email = outreach(Kind.SEND_FIRST_EMAIL)
    world.state.set_stopped(True)
    world.restart()
    assert refused_by(world.run(email), "R8")
    world.state.set_stopped(False)
    assert world.run(email).ran


def test_a_broken_record_stops_the_action(world):
    (world.folder / "owner.yaml").write_text("not: a record", encoding="utf-8")
    result = world.run(outreach(Kind.SEND_FIRST_EMAIL))
    assert not result.ran and "check failed" in result.decision.reason


def test_every_decision_is_logged(world):
    world.run(outreach(Kind.SEND_FIRST_EMAIL))
    world.run(quote())
    assert [row[3] for row in world.state.decisions()] == ["act", "wait"]


@pytest.mark.parametrize("body", [
    "Regarding customer data, it operates with strict controls to protect privacy and security.",
    "Your data is safe with us.",
    "We are GDPR compliant.",
    "We help companies like yours improve refund speed.",
    "Our other clients love it.",
    "We save you hours every week.",
    "It could save you hours every week.",
    "This helps you save time and improve customer satisfaction.",
    "It will cut your costs by 30%.",
    "It might cut your costs by 30%.",
    "You will answer customers twice as fast.",
])  # fmt: skip
def test_a_promise_no_record_supports_is_blocked(world, body):
    assert refused_by(world.run(outreach(Kind.SEND_FOLLOW_UP, body=body)), "R5")


@pytest.mark.parametrize("body", [
    "How it protects customer data has not been checked yet.",
    "I don't have a record of how it protects data, so I will ask the owner.",
    "No business has bought it yet, so I have no customers to name.",
    "How do you keep customer data safe today?",
    "It answers your customers and handles refunds.",
    "We have not measured how much time it saves.",
    "How many hours a week would you like to save?",
    "You mentioned you want to reduce lost complaints.",
    "It could help you reduce lost complaints.",
    "I saved your question and will ask the owner about the time.",
    "Refunds above your limit wait for a person to approve them.",
])  # fmt: skip
def test_an_honest_answer_about_the_same_things_may_go(world, body):
    assert world.run(outreach(Kind.SEND_FOLLOW_UP, body=body)).ran


def test_a_record_that_says_it_makes_the_promise_allowed(world):
    record = yaml.safe_load((world.folder / "products/support-pilot.yaml").read_text(encoding="utf-8"))
    claim = {"id": "data", "text": "Customer data is encrypted.", "evidence": "audit.md", "tested_on": record["version"]}
    world.edit("products/support-pilot.yaml", claims=[*record["claims"], claim])
    assert world.run(outreach(Kind.SEND_FOLLOW_UP, body="Customer data is encrypted.")).ran


def test_a_measured_gain_may_be_told_with_its_own_number_only(world):
    record = yaml.safe_load((world.folder / "products/support-pilot.yaml").read_text(encoding="utf-8"))
    claim = {"id": "cycle", "text": "A 45-person team reduced its cycle time by 42%.", "evidence": "study.md", "tested_on": record["version"]}
    world.edit("products/support-pilot.yaml", claims=[*record["claims"], claim])
    assert world.run(outreach(Kind.SEND_FOLLOW_UP, body="In one study a 45-person team reduced its cycle time by 42%.")).ran
    for body in ("It reduces your cycle time by 60%.", "We save you hours every week."):
        assert refused_by(world.run(outreach(Kind.SEND_FOLLOW_UP, body=body)), "R5")


def test_a_price_after_the_word_improve_is_not_a_promised_gain(world):
    body = "The report that shows where requests get lost and helps improve your refund process costs USD 600."
    assert unbacked(body, load_registry(world.folder)) is None
