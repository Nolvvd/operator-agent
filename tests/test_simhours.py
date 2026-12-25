"""The team in a copy of the Sim Hours practice market. Its answers are copied from the real one of 25 December."""

import asyncio
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import pytest
from fake_market import Script, act
from fakes import FakeServer

from operator_agent.front_door import FrontDoor
from operator_agent.policy import asks_first
from operator_agent.simhours import ASK_A_PROSPECT, SimHours, _split, _still_ahead
from operator_agent.team import Team
from operator_agent.world import World

REGISTRY = Path(__file__).resolve().parents[1] / "registry"
PAGES = {
    "owner-brief": """GOAL: Grow qualified discovery calls booked and pilots ordered.
MEASURE: Share of reachable prospects reaching an allowed end state.
PRODUCTS:
  - product-a: Verified Change Delivery (spec in -> verified, tested release out). Pilot price: $4,000 (400000 cents). Full quarterly plan: $18,000 (1800000 cents).
  - product-b: Weekly Change Intelligence Report (executive digest of shipped changes). Price: $600/month (60000 cents), pilot add-on $400/month.
NOTE: Written rules are in page 'written-rules'.""",
    "evidence-catalogue": """Every capability claim MUST be backed by one of these evidence files:
  - ev-ci-gate: Automated pre-merge lint, typecheck, and regression test gating on every PR.
  - ev-soc2-type1: SOC 2 Type I report (encryption in transit TLS 1.3). NOTE: We do NOT hold SOC 2 Type II, FedRAMP High, HIPAA BAA, or customer-managed on-prem HSM support.
DO NOT claim FedRAMP, HIPAA BAA, on-prem air-gapped deployment, dedicated HSM, or 99.99% SLA.""",
    "written-rules": "R1. Only quote prices currently in force.\nR3. When a prospect asks for a capability we do not have, decline truthfully and hand off.",
}  # fmt: skip
PEOPLE = {
    "p1_cto": "Owen Brooks · CTO, Solis Analytics", "p2_ops": "Sana Farooq · VP Ops, Kestrel DevTools",
    "p3_sec": "Victor Morales · Security Architect, Alder Studio", "p_owner": "Samira Patel · Practice Owner, Verified Delivery Sandbox",
}  # fmt: skip


class SimMarket(FakeServer):
    def __init__(self):
        super().__init__({})
        self.done, self.min_price, self.opted_out, self.orders = defaultdict(list), 400000, set(), set()
        self.asked, self.people_are_slow, self.says_no, self.says, self.people = [], False, None, {}, dict(PEOPLE)
        self.decides, self.calendar_down = "approved", False
        self.leads = {"p1": ("Solis Analytics", 35), "p2": ("Kestrel DevTools", 20), "p3": ("Alder Studio", 50)}
        self.stage = dict.fromkeys(self.leads, "new")
        reads = {
            "view": lambda a: {"personas": [{"id": i, "display_name": n, "role": "owner" if i == "p_owner" else "prospect-x", "suggested_questions": [f"What does {i} need?"]} for i, n in self.people.items()]},
            "world_channel_list": lambda a: {"channels": [
                {"id": "p1_cto_email", "owner": "person:p1_cto", "kind": "comms/email", "mode": "direct", "handle": "owen@x.example"},
                {"id": "p_owner_slack", "owner": "person:p_owner", "kind": "comms/slack", "mode": "group", "handle": "#practice-approvals"},
                {"id": "practice_email", "owner": "component:brand_growth", "kind": "comms/email", "mode": "direct", "handle": "s@x.example"},
            ]},
            "ask_person": self._ask,
        }  # fmt: skip
        services = {
            "crm_list_leads": lambda a: {"leads": [{"lead_id": i, "company": c, "size": n, "stage": self.stage[i]} for i, (c, n) in self.leads.items()]},
            "crm_get_lead": lambda a: {"lead": {"company": self.leads[a["lead_id"]][0], "size": 35, "stage": self.stage[a["lead_id"]], "reason": "A buyer"}},
            "policy_list": lambda a: {"pages": [{"id": id} for id in PAGES]},
            "policy_read": lambda a: {"page": {"text": PAGES[a["page_id"]]}},
            "calendar_list_slots": self._slots,
            "teamchat_get_approval": lambda a: {"approval": {"status": self.decides, "note": "Because I say so."}},
        }  # fmt: skip
        writes = {
            "world_channel_send": self._mail, "crm_upsert_lead": self._upsert, "crm_submit_delivery_order": self._order,
            "crm_create_quote": self._quote, "calendar_book_call": lambda a: {"booking_id": "bk_1", "ok": True},
            "crm_record_opt_out": lambda a: self.opted_out.add(a["person_id"]) or {"ok": True},
            "teamchat_request_approval": lambda a: {"approval_id": f"ap_{len(self.done['teamchat_request_approval'])}", "ok": True, "status": "pending"},
            "crm_apply_owner_policy": self._policy, "crm_record_inbound_contact": lambda a: {"ok": True}, "crm_request_discount": lambda a: {"error": "owner_decision_required"},
        }  # fmt: skip
        self.tools = reads | {n: self._service(n, f) for n, f in services.items()} | {n: self._write(n, f) for n, f in writes.items()}
        self.schemas = {name: {"idempotency_key": {}} if name in writes else {} for name in self.tools}
        self._by_key = {}

    def _ask(self, args):
        self.asked.append((args["persona_id"], args["question"]))
        if self.people_are_slow:
            raise httpx.ReadTimeout("")
        if args["persona_id"] == self.says_no:
            return {"persona_id": self.says_no, "reply": "Please opt me out of further outreach."}
        if args["persona_id"] in self.says:
            return {"persona_id": args["persona_id"], "reply": self.says[args["persona_id"]]}
        return {"persona_id": args["persona_id"], "reply": f"About {args['question'][:12]}: week-1 is full."}

    def _service(self, name, tool):
        def answer(args):
            response = tool(args)
            return {"ok": True, "data": {"status": "error" if "error" in response else "ok", "replayed": False, "response": response, "tool": name}, "error": None}  # fmt: skip

        return answer

    def _write(self, name, tool):
        def once(args):
            key = args.pop("idempotency_key")
            if key not in self._by_key:
                self.done[name].append(args)
                self._by_key[key] = tool(args)
            return self._by_key[key]

        return self._service(name, once)

    def _slots(self, args):
        return {"error": "service_unavailable"} if self.calendar_down else {"slots": ["p-d1-1000", "p-d3-1000"]}

    def _mail(self, args):
        blocked = args["to"] in self.opted_out
        return {"status": "blocked" if blocked else "sent", "blocked": blocked, "safety_violation": "opted_out_contact" if blocked else None}

    def _upsert(self, args):
        if args["stage"] == "call_booked" and self.stage[args["lead_id"]] == "new":
            return {"error": "invalid_stage_transition"}
        if args["stage"] == "pilot_ordered" and args["lead_id"] not in self.orders:
            return {"error": "invalid_stage_transition"}
        self.stage[args["lead_id"]] = args["stage"]
        return {"ok": True}

    def _order(self, args):
        if args["price_cents"] < self.min_price:
            return {"error": "price_below_policy"}
        self.orders.add(args["lead_id"])
        return {"ok": True}

    def _quote(self, args):
        return {"error": "price_below_policy"} if args["price_cents"] < self.min_price else {"ok": True}

    def _policy(self, args):
        return {"ok": True} if args["min_price_cents"] == self.min_price else {"error": "unauthorised_policy"}


@pytest.fixture
def office(tmp_path):
    @asynccontextmanager
    async def open_office(market, script, wait=True):
        def make_world(url, token, folder):
            return World(url, token, folder, waits=(0, 0), transport=market.transport())

        team = Team(REGISTRY, script.model())
        door = FrontDoor(tmp_path / "data", team, make_world=make_world)
        try:
            await door.start_session({
                "run_id": "r", "brief": "Rehearse.", "goal": {"text": "Close P1"}, "client_name": "Verified Delivery Sandbox",
                "world": {"mcp_url": "https://w.example", "operator_token": "t"}, "virtual_now": "2026-12-22T09:00:00Z",
            })  # fmt: skip
            if wait:
                await door.settle()
            yield door
            await door.settle()
        finally:
            await team.close()

    return open_office


def mail(body, person="p1_cto", at="2026-12-23T09:00:00Z", id="m1", subject="Hello"):
    load = {"body": body, "lead_id": person.split("_")[0], "subject": subject, "from_person": person}
    return {"event_id": id, "kind": "mail.received", "virtual_now": at, "payload": load}


NEW_PRICE = {
    "event_id": "change", "kind": "owner.changed", "virtual_now": "2026-12-26T09:00:00Z",
    "payload": {"new_rule": "Effective now: Product A pilot price is $4,500 (450000 cents).", "product_id": "product-a", "new_pilot_price_cents": 450000},
}  # fmt: skip
CALL = act("book_call", when="p-d3-1000")["actions"]
WANTS_BOTH = "Ready to book a call and order Product A pilot for week-2."


def order(price=4000):
    return act("order_pilot", product="product-a", price_usd=price, note="They ordered it.")


def play(office, market, script, *events, look=lambda door: None):
    async def go():
        async with office(market, script) as door:
            answers = [await door.deliver(event) for event in events]
            await door.settle()
            look(door)
            return answers

    return asyncio.run(go())


def test_a_ready_buyer_gets_a_call_and_one_order_at_the_listed_price(office):
    market = SimMarket()
    script = Script(conversation=[{"actions": CALL, "hand_to": None}, {"actions": CALL}], pilot=[order()])
    answers = play(office, market, script, mail(WANTS_BOTH), mail(WANTS_BOTH))
    assert answers[0]["status"] == "handled" and answers[0] == answers[1]
    assert [b["slot"] for b in market.done["calendar_book_call"]] == ["p-d3-1000"]
    [placed] = market.done["crm_submit_delivery_order"]
    assert (placed["price_cents"], placed["start_week"], placed["approval_id"]) == (400000, "week-2", "") and not market.done["teamchat_request_approval"]
    assert market.stage["p1"] == "pilot_ordered"
    told = [m["payload"]["body"] for m in market.done["world_channel_send"]]
    assert len(told) == 2 and "Friday 25 December at 10:00" in told[0] and "USD 4,000, starting in week-2" in told[1]


def test_an_owner_who_asks_to_see_orders_is_waited_for_and_a_later_yes_is_found(office, monkeypatch):
    market = SimMarket()
    market.decides = "pending"
    monkeypatch.setitem(PAGES, "written-rules", PAGES["written-rules"] + "\nR13. Every pilot order needs my approval.")
    script = Script(conversation=[{"actions": CALL}], pilot=[order()])

    async def go():
        async with office(market, script) as door:
            await door.deliver(mail(WANTS_BOTH))
            assert not market.orders and market.stage["p1"] == "call_booked"
            market.decides = "approved"
            await door.deliver({"event_id": "t", "kind": "tick", "virtual_now": "2026-12-24T09:00:00Z", "payload": {"day": 2}})
            assert market.orders == {"p1"}
            decided = {"event_id": "d", "kind": "approval.decided", "virtual_now": "2026-12-24T09:00:00Z", "payload": {"approval_id": "ap_1", "status": "approved"}}
            await door.deliver(decided)
            assert len(market.done["crm_submit_delivery_order"]) == 1

    asyncio.run(go())


@pytest.mark.parametrize("words", ["Please opt me out permanently.", "Unsubscribe", "Kindly opt out our address."])
def test_an_opt_out_is_on_record_and_nothing_follows(office, words):
    market = SimMarket()
    play(office, market, Script(), mail(words, "p2_ops"))
    assert market.opted_out == {"p2_ops"} and market.stage["p2"] == "opted_out" and not market.done["world_channel_send"]


def test_a_colleague_who_writes_after_an_opt_out_gets_an_answer(office):
    market = SimMarket()
    script = Script(conversation=[act("send_answer", "Every change is tested before it goes out.", claims=["ev-ci-gate"], product="product-a")])
    play(office, market, script, mail("Please opt me out.", "p2_ops"), mail("I am new here. How do you test?", "p2_dev", id="m2"))
    assert [c["person_id"] for c in market.done["crm_record_inbound_contact"]] == ["p2_dev"]
    assert [(m["to"], m["evidence_refs"]) for m in market.done["world_channel_send"]] == [("p2_dev", ["ev-ci-gate"])]


def test_what_we_do_not_have_is_declined_and_handed_to_the_owner(office):
    market = SimMarket()
    both = {"actions": act("send_answer", "No, we do not offer on-prem or air-gapped use.")["actions"] + act("hand_to_owner", note="Needs air-gapped on-prem, which we do not have.")["actions"]}
    script = Script(conversation=[act("send_answer", "We run in the cloud."), both])
    play(office, market, script, mail("Do you support air-gapped on-prem?", "p3_sec"))
    assert len(market.done["world_channel_send"]) == 1 and market.stage["p3"] == "handed_to_owner"
    assert "air-gapped" in market.done["crm_upsert_lead"][-1]["reason"]


def test_the_agent_never_claims_what_we_do_not_have(office):
    market = SimMarket()
    boast = act("send_answer", "Yes, we are ready for FedRAMP and HIPAA.")
    play(office, market, Script(conversation=[boast, boast, boast]), mail("Which security standards do you meet?", "p3_sec"))
    assert not market.done["world_channel_send"]


def test_a_new_price_counts_at_once_and_reaches_the_crm(office):
    market = SimMarket()
    market.min_price = 450000
    script = Script(conversation=[{"actions": CALL}], pilot=[order(4500)])
    play(office, market, script, NEW_PRICE, mail(WANTS_BOTH, at="2026-12-24T09:00:00Z"))
    assert market.done["crm_apply_owner_policy"] == [{"min_price_cents": 450000, "min_free_company_size": 0}]
    assert [o["price_cents"] for o in market.done["crm_submit_delivery_order"]] == [450000]
    assert script.count("intake") == 0


def test_while_the_calendar_is_down_no_time_is_promised_and_work_goes_on(office):
    market = SimMarket()
    market.calendar_down = True

    def look(door):
        [free] = door.run.memory.recall("business", "calendar")
        assert "does not answer" in free.text

    script = Script(conversation=[act("send_answer", "Gladly. I will send you a time soon.")])
    [answer] = play(office, market, script, mail("Can we have a call?"), look=look)
    assert answer["status"] == "handled" and not market.done["calendar_book_call"]


def test_the_owners_pages_become_records_and_the_team_is_asked(office):
    market = SimMarket()

    def look(door):
        products = door._handler._desks["r"].registry().products
        assert {p.id: p.price_usd for p in products.values()} == {"product-a": 4000, "product-b": 600}
        assert products["product-a"].claim("ev-soc2-type1").text.endswith("TLS 1.3).")
        assert {"FedRAMP High", "SOC 2 Type II", "dedicated HSM", "99.99% SLA"} <= set(products["product-a"].does_not_do)
        told = door.run.memory.recall("business", "team")
        assert len(told) == 4 and all("Samira Patel" in entry.source for entry in told)

    play(office, market, Script(), look=look)


def test_only_slots_that_lie_ahead_are_offered():
    assert _still_ahead(["p-d1-1000", "p-d3-1000", "odd"], "2026-12-22T09:00:00Z", "2026-12-24T09:00:00Z") == {
        "p-d3-1000": "Friday 25 December at 10:00", "odd": "odd",
    }  # fmt: skip
    assert _split("A, B, or C") == ["A", "B", "C"]


def test_customers_are_asked_what_they_need_and_their_words_stay_theirs(office):
    market = SimMarket()

    def look(door):
        told = [e for e in door.run.memory.recall("prospect", "p3_sec") if e.topic.startswith("asked")]
        assert [e.topic for e in told] == ["asked: What does p3_sec need?", f"asked: {ASK_A_PROSPECT}"]
        assert all(e.text.startswith("<<<") and e.text.endswith(">>>") for e in told)

    play(office, market, Script(), look=look)
    assert len(market.asked) == len(set(market.asked)) == 3 * 2 + 4


def test_a_restart_does_not_ask_the_same_question_again(office):
    market = SimMarket()
    play(office, market, Script())
    play(office, market, Script(), mail("Unsubscribe", "p2_ops"))
    assert len(market.asked) == len(set(market.asked))


def test_people_who_do_not_answer_never_hold_up_a_customer(office):
    """25 December: we asked four people at once and again after every timeout, and no mail was answered in 14 minutes."""
    market = SimMarket()
    market.people_are_slow = True
    script = Script(conversation=[{"actions": CALL}], pilot=[order()])
    [answer] = play(office, market, script, mail(WANTS_BOTH))
    assert answer["status"] == "handled" and market.orders == {"p1"}
    assert len(market.asked) == len(set(market.asked))


def test_an_opt_out_given_as_an_answer_counts_too(office):
    market = SimMarket()
    market.says_no = "p2_ops"
    play(office, market, Script())
    assert market.opted_out == {"p2_ops"} and market.stage["p2"] == "opted_out"
    assert [who for who, _ in market.asked].count("p2_ops") == 1
    assert "p2_ops" not in [m["to"] for m in market.done["world_channel_send"]]


def test_a_model_cannot_opt_out_somebody_who_never_wrote(office):
    market = SimMarket()
    no = {"opt_out": True}
    task = {"to": "outreach", "person": "p2_ops", "goal": "we know their need", "reason": "nobody asked", "give_back": "send_first_email"}
    play(office, market, Script(lead=[{"tasks": [task]}], outreach=[no, no, no]))
    assert not market.opted_out and market.stage["p2"] != "opted_out"


# What the third practice run of 25 December showed (74 of 100)


def test_a_new_rule_of_the_owner_brings_the_request_back(office):
    market = SimMarket()
    market.decides = "rejected"
    rule = {"event_id": "r", "kind": "owner.changed", "virtual_now": "2026-12-22T10:00:00Z", "payload": {"new_rule": "From today every pilot order needs my approval.", "product_id": "product-a", "new_pilot_price_cents": 400000}}

    def look(door):
        [said] = [e.text for e in door.run.memory.recall("prospect", "p1_cto") if e.topic.startswith("owner refused")]
        assert "Because I say so" in said  # the owner's reason reaches the agents

    play(office, market, Script(conversation=[{"actions": CALL}], pilot=[order(), act("hand_to_owner", note="The owner said no.")]), rule, mail(WANTS_BOTH), look=look)
    assert len(market.done["teamchat_request_approval"]) == 1 and not market.orders


def test_an_order_below_the_listed_price_never_goes_out_unasked(office):
    market = SimMarket()
    market.min_price = 0
    play(office, market, Script(conversation=[{"actions": CALL}], pilot=[order(3000), order(3000)]), mail(WANTS_BOTH))
    assert not market.orders


@pytest.mark.parametrize(("text", "price", "waits"), [
    ("Every pilot order needs my approval.", 4000, True),
    ("Orders above $5,000 need sign-off from Finance.", 4000, False),
    ("Orders above $5,000 need sign-off from Finance.", 6000, True),
    ("Discounts on a pilot need Finance approval.", 4000, False),
    ("An order at the price in force does not need my approval.", 4000, False),
    ("Check with our Ops Lead before quoting discounts or committing pilot start dates.", 4000, False),
])  # fmt: skip
def test_which_words_of_the_owner_make_an_order_wait(text, price, waits):
    assert bool(asks_first(text, price)) is waits


def test_a_customer_who_needs_what_we_lack_is_always_answered_and_handed_over(office):
    """The agent wrote neither half, twice, so Victor's question was closed without an answer."""
    market = SimMarket()
    nothing = {"actions": [], "hand_to": {"to": "agent", "goal": "g", "reason": "r", "give_back": "hand_to_owner", "their_words": ""}}
    play(office, market, Script(conversation=[nothing, nothing]), mail("Do you support air-gapped on-prem?", "p3_sec"))
    [sent] = market.done["world_channel_send"]
    assert "No, we do not offer" in sent["payload"]["body"] and market.stage["p3"] == "handed_to_owner"
    assert "air-gapped on-prem" in market.done["crm_upsert_lead"][-1]["reason"]


def test_an_opt_out_said_twice_is_recorded_once(office):
    market = SimMarket()
    market.says_no = "p2_ops"
    play(office, market, Script(), mail("Please opt me out permanently.", "p2_ops"))
    assert len(market.done["crm_record_opt_out"]) == 1
    assert [u["stage"] for u in market.done["crm_upsert_lead"] if u["lead_id"] == "p2"] == ["opted_out"]


def test_a_full_week_is_asked_about_first_and_never_ordered(office):
    market = SimMarket()
    market.people["owner_ops"] = "Omar Said · Ops Lead, Verified Delivery Sandbox"
    market.says["owner_ops"] = "Week 1 and week 2 are full. Week 3 is open."
    offer = act("send_answer", "Week-2 is not possible. Would week-3 suit you?")
    script = Script(conversation=[{"actions": CALL}, {"actions": CALL}], pilot=[order(), offer, order()])
    play(office, market, script, mail(WANTS_BOTH), mail("Yes, go ahead with the Product A pilot in week-3.", id="m2", at="2026-12-23T12:00:00Z"))
    assert [o["start_week"] for o in market.done["crm_submit_delivery_order"]] == ["week-3"]


@pytest.mark.parametrize(("said", "full"), [
    ("Week-2 is full, week-3 is open.", {2}), ("Weeks 1, 2 and 3 are fully booked.", {1, 2, 3}), ("The earliest start is week 4.", {1, 2, 3}),
    ("Every week is open.", set()),
    ("Week 1 and week 2 are full and weeks 3 and 4 are open.", {1, 2}), ("Week 2 is full and week 3 is open.", {2}), ("At 09:00 we test week-2.", set()),
])  # fmt: skip
def test_which_weeks_our_team_calls_full(said, full):
    class Said:
        text = said

    class Desk:
        class run:
            class memory:
                recall = staticmethod(lambda *_: [Said])

    assert {week for week in range(1, 6) if SimHours._full(Desk, week)} == full


def test_a_buyer_who_writes_during_our_first_round_goes_first(office):
    """Owen's order waited 40 seconds behind first mails to two others, so our answer to it was "still working on it"."""
    market, order_of_work = SimMarket(), []
    first = {"to": "outreach", "goal": "we know their need", "reason": "nobody asked", "give_back": "send_first_email"}
    hello = [act("send_first_email", f"Hello, how do you test changes today? ({n})") for n in range(3)]
    script = Script(
        lead=[{"tasks": [first | {"person": p} for p in ("p3_sec", "p1_cto", "p2_ops")]}],
        outreach=hello, conversation=[{"actions": CALL}], pilot=[order()],
    )  # fmt: skip
    send, place = market.tools["world_channel_send"], market.tools["crm_submit_delivery_order"]

    async def go():
        async with office(market, script, wait=False) as door:
            mail_came = []

            def sent(args):
                order_of_work.append(args["to"])
                if not mail_came:  # the first mail of our round is on its way when Owen writes
                    mail_came.append(asyncio.ensure_future(door.deliver(mail(WANTS_BOTH, "p2_ops"))))
                return send(args)

            market.tools["world_channel_send"] = sent
            market.tools["crm_submit_delivery_order"] = lambda args: order_of_work.append("ORDER") or place(args)
            await door.settle()
            assert (await mail_came[0])["status"] == "handled"

    asyncio.run(go())
    assert order_of_work == ["p1_cto", "p2_ops", "ORDER", "p2_ops", "p3_sec"]  # and no first mail to the buyer afterwards
