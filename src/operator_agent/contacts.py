"""Rule R9: one active contact per company.

The contact is the person who wrote to us last. If nobody there has written, it is
the first person we wrote to, until they have stayed silent through every reminder.
Colleagues of the contact get nothing they did not ask for. If one of them writes
to us, they get an answer, and from then on they are the contact.
"""

import re
from datetime import datetime, timedelta

from .pipeline import Message, Person, Pipeline
from .policy import CONTACTS_PERSON, Action
from .registry import Kind
from .state import person_key

ANSWER_DAYS = 2  # working days a prospect gets before we look at them again
MAX_UNANSWERED = 4  # the first email and three follow-ups
UNASKED = {Kind.SEND_FIRST_EMAIL, Kind.SEND_FOLLOW_UP}
LEGAL_FORM = re.compile(r" (plc|ltd|llc|inc|gmbh|limited|share company|sc)$")


def working_days(start: str, end: str) -> int:
    first, last = datetime.fromisoformat(start).date(), datetime.fromisoformat(end).date()
    return sum((first + timedelta(days=n)).weekday() < 5 for n in range(1, (last - first).days + 1))


def gave_up(thread: list[Message]) -> bool:
    return len(thread) >= MAX_UNANSWERED and all(m.direction == "out" for m in thread[-MAX_UNANSWERED:])


def company_of(person: Person) -> str:
    """The company's name without case, punctuation or legal form. Empty if we do not know it."""
    name = str(person.details.get("company") or "").lower().replace(".", "")
    return LEGAL_FORM.sub("", " ".join(re.sub(r"[^\w\s]", " ", name).split()))


def contact_instead_of(pipeline: Pipeline, person: str, now: str) -> str | None:
    """The colleague we already talk with, or None when this person may be the contact."""
    me = pipeline.person(person)
    if me is None or not company_of(me):
        return None
    threads = {p.id: pipeline.thread(p.id) for p in pipeline.people() if company_of(p) == company_of(me)}
    wrote = {id: max(datetime.fromisoformat(m.at) for m in thread if m.direction == "in")
             for id, thread in threads.items() if any(m.direction == "in" for m in thread)}  # fmt: skip
    if wrote:
        contact = max(wrote, key=wrote.get)
    else:
        silent = {id for id, t in threads.items() if gave_up(t) and working_days(t[-1].at, now) >= ANSWER_DAYS}
        open_talks = {id: datetime.fromisoformat(t[0].at) for id, t in threads.items() if t and id not in silent}
        contact = min(open_talks, key=open_talks.get, default=me.id)
    return contact if contact != me.id else None


def one_per_company(pipeline: Pipeline, people: list[str]) -> list[str]:
    """Keep the first person of each company, in the order given. Someone who waits for our answer always stays."""
    known, seen, kept = {p.id: p for p in pipeline.people()}, set(), []
    for id in people:
        company, thread = company_of(known[id]), pipeline.thread(id)
        waits_for_us = bool(thread) and thread[-1].direction == "in"
        if waits_for_us or not company or company not in seen:
            kept.append(id)
            seen.add(company)
    return kept


def company_problem(pipeline: Pipeline, action: Action, now: str) -> str | None:
    """What the gate asks before every action. Returns why R9 forbids it, or None."""
    me = pipeline.person(action.person or "")
    if me is None:
        return None
    if action.kind is Kind.ORDER_PILOT and company_of(me):
        for p in pipeline.people():
            if p.id != me.id and company_of(p) == company_of(me) and p.stage == "pilot_ordered":
                return f"{p.name} from the same company already ordered a pilot"
    if action.kind in CONTACTS_PERSON:
        they_wrote = any(m.direction == "in" for m in pipeline.thread(me.id))
        if action.kind in UNASKED or not they_wrote:
            contact = contact_instead_of(pipeline, person_key(me.id), now)
            if contact:
                return f"we already talk with {contact} at the same company"
    return None
