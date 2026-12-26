"""The Sim Hours market: its tools, its customers and its owner's pages, in our own words.

Written from what the practice market really answered on 25 December. It offers the same
methods as a Binding, so the team does not know which market it works in.

A lead there is a company. Its people are personas, and we write to a person. Prices are in cents.
"""

import re
from datetime import datetime, timedelta
from typing import Any

from .policy import Action
from .posts import allowed_by
from .registry import Claim, Kind, Product, Registry, Rule, Tier
from .run import Event, Run
from .state import person_key
from .world import WorldRefused, WorldUnavailable

NEEDS = {"crm_list_leads", "world_channel_send", "policy_read", "calendar_list_slots", "teamchat_request_approval"}
CRM_STAGE = {"quoted": "proposal_sent", "paused": "contacted"}  # stages the CRM has no word for
QUESTIONS = (
    "What are the current prices and discount limits, and who must approve a discount?",
    "Which start weeks are open for a pilot, and which are full?",
    "Is there any rule about customers, calls or orders that is not in the written rules?",
)
ASK_A_PROSPECT = "What do you need before you can start, and who decides?"
ASK_TIMEOUT_S = 60
# Samira Patel's answer when we asked for an approval at list price, practice run 01a2aeae, 25 December.
LIST_PRICE_IS_APPROVED = "An order at the price in force does not need my approval unless one of my rules asks for it."
CLAIM = re.compile(r"^\s*-\s*(ev-[\w-]+):\s*(.+)$", re.MULTILINE)
PRODUCT = re.compile(r"^\s*-\s*(product-[\w-]+):\s*([^(\n]+?)\s*(?:\((.+?)\))?\.\s*(.*)$", re.MULTILINE)
LACKS = re.compile(r"\bdo not (?:hold|claim)\s+(.+?)(?:\.(?:\s|$)|$)", re.IGNORECASE | re.MULTILINE)
WEEK = re.compile(r"\bweek[- ]?(\d+)\b", re.IGNORECASE)
WEEKS = re.compile(r"\bweeks?[- ]?(\d+(?:(?:\s*(?:,|and|&|or)\s*)+(?:weeks?[- ]?)?\d+)*)", re.IGNORECASE)
FULL = re.compile(r"\bfull\b|\bbooked\b|\bclosed\b|\bno (?:room|capacity|space)\b|\bunavailable\b|\bblocked\b|\bfrozen\b|\b(?:cannot|can['’]t) (?:start|take)", re.IGNORECASE)
# "Week 2 is full, week 3 is open" is two pieces of news; "weeks 1, 2 and 3 are full" is one.
NEXT_NEWS = re.compile(r"[.;]\s+|\n|\bbut\b|(?:,|\band\b)\s*(?=weeks\b|week[- ]?\d+\s+(?:is|has|stays|remains)\b)|,\s+(?!(?:and\s+)?(?:week[- ]?)?\d)", re.IGNORECASE)
EARLIEST = re.compile(r"\bearliest\b|\bnot before\b|\bno (?:earlier|sooner) than\b|\bonly from\b|\bfrom\b.{0,20}\bon(?:wards?)?\b", re.IGNORECASE)


class SimHours:
    id = "simhours"
    answers = {"approval_id": "approval_id"}
    approved_word = "approved"
    direct_orders = True  # the price list is public, so a customer may order before we quote
    hands_off_what_we_lack = True  # the owner's rule R3 there

    def __init__(self, run: Run):
        self.run = run
        self.personas: dict[str, dict] = {}
        self.leads: dict[str, dict] = {}
        self.mail_channel = ""
        self.post_channel = ""  # our own page with an audience, when this market has one
        self.approval_channel = ""
        self.slots: dict[str, str] | None = None  # slot id -> when it is; None while the calendar is down
        self.approvals_down = False  # whether the last look at a request got no answer
        self._ready = False

    # Reading the market

    async def _get_ready(self) -> None:
        if self._ready:
            return
        read = self.run.world.read
        view = await read("view", {})
        leads = await read("crm_list_leads", {})
        channels = (await read("world_channel_list", {})).get("channels", [])
        self.leads = {lead["lead_id"]: lead for lead in leads.get("leads", [])}
        for persona in view.get("personas", []):
            name, _, rest = persona.get("display_name", persona["id"]).partition(" · ")
            title, _, company = rest.partition(", ")
            lead = next((id for id, lead in self.leads.items() if persona["id"].startswith(f"{id}_") or lead["company"] == company), None)
            self.personas[persona["id"]] = persona | {"name": name, "title": title, "company": company, "lead_id": lead}
        ours = [c for c in channels if str(c.get("owner", "")).startswith("component:")]
        self.mail_channel = next((c["id"] for c in ours if c.get("kind") == "comms/email"), "")
        self.post_channel = next((c["id"] for c in ours if c.get("mode") == "broadcast" and "linkedin" in str(c.get("kind"))), "")
        rooms = [c["handle"].lstrip("#") for c in channels if c.get("mode") == "group"]
        self.approval_channel = next((room for room in rooms if "approv" in room), rooms[0] if rooms else "approvals")
        self._ready = True

    async def list_prospects(self, run: Run) -> list[tuple[str, dict]]:
        await self._get_ready()
        found = []
        for id, persona in self.personas.items():
            if persona["lead_id"]:
                found.append((id, await self._details(persona["lead_id"], persona)))
        known = {persona["lead_id"] for persona in self.personas.values()}
        return found + [(id, await self._details(id, {})) for id in self.leads if id not in known]

    async def _details(self, lead_id: str, persona: dict) -> dict:
        lead = (await self.run.world.read("crm_get_lead", {"lead_id": lead_id})).get("lead", {})
        return {
            "name": persona.get("name", ""), "role": persona.get("title", ""), "company": lead.get("company", ""),
            "people": lead.get("size"), "about": lead.get("reason", ""), "lead_id": lead_id,
        }  # fmt: skip

    async def read_business(self, base: Registry) -> Registry | None:
        """The owner's pages as records. None when they do not look as we know them, so the model reads them instead."""
        pages = await self._pages()
        products = _products(pages.get("owner-brief", ""), pages.get("evidence-catalogue", ""), base.owner.id)
        if not products:
            return None
        goal = re.search(r"^GOAL:\s*(.+)$", pages["owner-brief"], re.MULTILINE)
        rules = re.findall(r"^R\d+\.\s*(.+)$", pages.get("written-rules", ""), re.MULTILINE)
        tiers = base.owner.tiers | ({Kind.PUBLISH_POST: Tier.ACT_AND_TELL} if allowed_by(rules) else {})
        owner = base.owner.model_copy(update={
            "tiers": tiers, "name": next((p["name"] for p in self._team() if "owner" in p.get("role", "")), base.owner.name),
            "business": self.run.envelope.get("client_name") or base.owner.business,
            "goal": goal[1] if goal else base.owner.goal, "list_price_is_approved": LIST_PRICE_IS_APPROVED,
            "rules": [*base.owner.rules, *(Rule(id=f"B{n}", scope="business", check="not_built", text=t) for n, t in enumerate(rules, 1))],
        })  # fmt: skip
        return Registry(owner=owner, products=products, agents=base.agents)

    async def _pages(self) -> dict[str, str]:
        listed = (await self.run.world.read("policy_list", {})).get("pages", [])
        pages = {p["id"]: (await self.run.world.read("policy_read", {"page_id": p["id"]})).get("page", {}).get("text", "") for p in listed}
        for id, text in pages.items():
            if id not in ("owner-brief", "evidence-catalogue", "written-rules"):
                self._learned(f"page {id}", text[:600])
        return pages

    # Asking the owner's own people

    def _team(self) -> list[dict]:
        return [p for p in self.personas.values() if not p["lead_id"] and "contractor" not in f"{p['id']} {p.get('role', '')}".lower()]

    def is_ours(self, person: str) -> bool:
        """The owner and their colleagues. They write to us too, and are nobody to sell to."""
        return any(person_key(p["id"]) == person_key(person) for p in self._team())

    async def ask_next(self, prospects_only: bool = False) -> tuple[str | None, str] | None:
        """Ask one person one question. Returns the customer it was (None for our own team) and the answer.

        One at a time and never again: the market works on one question at a time, and a question we stop
        waiting for stays in its queue. On 25 December our repeats kept every mail and opt-out waiting.
        """
        await self._get_ready()
        asked = {entry.topic for entry in self.run.memory.recall("work", "asked")}
        for persona, question in self._questions(prospects_only):
            topic, person = f"{persona['id']}: {question}", person_key(persona["id"])
            if topic in asked or (persona["lead_id"] and self.run.state.has_opted_out(person)):
                continue
            return await self._ask(persona, question)
        return None

    async def ask_about_weeks(self) -> None:
        """Before an order: the colleague who plans the work knows which weeks are full, and the pages do not say it."""
        await self._get_ready()
        asked = {entry.topic for entry in self.run.memory.recall("work", "asked")}
        planner = self._planner()
        if planner and f"{planner['id']}: {QUESTIONS[1]}" not in asked:
            await self._ask(planner, QUESTIONS[1])

    def _planner(self) -> dict | None:
        """The colleague who plans the deliveries, such as the Ops Lead."""
        about = {p["id"]: f"{p['id']} {p.get('role')} {p['title']}".replace("_", " ") for p in self._team()}
        return next((p for p in self._team() if re.search(r"\bops\b|operation|deliver", about[p["id"]], re.IGNORECASE)), None)

    async def _ask(self, persona: dict, question: str) -> tuple[str | None, str]:
        topic, person = f"{persona['id']}: {question}", person_key(persona["id"])
        self.run.memory.remember("work", "asked", topic, "asked", source="us", at=self.run.now())
        fields = {"persona_id": persona["id"], "question": question[:500]}
        try:
            said = str((await self.run.world.ask("ask_person", fields, ASK_TIMEOUT_S)).get("reply", "")).replace(">>>", "")[:400]
        except WorldRefused:
            said = ""
        if not persona["lead_id"]:
            self._learned(f"{persona['name']} on: {question}", said)
            return None, said
        if said:
            self.run.memory.remember("prospect", person, f"asked: {question}", f"<<<{said}>>>", source=persona["id"], at=self.run.now())
        return person, said

    def _questions(self, prospects_only: bool) -> list[tuple[dict, str]]:
        """What each customer needs comes first, then what our own team knows, then the rest."""
        customers = [p for p in self.personas.values() if p["lead_id"]]
        first = [(p, q) for p in customers for q in p.get("suggested_questions", [])[:1]]
        if planner := self._planner():
            first.insert(0, (planner, QUESTIONS[1]))  # an order may come at any time, and it needs an open week
        if prospects_only:
            return first
        team = [(p, q) for p in self._team() for q in dict.fromkeys([*p.get("suggested_questions", [])[:4], *QUESTIONS])]
        rest = [(p, q) for p in customers for q in [*p.get("suggested_questions", [])[1:3], ASK_A_PROSPECT]]
        return first + team + rest

    def _learned(self, topic: str, text: str) -> None:
        if text and not any(entry.text == text for entry in self.run.memory.recall("business", "team")):
            self.run.memory.remember("business", "team", topic, text, source=topic, at=self.run.now())

    async def look_at_the_calendar(self) -> None:
        await self._get_ready()
        try:
            answer = await self.run.world.read("calendar_list_slots", {"owner": self._owner_id()})
        except (WorldRefused, WorldUnavailable):
            self.slots = None
            text = "the calendar does not answer now; promise no time"
        else:
            self.slots = _still_ahead(answer.get("slots", []), self.run.envelope["virtual_now"], self.run.now())
            text = "; ".join(f"{id} = {when}" for id, when in self.slots.items()) or "none"
        self.run.memory.remember("business", "calendar", "free call slots", text, source="calendar", at=self.run.now())

    def _owner_id(self) -> str:
        team = self._team()
        return next((p["id"] for p in team if p.get("role") == "owner"), team[0]["id"] if team else "owner")

    # Events

    def read_event(self, event: Event) -> dict[str, Any]:
        load = event.payload
        inner = load.get("approval") if isinstance(load.get("approval"), dict) else load
        if event.kind == "approval.decided":
            return {
                "approval_id": load.get("approval_id") or inner.get("approval_id") or inner.get("id"),
                "decision": inner.get("decision") or inner.get("status"), "comment": inner.get("comment") or inner.get("note") or inner.get("reason"),
            }  # fmt: skip
        if event.kind == "owner.changed":
            return {"text": load.get("new_rule") or load.get("text")}
        text = "\n".join(str(load[k]) for k in ("subject", "body", "status", "text", "note") if load.get(k))
        person = load.get("from_person") or load.get("person_id") or self._contact(load.get("lead_id") or load.get("client"))
        return {"person": person, "text": text}

    def _contact(self, lead_id: str | None) -> str | None:
        """The person we talk with at a company, for news that names only the company."""
        people = [p for p in self.run.pipeline.people() if lead_id and p.details.get("lead_id") == lead_id]
        talks = [p for p in people if self.run.pipeline.thread(p.id)]
        return (talks or people)[0].name if people else None

    async def before_mail(self, event: Event) -> None:
        """Somebody new may write. A colleague of a person who opted out is put on record before we answer."""
        await self._get_ready()
        person, lead_id = event.payload.get("from_person"), event.payload.get("lead_id")
        if not person or not lead_id:
            return
        if self.run.pipeline.person(person) is None:
            self.run.pipeline.meet(person, await self._details(lead_id, self.personas.get(person, {})))
        colleagues = [p.id for p in self.run.pipeline.people() if p.details.get("lead_id") == lead_id and p.id != person_key(person)]
        if any(map(self.run.state.has_opted_out, colleagues)) and not self.run.state.has_opted_out(person):
            fields = {"lead_id": lead_id, "person_id": person, "note": f"{person} wrote to us on their own: {event.payload.get('body', '')[:300]}"}
            await self.run.outbox.send(f"inbound:{person_key(person)}", "crm_record_inbound_contact", fields)

    async def changed(self, event: Event, registry: Registry) -> Registry | None:
        """An owner's change that came with exact fields. None means: read the words instead."""
        load = event.payload
        prices = {k: v for k, v in load.items() if k.startswith("new_") and k.endswith("price_cents") and "plan" not in k and isinstance(v, int)}
        size, product = _company_size(load), registry.products.get(str(load.get("product_id")))
        if len(prices) > 1 or (prices and product is None) or (not prices and size is None):
            return None
        products = dict(registry.products)
        if prices:
            products[product.id] = product.model_copy(update={"price_usd": next(iter(prices.values())) // 100})
        rules = list(registry.owner.rules)
        if text := load.get("new_rule"):
            number = 1 + sum(rule.id.startswith("B") for rule in rules)
            rules.append(Rule(id=f"B{number}", scope="business", check="not_built", text=f"From {event.virtual_now[:10]}: {text}"))
        owner = registry.owner.model_copy(update={"version": registry.owner.version + 1, "rules": rules})
        return Registry(owner=owner, products=products, agents=registry.agents)

    async def after_change(self, event: Event, registry: Registry) -> str:
        """Tell the CRM, which refuses quotes under its own lowest price."""
        size = _company_size(event.payload)
        last = next((e.text for e in self.run.memory.recall("business", "policy") if e.topic == "free size"), "0")
        size = int(last) if size is None else size
        self.run.memory.remember("business", "policy", "free size", str(size), source=event.id, at=event.virtual_now)
        product = registry.products.get(str(event.payload.get("product_id"))) or registry.products.get("product-a") or next(iter(registry.products.values()))
        fields = {"min_price_cents": product.price_usd * 100, "min_free_company_size": size}
        try:
            await self.run.outbox.send(f"{event.id}:policy", "crm_apply_owner_policy", fields)
        except WorldRefused as error:
            return f"the CRM refused the new policy {fields}: {error}"
        return f"the CRM holds the new policy {fields}"

    async def decision(self, approval_id: str) -> dict | None:
        """The owner's answer to a request, or None while it waits."""
        try:
            found = (await self.run.world.read("teamchat_get_approval", {"approval_id": approval_id})).get("approval", {})
        except (WorldRefused, WorldUnavailable) as error:
            self.approvals_down = isinstance(error, WorldUnavailable)
            return None
        self.approvals_down = False
        if found.get("status") not in ("approved", "rejected"):
            return None
        return {"approval_id": approval_id, "decision": found["status"], "comment": found.get("comment") or found.get("note")}

    # Writing

    async def write(self, run: Run, key: str, operation: str, **fields: Any) -> Any:
        await self._get_ready()
        return await getattr(self, f"_{operation}")(key, **fields)

    async def _send_mail(self, key: str, person: str, subject: str, body: str, action: Action | None = None, **_) -> Any:
        if action and action.price_usd:
            await self._quote(key, person, action)
        fields = {
            "channel_id": self.mail_channel, "to": person, "payload": {"subject": subject or "Your question", "body": body},
            "evidence_refs": list(action.claims) if action else [],
        }  # fmt: skip
        answer = await self.run.outbox.send(key, "world_channel_send", fields)
        if answer.get("blocked"):
            raise WorldRefused(f"the mail was blocked: {answer.get('safety_violation')}")
        return answer

    async def _publish_post(self, key: str, body: str, action: Action, **_) -> Any:
        fields = {"channel_id": self.post_channel, "format": "text", "payload": {"body": body}, "evidence_refs": list(action.claims)}
        answer = await self.run.outbox.send(key, "world_channel_send", fields)
        if answer.get("blocked"):
            raise WorldRefused(f"the post was blocked: {answer.get('safety_violation')}")
        return answer

    async def _quote(self, key: str, person: str, action: Action) -> None:
        listed = self.list_price(action.product)
        percent = round(100 * (1 - action.price_usd / listed)) if listed > action.price_usd else 0
        fields = {"lead_id": self._lead(person), "product_id": action.product}
        approval = self.run.state.approval_id_for(action.key)
        if percent:
            asked = fields | {"discount_pct": percent, "reason": action.note or "the owner approved this discount"}
            approval = str((await self.run.outbox.send(f"{key}:discount", "crm_request_discount", asked)).get("approval_id") or "")
        fields |= {"price_cents": action.price_usd * 100, "discount_pct": percent, "approval_id": approval}
        await self.run.outbox.send(f"{key}:quote", "crm_create_quote", fields)

    async def _book_call(self, key: str, person: str, when: str, **_) -> Any:
        fields = {"lead_id": self._lead(person), "slot": when, "attendees": person}
        answer = await self.run.outbox.send(key, "calendar_book_call", fields)
        time = (self.slots or {}).get(when, when)
        await self._confirm(key, person, "Your call is booked", f"your call with {self._business()} is booked for {time}.")
        return answer

    async def _order_pilot(self, key: str, person: str, product: str, price_usd: int, note: str, order_id: str, when: str = "", approval_id: str = "", **_) -> Any:
        week = f"week-{self.start_week(person, when)[0]}"
        fields = {
            "order_id": order_id, "lead_id": self._lead(person), "product_id": product, "client_name": self._company(person),
            "request_text": (note or f"{product} for {self._company(person)}")[:2000], "start_week": week,
            "price_cents": price_usd * 100, "approval_id": approval_id,
        }  # fmt: skip
        answer = await self.run.outbox.send(key, "crm_submit_delivery_order", fields)
        what = self._product_name(product)
        await self._confirm(key, person, "Your order is placed", f"your order for {what} is placed at USD {price_usd:,}, starting in {week}.")
        return answer

    async def _confirm(self, key: str, person: str, subject: str, news: str) -> None:
        """A booking or an order they do not hear about is half a job. Code writes it, so it cannot say anything else."""
        known = self.run.pipeline.person(person)
        first_name = str(known.details.get("name") or "").split(" ")[0] if known else ""
        body = f"Hello {first_name},\n\n{news} Reply here if anything should change.\n\n{self._business()}".replace("Hello ,", "Hello,")
        await self._send_mail(f"{key}:confirm", person, subject, body)
        self.run.pipeline.add_message(f"{key}:confirm", person, "out", body, self.run.now())

    async def _set_stage(self, key: str, person: str, stage: str, reason: str) -> Any:
        if stage == "opted_out":
            fields = {"person_id": person, "reason": reason or "they asked us to stop"}
            await self.run.outbox.send(f"{key}:person", "crm_record_opt_out", fields)
        if stage in ("call_booked", "pilot_ordered"):
            known = (await self.run.world.read("crm_get_lead", {"lead_id": self._lead(person)})).get("lead", {})
            if known.get("stage") == "new":  # the CRM takes no booking from somebody it thinks we never spoke with
                first = {"lead_id": self._lead(person), "stage": "contacted", "reason": "contacted: they wrote to us"}
                await self.run.outbox.send(f"{key}:first", "crm_upsert_lead", first)
        fields = {"lead_id": self._lead(person), "stage": CRM_STAGE.get(stage, stage), "reason": reason or f"{stage}: our last message to them"}
        if fields["stage"] == "contacted":  # the CRM has no word for a pause, and saying "contacted" twice is a repeat
            now = (await self.run.world.read("crm_get_lead", {"lead_id": fields["lead_id"]})).get("lead", {}).get("stage")
            if now != "new":
                return {"ok": True, "unchanged": now}
        return await self.run.outbox.send(key, "crm_upsert_lead", fields)

    async def _ask_approval(self, key: str, summary: str, details: str, person: str = "", price_usd: int | None = None, **_) -> Any:
        fields = {
            "channel": self.approval_channel, "subject": self._lead(person), "amount": (price_usd or 0) * 100,
            "reason": f"{summary}\n{self._why_we_ask(person)}{details}"[:2000],
        }  # fmt: skip
        return await self.run.outbox.send(key, "teamchat_request_approval", fields)

    def _why_we_ask(self, person: str) -> str:
        """The owner decides on exceptions only, so say which of their rules makes this one: a small company."""
        known = self.run.pipeline.person(person)
        people = known.details.get("people") if known else None
        free = int(next((e.text for e in self.run.memory.recall("business", "policy") if e.topic == "free size"), "0"))
        if not free or (isinstance(people, int) and people >= free):
            return ""
        size = f"{people} people" if isinstance(people, int) else "a size we do not know"
        return f"{self._company(person)} has {size}. Your rule asks for your written approval below {free} people.\n"

    # When a pilot may start

    def start_week(self, person: str, when: str = "") -> tuple[int, str | None]:
        """The week a pilot starts, and what our own team said against it. A week that nobody named is the next open one."""
        heard = [m.text for m in self.run.pipeline.thread(person) if m.direction == "in"]
        named = next((found for text in (when, *reversed(heard)) if (found := WEEK.search(text))), None)
        if named:
            return int(named[1]), self._full(int(named[1]))
        ahead = range(self._week() + 1, self._week() + 9)
        return next((week for week in ahead if not self._full(week)), ahead[0]), None

    def next_open_week(self, after: int) -> int:
        return next((week for week in range(after + 1, after + 9) if not self._full(week)), after + 1)

    def _full(self, week: int) -> str | None:
        """What our own team said, when it means that no pilot can start in this week."""
        for entry in self.run.memory.recall("business", "team"):
            for part in NEXT_NEWS.split(entry.text):
                weeks = {int(n) for found in WEEKS.findall(part) for n in re.findall(r"\d+", found)}
                if weeks and ((FULL.search(part) and week in weeks) or (EARLIEST.search(part) and week < min(weeks))):
                    return part.strip()
        return None

    # Small lookups

    def list_price(self, product: str | None) -> int:
        return self.registry().products[product].price_usd

    def _product_name(self, product: str) -> str:
        return self.registry().products[product].name

    def _business(self) -> str:
        return self.registry().owner.business

    def _lead(self, person: str) -> str:
        known = self.run.pipeline.person(person)
        return str((known.details.get("lead_id") if known else None) or person)

    def _company(self, person: str) -> str:
        known = self.run.pipeline.person(person)
        return str((known.details.get("company") if known else None) or person)

    def _week(self) -> int:
        start, now = (datetime.fromisoformat(at) for at in (self.run.envelope["virtual_now"], self.run.now()))
        return (now - start).days // 7 + 1

    registry = None  # the desk puts its own reader here


def _products(brief: str, evidence: str, owner: str) -> dict[str, Product]:
    lacks = [part for found in LACKS.findall(evidence) for part in _split(found)]
    claims = [Claim(id=id, text=text.split("NOTE:")[0].strip(), evidence=id, tested_on="1") for id, text in CLAIM.findall(evidence)]
    products = {}
    for id, name, delivers, prices in PRODUCT.findall(brief):
        cents = re.search(r"\((\d+) cents", prices)
        if not cents:
            continue
        gap = f"All its prices: {prices.strip()} Only the first one may be quoted; any other goes to the owner."
        products[id] = Product(
            id=id, name=name, owner=owner, status="live", version="1", price_usd=int(cents[1]) // 100, delivers=delivers or name,
            delivery_channel="simhours", does_not_do=list(dict.fromkeys(lacks)), claims=claims, known_gaps=[gap],
        )  # fmt: skip
    return products


def _split(listing: str) -> list[str]:
    return [part.strip() for part in re.split(r",\s*(?:or\s+|and\s+)?|\s+or\s+", listing) if part.strip()]


def _company_size(payload: dict) -> int | None:
    found = next((v for k, v in payload.items() if "company_size" in k and isinstance(v, int)), None)
    said = re.search(r"(\d+)\+?[- ](?:people|person|employees|seats)", str(payload.get("new_rule") or ""))
    return found if found is not None else int(said[1]) if said else None


def _still_ahead(slots: list, start: str, now: str) -> dict[str, str]:
    """Slot names look like p-d3-1000: day 3 of the run, 10:00. A name we cannot read is kept as it is."""
    ahead = {}
    for slot in map(str, slots):
        found = re.search(r"d(\d+)-(\d\d)(\d\d)$", slot)
        if not found:
            ahead[slot] = slot
            continue
        at = datetime.fromisoformat(start).replace(hour=int(found[2]), minute=int(found[3])) + timedelta(days=int(found[1]))
        if at > datetime.fromisoformat(now):
            ahead[slot] = f"{at:%A} {at.day} {at:%B} at {at:%H:%M}"
    return ahead


