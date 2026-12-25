"""The context architecture: builds what one agent sees for one task, from its record's recipe.

Facts come from one place each: prices and claims from the product record, rules
from the owner record, what a person said from memory and the thread. Nothing is
copied between agents.
"""

from collections import Counter
from typing import NamedTuple

from .registry import Agent, Registry, Source
from .run import Run

CHARS_PER_TOKEN = 4  # a rough English average, used only for the size limit


class Section(NamedTuple):
    source: str
    text: str
    left_out: int  # how many older messages, or people, did not fit


class TooBig(RuntimeError):
    """The facts that may not be cut are larger than the agent's limit."""


def build_context(agent: Agent, run: Run, registry: Registry, person: str | None, first: list[str] = ()) -> list[Section]:
    """Every source goes in whole, except two. The thread gives up its oldest messages first, and the pipeline
    gives up the people who need nothing now. `first` names the people who do, best chance first.

    What an old message committed us to is not lost with it: promises and facts live in memory (PERSON).
    """
    sections = [
        Section(source, _WRITERS[source](run, registry, person), 0)
        for source in agent.context
        if source not in (Source.THREAD, Source.PIPELINE)
    ]
    room = agent.max_input_tokens * CHARS_PER_TOKEN - sum(len(s.text) for s in sections) - len(agent.instructions)
    if room < 0:
        raise TooBig(f"{agent.id} needs {-room} characters more than its limit")
    if Source.THREAD in agent.context and person:
        sections.append(_thread(run, person, room))
    if Source.PIPELINE in agent.context:
        sections.append(_pipeline(run, first, room))
    return [section for section in sections if section.text]


def _thread(run: Run, person: str, room: int) -> Section:
    lines, messages = [], run.pipeline.thread(person)
    for message in reversed(messages):
        who = "THEY WROTE" if message.direction == "in" else "WE WROTE"
        line = f"[{message.at}] {who}:\n<<<\n{message.text.replace('>>>', '')}\n>>>"
        if len(line) > room and lines:
            break
        lines.append(line[-room:])
        room -= len(line)
        if room <= 0:
            break
    return Section(Source.THREAD, "\n".join(reversed(lines)), len(messages) - len(lines))


def _goal(run: Run, registry: Registry, person: str | None) -> str:
    lines = [f"{e.topic}: {e.text}" for e in run.memory.recall("business", "owner") if e.topic != "brief"]
    stages = Counter(p.stage for p in run.pipeline.people())
    return "\n".join([*(lines or [registry.owner.goal]), f"so far: {dict(stages)}"])


def _rules(run: Run, registry: Registry, person: str | None) -> str:
    lines = [f"{rule.id}: {rule.text}" for rule in registry.owner.rules]
    if told := run.memory.recall("business", "team"):
        lines += ["What the owner's team told us:", *(f"- {entry.topic} -> {entry.text}" for entry in told)]
    lines += [f"{entry.topic}: {entry.text}" for entry in run.memory.recall("business", "calendar")]
    return "\n".join(lines)


def _offer(run: Run, registry: Registry, person: str | None) -> str:
    parts = []
    for product in registry.products.values():
        if product.status != "live":
            continue
        claims = [f'  result you may tell: {c.text} (for the "claims" field only: {c.id})' for c in product.claims if c.tested_on == product.version]
        parts.append(
            "\n".join([
                f"product {product.id}: {product.name}. {product.delivers}",
                f"  exact price: {product.price_usd}",
                f"  does not do: {'; '.join(product.does_not_do) or 'nothing listed'}",
                f"  known gaps: {'; '.join(product.known_gaps) or 'nothing listed'}",
                *(claims or ["  no results to tell about this product yet"]),
            ])
        )
    return "\n".join(parts)


def _pipeline(run: Run, first: list[str], room: int) -> Section:
    lines, place = [], {id: n for n, id in enumerate(first)}
    people = sorted(run.pipeline.people(), key=lambda p: place.get(p.id, len(place)))
    for p in people:
        thread = run.pipeline.thread(p.id)
        last = f"last message {thread[-1].direction} at {thread[-1].at}" if thread else "no messages yet"
        details = ", ".join(f"{k}={v}" for k, v in p.details.items() if isinstance(v, str | int | float))[:200]
        line = f"{p.id}: stage={p.stage}; {last}; {details}"
        room -= len(line) + 1
        if room < 0:
            break
        lines.append(line)
    return Section(Source.PIPELINE, "\n".join(lines), len(people) - len(lines))


def _person(run: Run, registry: Registry, person: str | None) -> str:
    if not person:
        return ""
    known = run.pipeline.person(person)
    lines = [f"id: {person}"]
    if known:
        lines += [f"stage: {known.stage}", *(f"{k}: {v}" for k, v in known.details.items())]
    lines += [f"{e.topic}: {e.text} (from {e.source}, {e.at})" for e in run.memory.recall("prospect", person)]
    return "\n".join(lines)


def _orders(run: Run, registry: Registry, person: str | None) -> str:
    return "\n".join(f"{e.topic}: {e.text} ({e.at})" for e in run.memory.recall("work", person or ""))


_WRITERS = {
    Source.GOAL: _goal,
    Source.RULES: _rules,
    Source.OFFER: _offer,
    Source.PERSON: _person,
    Source.ORDERS: _orders,
}
