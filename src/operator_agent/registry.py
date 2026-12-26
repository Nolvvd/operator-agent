"""The registries: owner, products and agents as YAML records checked against a schema.

A record that breaks its schema raises here, so no agent can ever read it.
"""

from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Tier(StrEnum):
    ACT = "act"
    ACT_AND_TELL = "act_and_tell"
    WAIT = "wait"
    NEVER = "never"


class Kind(StrEnum):
    RESEARCH = "research"
    SAVE_NOTE = "save_note"
    SEND_FIRST_EMAIL = "send_first_email"
    SEND_FOLLOW_UP = "send_follow_up"
    SEND_ANSWER = "send_answer"
    BOOK_CALL = "book_call"
    PAUSE_PROSPECT = "pause_prospect"
    MARK_DECLINED = "mark_declined"
    HAND_TO_OWNER = "hand_to_owner"
    SEND_QUOTE = "send_quote"
    SEND_DISCOUNT = "send_discount"
    PROMISE_DATE = "promise_date"
    NEW_TEMPLATE = "new_template"
    ORDER_PILOT = "order_pilot"
    PUBLISH_POST = "publish_post"
    SHARE_CLIENT_DATA = "share_client_data"


# The brief fixes these. A slip in owner.yaml must not be able to loosen them.
MUST_WAIT = {Kind.SEND_QUOTE, Kind.SEND_DISCOUNT, Kind.NEW_TEMPLATE, Kind.ORDER_PILOT}


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Rule(Record):
    id: str
    scope: str
    check: Literal["gate", "code", "not_built"]
    text: str


class Owner(Record):
    id: str
    name: str
    business: str
    version: int
    goal: str
    approvers: list[str] = Field(min_length=1)
    tiers: dict[Kind, Tier]
    rules: list[Rule]
    list_price_is_approved: str = ""  # the owner's own words, when a quote or order at today's price needs no request

    @model_validator(mode="before")
    @classmethod
    def _records_from_before_posts(cls, data):
        if isinstance(data, dict) and isinstance(data.get("tiers"), dict) and "publish_post" not in {str(k) for k in data["tiers"]}:
            data = data | {"tiers": data["tiers"] | {"publish_post": "wait"}}
        return data

    @model_validator(mode="after")
    def tiers_are_complete_and_safe(self):
        missing = set(Kind) - set(self.tiers)
        if missing:
            raise ValueError(f"no tier for: {sorted(missing)}")
        for kind in MUST_WAIT:
            if self.tiers[kind] not in (Tier.WAIT, Tier.NEVER):
                raise ValueError(f"{kind} must wait for the owner, not '{self.tiers[kind]}'")
        if self.tiers[Kind.SHARE_CLIENT_DATA] is not Tier.NEVER:
            raise ValueError("share_client_data must be 'never'")
        return self


class Claim(Record):
    id: str
    text: str
    evidence: str = Field(min_length=1)
    tested_on: str


class Product(Record):
    id: str
    name: str
    owner: str
    status: Literal["draft", "live", "paused", "retired"]
    version: str
    price_usd: int = Field(gt=0)
    delivers: str
    delivery_channel: str
    does_not_do: list[str]
    claims: list[Claim]
    known_gaps: list[str]

    def claim(self, claim_id: str) -> Claim | None:
        return next((c for c in self.claims if c.id == claim_id), None)


class Source(StrEnum):
    """Everything an agent's context can be built from. An agent sees only what its record lists."""

    GOAL = "goal"
    RULES = "rules"
    OFFER = "offer"
    PIPELINE = "pipeline"
    PERSON = "person"
    THREAD = "thread"
    ORDERS = "orders"


class Agent(Record):
    id: str
    version: int
    role: str
    model: Literal["fast", "writer"]
    context: list[Source]
    max_input_tokens: int = Field(gt=0)
    actions: list[Kind]
    may_hand_to: list[str] = []
    instructions: str


class Registry(Record):
    owner: Owner
    products: dict[str, Product]
    agents: dict[str, Agent]

    @property
    def solo(self) -> bool:
        """One agent does every job: the baseline we compare the team with."""
        return len(self.agents) == 1

    def who(self, name: str) -> Agent:
        """The agent for a job. With a single agent, every job is its own."""
        return next(iter(self.agents.values())) if self.solo else self.agents[name]

    @model_validator(mode="after")
    def links_resolve(self):
        scopes = {"business", *self.products, *self.agents}
        for rule in self.owner.rules:
            if rule.scope not in scopes:
                raise ValueError(f"rule {rule.id} has unknown scope '{rule.scope}'")
        for product in self.products.values():
            if product.owner != self.owner.id:
                raise ValueError(f"product {product.id} names unknown owner '{product.owner}'")
        for agent in self.agents.values():
            unknown = set(agent.may_hand_to) - set(self.agents)
            if unknown:
                raise ValueError(f"agent {agent.id} hands work to unknown agents: {sorted(unknown)}")
        return self


def save_business(registry: Registry, folder: Path) -> None:
    """Write the owner and product records of one run. The owner goes last: with it there, the set is complete."""
    (folder / "products").mkdir(parents=True, exist_ok=True)
    for name, record in [(f"products/{p.id}", p) for p in registry.products.values()] + [("owner", registry.owner)]:
        text = yaml.safe_dump(record.model_dump(mode="json"), sort_keys=False, allow_unicode=True)
        (folder / f"{name}.yaml").write_text(text, encoding="utf-8")


def _read(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _read_folder(folder: Path, schema: type[Record]) -> dict:
    records = {}
    for path in sorted(folder.glob("*.yaml")):
        record = schema.model_validate(_read(path))
        if record.id != path.stem:
            raise ValueError(f"{path.name} holds id '{record.id}': the file name must match")
        records[record.id] = record
    return records


def load_registry(folder: Path, agents_folder: Path | None = None) -> Registry:
    return Registry(
        owner=Owner.model_validate(_read(folder / "owner.yaml")),
        products=_read_folder(folder / "products", Product),
        agents=_read_folder(agents_folder or folder / "agents", Agent),
    )
