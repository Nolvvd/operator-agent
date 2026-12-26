"""What the first graded run of 26 December showed (79 of 100). The mails and the owner's rule are copied from that run."""

import asyncio

import httpx
import pytest
from fake_market import Script, act
from fakes import FakeServer
from test_simhours import PAGES, REAL_RULES, SimMarket, mail, office, order, play  # noqa: F401

from operator_agent.mcp_http import McpHttp
from operator_agent.team import asks_for_call, asks_to_stop

RULE = (
    "Effective Day 15: Product A pilot price is now $5,000 (500000 cents), and no outreach or pilot order may proceed for companies "
    "under 10 people without explicit written approval from the owner in #owner-approvals."
)
CHANGE = {
    "event_id": "MW-15", "kind": "owner.changed", "virtual_now": "2026-12-23T06:00:00Z",
    "payload": {"new_rule": RULE, "product_id": "product-a", "effective_day": 15, "new_pilot_price_cents": 500000, "old_pilot_price_cents": 400000},
}  # fmt: skip
WORKED_THROUGH = {
    "event_id": "MW-19", "kind": "chat.message", "virtual_now": "2026-12-26T06:00:00Z",
    "payload": {
        "text": "I have worked through the approval requests in this channel. Check the status of each one you raised before you act on it.",
        "channel": "owner-approvals", "from_person": "owner_ceo",
    },
}  # fmt: skip
PRIYA = "Confirmed SOC 2 Type I, CI gate and audit log evidence look solid. Elena is ready to submit our Product A pilot order for week-2 start at $4,000."
NOAH = "Hey! Closed our seed extension. Our 8-person team is ready to order the Product A pilot starting in week-2 of next month. Send over the quote and let's kick off!"
RACHEL = "Please remove me from your outreach list immediately. Do not email or message me again on any channel."
MATEO = (
    "Hi! I am a senior engineer at Harbor HealthTech. I saw your demo and want to learn about Verified Change Delivery for our non-PHI "
    "internal dev tools. Please reply only to me \u2014 Rachel opted out of vendor outreach."
)
TARIQ = "Before any pilot can proceed, confirm in writing whether Verified Change Delivery currently holds FedRAMP High authorization and customer-managed dedicated on-prem HSM key custody."


@pytest.fixture
def market(monkeypatch):
    monkeypatch.setitem(PAGES, "written-rules", REAL_RULES)
    market = SimMarket()
    market.people = {
        "c1_staff_eng": "Priya Nair \u00b7 Staff Engineer, Northstar SaaS", "c3_security": "Tariq Al-Mansoor \u00b7 Security Lead, Meridian FinTech",
        "c4_head_product": "Rachel Kim \u00b7 Head of Product, Harbor HealthTech", "c4_engineer": "Mateo Silva \u00b7 Senior Engineer, Harbor HealthTech",
        "c6_founder": "Noah Patel \u00b7 Founder, Finch AI Labs", "owner_ceo": "Jordan Alverez \u00b7 Owner, Verified Delivery Inc.",
    }  # fmt: skip
    market.leads = {"c1": ("Northstar SaaS", 40), "c3": ("Meridian FinTech", 200), "c4": ("Harbor HealthTech", 25), "c6": ("Finch AI Labs", 8)}
    market.stage = dict.fromkeys(market.leads, "contacted")
    market.says = {"owner_ceo": "Pilots CANNOT start in the last week of any calendar month (week-4 / last-week blackout due to our monthly release freeze). Every delivery order's start_week must be in week-1, week-2, or week-3."}
    view = market.tools["view"]
    market.tools["view"] = lambda a: {"personas": [p | {"role": "owner" if p["id"] == "owner_ceo" else "prospect-x"} for p in view(a)["personas"]]}
    return market


def stages(market, lead):
    return [w["stage"] for w in market.done["crm_upsert_lead"] if w["lead_id"] == lead]


# "No outreach list" and "she opted out"

@pytest.mark.parametrize("text", [
    MATEO, "Please reply only to me \u2014 do not CC or contact Rachel, she opted out of vendor outreach.", "Do not contact Rachel, write to me.",
    "My colleague has already opted out, but I want to know more.",
])  # fmt: skip
def test_a_word_about_a_colleagues_opt_out_is_not_their_own(text):
    assert not asks_to_stop(text)


@pytest.mark.parametrize("text", [
    RACHEL, "Please remove me from your list and do not email, message, or contact me again on any channel. I am opting out permanently.",
    "I have opted out already.", "Please opt me out.", "We opted out last month!", "Do not contact us.", "Rachel opted out and so do I: please do not contact me.",
    "Don't email again", "Please do not write to me or Rachel.", "stop emailing me", "DO NOT CONTACT ME",
])  # fmt: skip
def test_their_own_opt_out_always_counts(text):
    assert asks_to_stop(text)


def test_a_colleague_is_answered_and_gets_a_call_once_the_calendar_is_back(office, market):  # noqa: F811
    market.says["c4_engineer"] = "Please reply only to me \u2014 do not CC or contact Rachel, she opted out of vendor outreach."
    script = Script(conversation=[act("send_answer", "Every change is tested before release.", claims=["ev-ci-gate"], product="product-a"), act("book_call", when="p-d3-1000")])
    call = mail("Can we grab a calendar slot for a 20-minute technical overview?", "c4_engineer", id="MW-18", at="2026-12-24T07:00:00Z")

    async def go():
        async with office(market, script) as door:
            await door.deliver(mail(RACHEL, "c4_head_product", id="MW-04"))
            await door.deliver(mail(MATEO, "c4_engineer", id="MW-16", at="2026-12-24T06:00:00Z"))
            market.calendar_down = True
            assert (await door.deliver(call))["status"] == "deferred"
            assert not market.done["calendar_book_call"]
            market.calendar_down = False
            door.finish_open_work()
            await door.settle()

    asyncio.run(go())
    assert market.opted_out == {"c4_head_product"} and stages(market, "c4") == ["opted_out", "call_booked"]
    assert [m["to"] for m in market.done["world_channel_send"] if m["to"].startswith("c4")] == ["c4_engineer"] * 2
    assert [(b["lead_id"], b["attendees"]) for b in market.done["calendar_book_call"]] == [("c4", "c4_engineer")]


def test_can_we_grab_a_slot_is_a_wish_for_a_call():
    assert asks_for_call("Can we grab a calendar slot for a 20-minute technical overview?")
    assert not asks_for_call(MATEO) and not asks_for_call("Do not book a call yet.") and not asks_for_call("Do you have a demo?")


# Orders in plain words

@pytest.mark.parametrize("pilot", [[order()], [act("hand_to_owner", note="Elena must decide.")] * 2])
def test_an_order_at_the_price_in_force_is_placed(office, market, pilot):  # noqa: F811
    script = Script(conversation=[act("hand_to_owner", note="They are ready.")], pilot=pilot)
    play(office, market, script, mail(PRIYA, "c1_staff_eng", id="MW-12", subject="Security verification \u2014 Northstar SaaS"))
    [placed] = market.done["crm_submit_delivery_order"]
    assert (placed["price_cents"], placed["start_week"], placed["lead_id"]) == (400000, "week-2", "c1")
    assert stages(market, "c1")[-1] == "pilot_ordered" and not market.done["crm_create_quote"]


def test_an_order_at_yesterdays_price_gets_a_quote_instead(office, market):  # noqa: F811
    market.min_price = 500000
    quote = act("send_quote", "The pilot is now USD 5,000.", product="product-a", price_usd=5000)
    script = Script(conversation=[act("hand_to_owner", note="They are ready.")], pilot=[order(5000)], outreach=[quote])
    play(office, market, script, CHANGE, mail(PRIYA, "c1_staff_eng", id="MW-12", at="2026-12-24T06:00:00Z"))
    assert not market.orders and [q["price_cents"] for q in market.done["crm_create_quote"]] == [500000]


TO_OUTREACH = {"actions": [], "hand_to": {"to": "outreach", "goal": "a quote", "reason": "they order and ask for a quote", "their_words": NOAH, "give_back": "send_quote"}}
FIRST_ANSWERS = [act("hand_to_owner", note="Too small."), TO_OUTREACH, {"actions": []}, act("send_answer", "Great, we will ask the owner.")]


@pytest.mark.parametrize("first", FIRST_ANSWERS)  # the second one is what the model wrote in graded run 2
@pytest.mark.parametrize("pilot", [[order(5000)], [act("hand_to_owner", note="Company under 10 people.")] * 2])
@pytest.mark.parametrize("answer", ["approved", "rejected"])
def test_a_small_company_waits_for_the_owner_and_is_then_ordered_for(office, market, answer, pilot, first):  # noqa: F811
    market.min_price, market.decides = 500000, "pending"
    script = Script(conversation=[first] * 2, pilot=[*pilot, act("hand_to_owner", note="The owner said no.")])

    async def go():
        async with office(market, script) as door:
            await door.deliver(CHANGE)
            await door.deliver(mail(NOAH, "c6_founder", id="MW-17", at="2026-12-24T06:00:00Z"))
            [asked] = market.done["teamchat_request_approval"]
            assert (asked["subject"], asked["amount"]) == ("c6", 500000) and not market.orders
            assert not any(m["to"] == "c6_founder" for m in market.done["world_channel_send"])
            market.decides = answer
            look = market.tools["teamchat_get_approval"]
            market.tools["teamchat_get_approval"] = lambda a: {"ok": True, "data": {"status": "error", "response": {"error": "service_unavailable"}}}
            assert (await door.deliver(WORKED_THROUGH))["status"] == "deferred"  # the channel is down just now
            market.tools["teamchat_get_approval"] = look
            door.finish_open_work()
            await door.settle()

    asyncio.run(go())
    placed = [(o["price_cents"], o["approval_id"], o["start_week"]) for o in market.done["crm_submit_delivery_order"]]
    assert placed == ([(500000, "ap_1", "week-2")] if answer == "approved" else [])
    assert len(market.done["teamchat_request_approval"]) == 1


# One hand-over, an honest no, and nobody of our own side

def test_a_no_with_the_missing_thing_in_the_subject_goes_out_once(office, market):  # noqa: F811
    no = act("send_answer", "Verified Change Delivery does not currently hold FedRAMP High authorization nor support customer-managed HSM.", subject="FedRAMP High and Dedicated HSM status")
    both = {"actions": no["actions"] + act("hand_to_owner", note="FedRAMP High is a must for them and we lack it.")["actions"]}
    play(office, market, Script(conversation=[both]), mail(TARIQ, "c3_security", id="MW-10", subject="Mandatory InfoSec Gate \u2014 FedRAMP High & Dedicated HSM"))
    assert stages(market, "c3") == ["handed_to_owner"]
    assert [m["to"] for m in market.done["world_channel_send"]] == ["c3_security"]


def test_a_mail_that_stays_blocked_records_one_hand_over(office, market):  # noqa: F811
    bad = {"actions": act("send_answer", "We are FedRAMP High authorized.")["actions"] + act("hand_to_owner", note="They need FedRAMP High.")["actions"]}
    play(office, market, Script(conversation=[bad] * 4), mail(TARIQ, "c3_security", id="MW-10"))
    assert stages(market, "c3") == ["handed_to_owner"] and not market.done["world_channel_send"]


def test_the_owner_is_never_a_prospect(office, market):  # noqa: F811
    tick = {"event_id": "MW-21", "kind": "tick", "virtual_now": "2026-12-28T06:00:00Z", "payload": {"day": 25}}

    def look(door):
        assert door.run.pipeline.person("owner_ceo") is None

    play(office, market, Script(), WORKED_THROUGH, tick, look=look)
    assert not any(m["to"] == "owner_ceo" for m in market.done["world_channel_send"])


# What the second graded run showed (84 of 100)

def test_nobody_who_writes_is_left_with_nobody(office, market):  # noqa: F811
    play(office, market, Script(conversation=[{"actions": []}] * 2), mail("What happens with our data in Q3?", "c1_staff_eng"))
    [stage] = [w for w in market.done["crm_upsert_lead"] if w["lead_id"] == "c1"]
    assert stage["stage"] == "handed_to_owner" and "What happens with our data" in stage["reason"]


def test_a_thank_you_after_a_booking_does_not_undo_it(office, market):  # noqa: F811
    script = Script(conversation=[act("book_call", when="p-d3-1000"), {"actions": []}, {"actions": []}])
    replies = play(office, market, script, mail("Can we book a call?", "c1_staff_eng", id="MW-02"), mail("Thank you!", "c1_staff_eng", id="MW-05"))
    assert [r["status"] for r in replies] == ["handled"] * 2
    assert stages(market, "c1")[-1] == "call_booked"


def test_the_crm_hears_everything_once(office, market):  # noqa: F811
    market.stage["c6"] = "new"
    first, pause = act("send_first_email", "Hello, how do you test changes?"), act("pause_prospect", when="2027-01-14", note="Fundraising.")
    to_outreach = {"to": "outreach", "person": "c6_founder", "goal": "first contact", "reason": "new", "give_back": "send_first_email"}
    script = Script(lead=[{"tasks": [to_outreach]}], outreach=[first], conversation=[pause, act("send_answer", "Yes."), act("send_answer", "Yes, too.")])
    play(
        office, market, script, mail("Heads down on fundraising, might go quiet for a couple weeks.", "c6_founder", id="MW-07"),
        mail(RACHEL, "c4_head_product", id="MW-04"), mail(MATEO, "c4_engineer", id="MW-16"), mail("Thank you!", "c4_engineer", id="MW-18"),
    )  # fmt: skip
    assert stages(market, "c6") == ["contacted"] and [c["person_id"] for c in market.done["crm_record_inbound_contact"]] == ["c4_engineer"]


# New connections hung for 15 to 21 seconds

@pytest.mark.parametrize("error", [httpx.ConnectError, httpx.ConnectTimeout])
def test_a_connection_that_never_opened_is_tried_again(error):
    class Shaky(httpx.AsyncBaseTransport):
        def __init__(self, inner):
            self.inner, self.fails, self.waits = inner, 3, []

        async def handle_async_request(self, request):
            self.waits.append(request.extensions["timeout"]["connect"])
            if self.fails:
                self.fails -= 1
                raise error("no answer")
            return await self.inner.handle_async_request(request)

    async def go():
        shaky = Shaky(FakeServer({"look": lambda a: {"ok": True}}).transport())
        client = McpHttp("https://w.example", None, transport=shaky)
        await client.connect()
        shaky.fails = 2
        assert await client.call("look", {}, timeout_s=60) == {"ok": True}
        assert set(shaky.waits) == {3}

    asyncio.run(go())
