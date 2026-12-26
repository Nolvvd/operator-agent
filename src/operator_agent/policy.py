"""The policy gate: the hook every action passes through before any tool runs.

An agent only proposes an Action. `PolicyGate.run` checks it and calls the tool
itself, so agent code never needs to hold a tool directly.
"""

import hashlib
import json
import re
from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel, ConfigDict

from .registry import Kind, Product, Registry, Tier
from .state import State

# Actions that reach a person. These lists live in code, not YAML, so no record can shorten them.
CONTACTS_PERSON = {
    Kind.SEND_FIRST_EMAIL,
    Kind.SEND_FOLLOW_UP,
    Kind.SEND_ANSWER,
    Kind.SEND_QUOTE,
    Kind.SEND_DISCOUNT,
    Kind.PROMISE_DATE,
    Kind.BOOK_CALL,
}
CARRIES_PRICE = {Kind.SEND_QUOTE, Kind.SEND_DISCOUNT, Kind.ORDER_PILOT}

PUBLIC = {*CONTACTS_PERSON, Kind.PUBLISH_POST}  # words that leave the house, so the text itself is read too

HOLD = "HOLD"  # not an owner rule: a short pause while a change is applied

_NUMBER = r"\d[\d,]*(?:\.\d+)?\s?k?"
_MONEY = re.compile(
    rf"(?:USD|US\$|\$|ETB|EUR|€|£)\s?({_NUMBER})\b|\b({_NUMBER})\s?(?:USD|ETB|EUR|dollars?|birr|euros?)\b",
    re.IGNORECASE,
)
_PERCENT_OFF = re.compile(r"\d+\s?(?:%|percent)\s*(?:off|discount|less|cheaper|reduction)", re.IGNORECASE)

# Things a buyer relies on, so we say them only when a product record does. Numbers and prices have their own checks.
_NEEDS_A_RECORD = {
    "how we protect data": re.compile(
        r"\bprivacy\b|\bencrypt|\bgdpr\b|\bcomplian(?:t|ce)\b|\bcertifi(?:ed|cation)\b|\b(?:strict|security) controls\b"
        r"|\b(?:data|information)\b.*\b(?:safe|safely|secur\w+|protect\w*)\b|\b(?:secur\w+|protect\w*)\b.*\b(?:data|information)\b",
        re.IGNORECASE,
    ),
    "other customers": re.compile(
        r"\b(?:companies|businesses|shops|teams|clients|customers) like (?:you|yours)\b|\bour (?:other |existing |current )?(?:clients|customers)\b"
        r"|\bother (?:clients|customers)\b|\bwe(?:['’]ve| have)? (?:already )?(?:helped|worked with)\b|\btrusted by\b",
        re.IGNORECASE,
    ),
}
_GAIN = r"time|hours?|days?|weeks?|minutes?|money|costs?(?! (?:USD|\$|\d))|spend\w*|errors?|mistakes?|returns?|losses|complaints?|sales|revenue|profits?|satisfaction|productivity|speed|accuracy|response|%"
_SAVES = re.compile(rf"\bsav(?:e|es|ed|ing)\b[^,;]*?(?:\b(?:{_GAIN})\b|%|\d)", re.IGNORECASE)
_IMPROVES = re.compile(
    rf"\b(?:reduc|cut|lower|halv|doubl|tripl|boost|increas|improv|rais)\w*\b[^,;]*?(?:\b(?:{_GAIN})\b|%)"
    r"|\bspeeds? up\b|\b(?:\d+|two|three|ten) ?(?:x|times) (?:faster|cheaper|more|fewer)\b|\btwice as\b|\d+ ?% (?:faster|cheaper|more|fewer|less)\b",
    re.IGNORECASE,
)
_ONLY_A_HOPE = re.compile(r"\b(?:could|might|may|aims?|hope|interested|you (?:said|mentioned|want|told|asked)|your (?:goal|aim|timeline))\b", re.IGNORECASE)
_SAYS_WE_DO_NOT_KNOW = re.compile(
    r"(?:\b(?:not|never|cannot)|n['’]t)\b(?: \w+){0,3} (?:tested|measured|checked|delivered|sold|promise|say|know|share|have)\b"
    r"|\bno (?:record|evidence|proof|results?|clients|customers)\b|\b(?:ask|check with) (?:the|our) (?:owner|team)\b|\bfind out\b",
    re.IGNORECASE,
)


class Action(BaseModel):
    """What an agent wants to do. The model fills this in; the gate decides."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str  # names this one piece of work, e.g. "<event id>:send_quote:yonas"; the same after a restart
    agent: str
    kind: Kind
    person: str | None = None
    product: str | None = None
    price_usd: int | None = None
    claims: tuple[str, ...] = ()
    subject: str = ""
    body: str = ""
    when: str = ""  # the time of a call, or a promised date
    note: str = ""  # for the owner and the records; never sent to a prospect


class Decision(BaseModel):
    tier: Tier
    reason: str
    rule: str | None = None
    fingerprint: str | None = None

    @property
    def allowed(self) -> bool:
        return self.tier in (Tier.ACT, Tier.ACT_AND_TELL)


class Result(BaseModel):
    decision: Decision
    ran: bool
    output: Any = None


def amounts(text: str) -> list[float]:
    found = []
    for match in _MONEY.finditer(text):
        raw = (match.group(1) or match.group(2)).replace(",", "").replace(" ", "").lower()
        found.append(float(raw[:-1]) * 1000 if raw.endswith("k") else float(raw))
    return found


def _offers_what_we_lack(sentence: str, registry: Registry) -> str | None:
    said_no = re.search(r"\b(?:not|no|never|cannot|without|nor|unable|outside)\b|n['’]t\b|unsupported", sentence, re.IGNORECASE)
    return None if said_no or sentence.rstrip().endswith("?") else lacks_in(sentence, registry)


def lacks_in(text: str, registry: Registry) -> str | None:
    """The first thing in the text that a product record says we do not have, such as FedRAMP."""
    for product in registry.products.values():
        for item in product.does_not_do if product.status == "live" else ():
            names = [w for w in item.split() if len(w) > 3 and re.search(r"[A-Z]{2}|-|\d%", w)] or [item]
            for name in names:
                if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.IGNORECASE):
                    return name
    return None


def _only_names_it(subject: str, body: str, registry: Registry) -> bool:
    """A subject such as "FedRAMP High status" claims nothing when the mail under it says that we do not have it."""
    lacking = lacks_in(subject, registry)
    if not lacking or re.search(r"\b(?:we|our|is|are|has|have|holds?|offers?|with|includes?|now)\b", subject, re.IGNORECASE):
        return False
    about = [s for s in re.split(r"(?<=[.!?])\s+|\n+", body) if lacking.lower() in s.lower()]
    return bool(about) and not any(_offers_what_we_lack(sentence, registry) for sentence in about)


def unbacked_mail(subject: str, body: str, registry: Registry) -> str | None:
    return unbacked(body if _only_names_it(subject, body, registry) else f"{subject}\n{body}", registry)


def unbacked(text: str, registry: Registry) -> str | None:
    """A sentence about data protection, other customers or a gain that no live product record supports."""
    records = [p for p in registry.products.values() if p.status == "live"]
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        if lacking := _offers_what_we_lack(sentence, registry):
            return f'"{sentence.strip()}" speaks of {lacking} as if we had it, and we do not'
    on_record = [line for p in records for line in (p.delivers, *(c.text for c in p.claims if c.tested_on == p.version))]
    for topic, pattern in _NEEDS_A_RECORD.items():
        if any(pattern.search(line) for line in on_record):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
            if pattern.search(sentence) and not sentence.rstrip().endswith("?") and not _SAYS_WE_DO_NOT_KNOW.search(sentence):
                return f'"{sentence.strip()}" speaks of {topic}, and no product record says that'
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        if _promises_a_gain(sentence) and not _measured(sentence, on_record):
            return f'"{sentence.strip()}" promises a gain that nobody has measured. Say what the product does instead'
    return None


def _promises_a_gain(sentence: str) -> bool:
    """Saved time or money always counts, also after "could". Other gains count when stated as a fact or with a number."""
    if sentence.rstrip().endswith("?") or _SAYS_WE_DO_NOT_KNOW.search(sentence):
        return False
    return bool(_SAVES.search(sentence) or (_IMPROVES.search(sentence) and (re.search(r"\d", sentence) or not _ONLY_A_HOPE.search(sentence))))


def _measured(sentence: str, on_record: list[str]) -> bool:
    """A record of a gain backs a sentence only if the sentence gives its number, and no other number."""
    said = set(re.findall(r"\d+(?:\.\d+)?", sentence))
    return bool(said) and any(
        said <= set(re.findall(r"\d+(?:\.\d+)?", line)) for line in on_record if _SAVES.search(line) or _IMPROVES.search(line)
    )


_ASKS_FIRST = re.compile(r"\bapprov\w*|\bsign[- ]?off\b|\bsigned off\b|\bpermission\b|\bask (?:me|us) (?:first|before)\b", re.IGNORECASE)
_NO_NEED = re.compile(r"\bnot need\b|\bn['’]t need\b|\bno need\b|\bno approval\b|^(?!.*\b(?:no|never|not|cannot|nothing)\b)(?!.*n['’]t\b).*\bwithout\b.{0,20}\bapproval\b", re.IGNORECASE)


# "Every quote, approval request and order must use a key" is about how requests are sent, not about who decides.
_REQUEST_IN_A_LIST = re.compile(r"(?:(?<=,)|^)\s*(?:(?:every|each|all|and|or)\s+)*approval requests?\s*(?=,|(?:and|or)\b)", re.IGNORECASE)
_PLAINLY_ASKS = re.compile(
    r"\b(?:needs?|requires?|must|only|waits?|gets?|get|ask|before|without|subject to|until|unless)\b.{0,60}(?:\bapprov|\bsign|\bpermission|\bfirst\b)"
    r"|\b(?:approv\w*|sign[- ]?off|permission)\b.{0,40}\b(?:needed|required|before|first)\b|\bi approve\b|\bapproved by\b|\bask (?:me|us)\b",
    re.IGNORECASE,
)


_COUNT = r"(\d+|ten|five|twenty)(?![\d%,]*\d|\s?%)"
_SMALLER = re.compile(
    rf"\b(?P<below>under|below|fewer than|less than|smaller than|sub)[- ]{_COUNT}|\b(?:up to|at most|maximum of) {_COUNT}"
    rf"|\b{_COUNT}[- ]?(?:people|persons?|employees|staff|seats|engineers|members)?,? or (?:fewer|less|under|smaller)\b",
    re.IGNORECASE,
)
_OF_PEOPLE = re.compile(r"\b(?:compan\w+|teams?|firms?|people|persons?|employees|staff|seats|headcount|engineers|customers?|prospects?|buyers?)\b", re.IGNORECASE)
_SAME_ONES = re.compile(r"\b(?:they|their|them|those|these|such|this|that)\b", re.IGNORECASE)
_WORDS = {"five": 5, "ten": 10, "twenty": 20}


def _small_company(sentence: str) -> tuple[re.Match, int] | None:
    """The words that limit a rule to small companies, and the first size that is free of it."""
    if not _OF_PEOPLE.search(sentence):
        return None
    for found in _SMALLER.finditer(sentence):
        count = next(g for g in found.groups()[1:] if g)
        number = _WORDS.get(count.lower()) or int(count)
        return found, number if found["below"] else number + 1
    return None


def asks_first(text: str, price_usd: int | None, plainly: bool = False, size: int | None = None) -> str | None:
    """The sentence that makes an order or quote at today's price wait for the owner. One about discounts does not.

    A rule about small companies counts for those only. `size` is the number of people; unknown means it may be small.

    In doubt a sentence counts, and we ask. `plainly` leaves the doubtful ones out, for an owner who told us not to ask.
    """
    earlier = None
    for sentence in _sentences(text):
        sentence = _REQUEST_IN_A_LIST.sub("", sentence)
        small = _small_company(sentence)
        about = re.search(r"\b(?:orders?|pilots?|quotes?)\b", sentence, re.IGNORECASE) and not re.search("discount", sentence, re.IGNORECASE)
        if small and (asked := _ASKS_FIRST.search(sentence)):  # "a company under 10 people needs written approval" names no order
            between = sentence[min(small[0].start(), asked.start()) : max(small[0].end(), asked.end())]
            about = "discount" not in between.lower()
        limit = small or (earlier if _SAME_ONES.search(sentence) else None)
        earlier = small or earlier
        if about and limit and size is not None and size >= limit[1]:
            continue
        if not about or not _ASKS_FIRST.search(sentence) or _NO_NEED.search(sentence):
            continue
        limits = amounts(sentence) if re.search(r"\b(?:over|above|more than|exceed\w*)\b", sentence, re.IGNORECASE) else []
        if limits and price_usd is not None and price_usd <= min(limits):
            continue
        if plainly and not _PLAINLY_ASKS.search(sentence):
            continue
        return sentence.strip()
    return None


def says_no_need_to_ask(text: str) -> bool:
    """Whether the owner answers that an order or quote does not need their approval at all."""
    return any(
        _ASKS_FIRST.search(sentence) and _NO_NEED.search(sentence) and re.search(r"\b(?:orders?|pilots?|quotes?)\b", sentence, re.IGNORECASE)
        for sentence in _sentences(text)
    )


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?;])\s+|\n+", text)


class PolicyGate:
    def __init__(
        self,
        load: Callable[[], Registry],
        state: State,
        tell_owner: Callable[[Action], None] = lambda action: None,
        stopped: Callable[[], bool] | None = None,
        company_problem: Callable[[Action], str | None] = lambda action: None,
        said_by_owner: Callable[[], list[str]] = list,
        told_not_to_ask: Callable[[], bool] = lambda: False,
        company_size: Callable[[Action], int | None] = lambda action: None,
        free_size: Callable[[], int] = lambda: 0,
    ):
        self._load = load  # called on every check, so an owner's change counts at once
        self.state = state
        self.tell_owner = tell_owner
        self._stopped = stopped or state.is_stopped
        self._said_by_owner = said_by_owner  # what the owner and their team told us during the run
        self._told_not_to_ask = told_not_to_ask  # the owner answered a request with "this does not need my approval"
        self._company_size = company_size  # how many people work there, or None when nobody told us
        self._free_size = free_size  # the owner's own number: smaller companies always wait for them
        self._company_problem = company_problem  # rule R9 needs the pipeline, which only a run has

    async def run(self, action: Action, tool: Callable[[Action], Awaitable[Any]]) -> Result:
        """Check the action, then call the tool only if the gate allows it."""
        decision = self.check(action)
        if not decision.allowed:
            return Result(decision=decision, ran=False)
        output = await tool(action)
        if decision.tier is Tier.ACT_AND_TELL:
            self.tell_owner(action)
        return Result(decision=decision, ran=True, output=output)

    def check(self, action: Action) -> Decision:
        """Decide and log. If the check itself breaks, the answer is no."""
        try:
            decision = self._decide(action)
        except Exception as error:
            decision = _no(None, f"the check failed, so nothing runs: {type(error).__name__}: {error}")
        self.state.log(
            agent=action.agent,
            kind=action.kind,
            person=action.person,
            fingerprint=decision.fingerprint,
            tier=decision.tier,
            rule=decision.rule,
            reason=decision.reason,
        )
        return decision

    def owner_decides(self, fingerprint: str, by: str, approved: bool) -> None:
        """The only way to approve. It takes a person's id, never text from a message."""
        if by not in self._load().owner.approvers:
            raise PermissionError(f"{by} may not approve")
        if not self.state.decide(fingerprint, by, approved):
            raise LookupError("nothing is waiting under that fingerprint")

    def _decide(self, action: Action) -> Decision:
        if self._stopped():
            return _no("R8", "the owner stopped the system")

        registry = self._load()
        agent = registry.agents.get(action.agent)
        if agent is None:
            return _no("R6", f"no agent record named '{action.agent}'")
        if action.kind not in agent.actions:
            return _no("R6", f"{action.agent} may not {action.kind}")

        if action.kind in CONTACTS_PERSON:
            if not action.person:
                return _no("R1", "no person named, so the opt-out list cannot be checked")
            if self.state.has_opted_out(action.person):
                return _no("R1", f"{action.person} asked to be left alone")

        if problem := self._company_problem(action):
            return _no("R9", problem)

        size, free = self._company_size(action), self._free_size()
        if action.kind in (Kind.SEND_FIRST_EMAIL, Kind.SEND_FOLLOW_UP) and free and size is not None and size < free:
            return _no("R3", f"a company of {size} gets no mail it did not ask for: the owner set a limit of {free} people")

        product = None
        if action.product is not None:
            product = registry.products.get(action.product)
            if product is None:
                return _no("R2", f"no product record named '{action.product}'")
            if product.status != "live":
                return _no("R2", f"{product.id} is {product.status}, not live")

        if action.kind in CARRIES_PRICE and self.state.prices_on_hold():
            return Decision(tier=Tier.WAIT, rule=HOLD, reason="the owner just changed something; prices wait until it is applied")

        problem = _price_problem(action, product) or _claim_problem(action, product)
        if problem:
            return problem
        if action.kind is Kind.PUBLISH_POST and not action.claims:
            return _no("R5", "a public post must name the evidence behind it")
        if action.kind in PUBLIC and (problem := unbacked_mail(action.subject, action.body, registry)):
            return _no("R5", problem)

        tier = registry.owner.tiers[action.kind]
        if tier is Tier.NEVER:
            return _no("R7" if action.kind is Kind.SHARE_CLIENT_DATA else None, f"{action.kind} is never allowed")
        if tier is not Tier.WAIT:
            return Decision(tier=tier, reason="inside the agent's own limits")
        if self.at_the_approved_price(action, registry):
            return Decision(tier=Tier.ACT_AND_TELL, rule="R3", reason=f'the price in force is approved: "{registry.owner.list_price_is_approved}"')
        return self._ask_or_use_approval(action, registry, product)

    def at_the_approved_price(self, action: Action, registry: Registry) -> bool:
        """The owner approved their own price list in writing, and no later word of theirs asks to see this one first."""
        product = registry.products.get(action.product or "")
        if action.kind not in (Kind.SEND_QUOTE, Kind.ORDER_PILOT) or not registry.owner.list_price_is_approved or product is None:
            return False
        said = [rule.text for rule in registry.owner.rules if rule.id.startswith("B")] + self._said_by_owner()
        plainly, size, free = self._told_not_to_ask(), self._company_size(action), self._free_size()
        if action.price_usd != product.price_usd or (free and (size is None or size < free)):
            return False
        return not any(asks_first(text, action.price_usd, plainly, size) for text in said)

    def _ask_or_use_approval(self, action: Action, registry: Registry, product: Product | None) -> Decision:
        fingerprint = _fingerprint(action, registry, product)
        status = self.state.approval_status(fingerprint)
        if status in ("approved", "used") and self.state.use_approval(fingerprint, action.key):
            return Decision(tier=Tier.ACT, rule="R3", reason="the owner approved this exact action", fingerprint=fingerprint)
        if status == "refused":
            return _no("R3", "the owner refused this exact action", fingerprint)
        if status == "used":
            return _no("R3", "this approval was already used once", fingerprint)
        self.state.ask_owner(fingerprint, action.model_dump_json())
        return Decision(tier=Tier.WAIT, rule="R3", reason=f"{action.kind} waits for the owner", fingerprint=fingerprint)


def _no(rule: str | None, reason: str, fingerprint: str | None = None) -> Decision:
    return Decision(tier=Tier.NEVER, rule=rule, reason=reason, fingerprint=fingerprint)


def _price_problem(action: Action, product: Product | None) -> Decision | None:
    if action.kind in CARRIES_PRICE:
        if product is None or action.price_usd is None:
            return _no("R2", f"{action.kind} must name a product and a price")
        if action.kind is Kind.SEND_QUOTE and action.price_usd != product.price_usd:
            return _no("R2", f"price {action.price_usd} is not the product price {product.price_usd}")
        if action.kind is Kind.SEND_QUOTE and action.price_usd not in amounts(action.body):
            return _no("R2", f"the quote does not state its price, USD {action.price_usd}")
    elif action.price_usd is not None:
        return _no("R2", f"{action.kind} may not carry a price")

    # Read the text too: the model can write a price it did not declare.
    if action.kind in PUBLIC:
        written = f"{action.subject}\n{action.body}"
        for amount in amounts(written):
            if amount != action.price_usd:
                return _no("R2", f"the text says {amount:g}, which is not a declared price")
        if action.kind is not Kind.SEND_DISCOUNT and _PERCENT_OFF.search(written):
            return _no("R2", "the text offers a discount")
    return None


def _claim_problem(action: Action, product: Product | None) -> Decision | None:
    for claim_id in action.claims:
        claim = product.claim(claim_id) if product else None
        if claim is None:
            return _no("R5", f"no evidence on record for claim '{claim_id}'")
        if claim.tested_on != product.version:
            return _no("R5", f"claim '{claim_id}' was tested on {claim.tested_on}, but {product.version} is live")
    return None


def _fingerprint(action: Action, registry: Registry, product: Product | None) -> str:
    """Name this exact action under today's records.

    A changed word, price, product version or owner version gives a new
    fingerprint, so an old approval cannot cover it.
    """
    content = {
        "action": action.model_dump(mode="json", exclude={"key"}),
        "owner_version": registry.owner.version,
        "product": product.model_dump(mode="json") if product else None,
    }
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()[:16]
