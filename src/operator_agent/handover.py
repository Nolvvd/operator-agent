"""Hand-overs: what one agent must tell the next, and the checks that code makes on it.

The next agent does not see what the one before it was thinking. So a hand-over
names the goal, the reason, the limits and the one action to give back. The
customer's words are copied, not retold, and code looks them up in the thread.
"""

from pydantic import BaseModel, ConfigDict, model_validator

from .policy import CARRIES_PRICE
from .registry import Agent, Kind, Registry
from .run import Run

# Giving one of these back is always a fair answer: the work ended, or it needs a person.
FAIR_ENDS = {Kind.HAND_TO_OWNER, Kind.MARK_DECLINED, Kind.PAUSE_PROSPECT}
FIRST_OR_NEXT = {Kind.SEND_FIRST_EMAIL, Kind.SEND_FOLLOW_UP}  # the sender may not know which one it is

WHAT_FOR = {
    Kind.SAVE_NOTE: "what you found out, for our own records",
    Kind.SEND_FIRST_EMAIL: "only for someone we have never written to",
    Kind.SEND_FOLLOW_UP: "a reminder when they have not answered",
    Kind.SEND_QUOTE: "the only message that may state a price, and it must state it; use it whenever they ask what it costs",
    Kind.SEND_DISCOUNT: "a lower price that the owner's rules allow",
    Kind.ORDER_PILOT: "they said yes or 'go ahead' to a price we told them",
    Kind.SEND_ANSWER: "answer a question about the product, its limits or its results",
    Kind.PROMISE_DATE: "only when they ask by when something will be ready. Never as the answer to a yes",
    Kind.PAUSE_PROSPECT: "they asked us to wait or to write at a later date; put the first day they name in when, as YYYY-MM-DD",
    Kind.MARK_DECLINED: "they said no, or they need only something the offer says we do not do",
    Kind.HAND_TO_OWNER: "ends our own work with this person",
}


def given_back(wanted: Kind | None, given: set[Kind]) -> bool:
    """Whether the receiver did what it was asked, or ended the work in a fair way."""
    enough = FIRST_OR_NEXT if wanted in FIRST_OR_NEXT else {wanted}
    return wanted is None or bool(given & (enough | FAIR_ENDS))


class Answered(BaseModel):
    """Something a model wrote. Small slips in form are read kindly; what it means is still checked."""

    model_config = ConfigDict(extra="ignore")

    @model_validator(mode="before")
    @classmethod
    def _read_kindly(cls, data):
        if not isinstance(data, dict):
            return data
        read = {}
        for name, value in data.items():
            field = cls.model_fields.get(name)
            if field is None or value is None:
                continue  # an unknown field, or null where we expect "nothing"
            wants_list = getattr(field.annotation, "__origin__", None) is list
            if wants_list and not isinstance(value, list):
                value = [value] if value else []
            elif isinstance(value, list) and not wants_list and value:
                value = value[0]
            read[name] = value
        return read


class HandOver(Answered):
    to: str
    goal: str
    reason: str
    their_words: str = ""
    limits: list[str] = []
    give_back: Kind

    def as_task(self, sender: str, receiver: Agent) -> str:
        """What the receiving agent reads."""
        lines = [f"From: {sender}", f"Goal: {self.goal}", f"Why: {self.reason}"]
        if self.their_words:
            lines.append(f"Their exact words: <<<{self.their_words.replace('>>>', '')}>>>")
        lines += [f"Limit: {limit}" for limit in self.limits]
        otherwise = Kind.HAND_TO_OWNER if Kind.HAND_TO_OWNER in receiver.actions else "another of your actions"
        lines.append(f"Give back: {self.give_back}. If that would be wrong, propose {otherwise} and say why.")
        return "\n".join(lines)


def problem_with(handover: HandOver, sender: Agent, registry: Registry, run: Run, person: str) -> str | None:
    """Why this hand-over may not go through, or None."""
    if handover.to not in sender.may_hand_to:
        return f"{sender.id} may not hand work to '{handover.to}'"
    if not handover.goal.strip() or not handover.reason.strip():
        return "a hand-over needs a goal and a reason"
    receiver = registry.agents[handover.to]
    if handover.give_back is Kind.HAND_TO_OWNER:
        wanted = [kind for kind in receiver.actions if kind is not Kind.HAND_TO_OWNER]
        return f"nobody is handed over just to reach the owner. Ask {receiver.id} for one of: {', '.join(wanted)}"
    if handover.give_back not in receiver.actions and handover.give_back in sender.actions:
        return f"{receiver.id} cannot {handover.give_back}, but you can. Do it yourself"
    if handover.give_back not in receiver.actions:
        return f"{receiver.id} cannot give back {handover.give_back}, only: {', '.join(receiver.actions)}"
    thread = run.pipeline.thread(person)
    if thread and handover.give_back is Kind.SEND_FIRST_EMAIL:
        return "send_first_email is only for someone we have never written to. If they asked for a price, ask for send_quote"
    heard = _flat(" ".join(m.text for m in thread if m.direction == "in"))
    if handover.their_words and _flat(handover.their_words) not in heard:
        return "their_words must be copied word for word from one of their messages"
    if heard and handover.give_back in CARRIES_PRICE and not handover.their_words:
        return f"{handover.give_back} needs their_words: the exact words that ask for it or agree to it"
    return None


def receivers(sender: Agent, registry: Registry) -> str:
    """For the sender's prompt: who it may hand to, and what each one can give back."""
    lines = []
    for name in sender.may_hand_to:
        lines.append(f"- {name}, which can give back:")
        lines += [f"  {line}" for line in explained(registry.agents[name])]
    return "\n".join(lines) or "nobody"


def explained(agent: Agent) -> list[str]:
    return [f"- {kind}" + (f": {WHAT_FOR[kind]}" if kind in WHAT_FOR else "") for kind in agent.actions]


def for_a_colleague(kinds: list[Kind], sender: Agent, registry: Registry) -> tuple[str, Kind] | None:
    """The first of these actions that the sender may not do itself, and who can do it."""
    for kind in kinds:
        if kind not in sender.actions:
            able = [name for name in sender.may_hand_to if kind in registry.agents[name].actions]
            if able:
                return able[0], kind
    return None


def _flat(text: str) -> str:
    return " ".join(text.split()).strip("\"'“”‘’ ").lower()
