"""Intake: turns the owner's brief, and later changes, into owner and product records.

A model reads the text, but it cannot invent: each price, rule and claim must
come with the owner's exact words, and code checks that those words are there.
"""

import re

from pydantic import BaseModel, ConfigDict, ValidationError

from .model import Model
from .registry import Claim, Kind, Product, Registry, Rule, Tier
from .run import Run
from .world import NotYet


class _Read(BaseModel):
    model_config = ConfigDict(extra="ignore")


class ReadRule(_Read):
    text: str
    quote: str


class ReadClaim(_Read):
    text: str
    quote: str
    evidence: str = "owner's brief"


class ReadProduct(_Read):
    id: str
    name: str
    delivers: str
    price_usd: int
    price_quote: str
    does_not_do: list[str] = []
    claims: list[ReadClaim] = []


class ReadLimit(_Read):
    kind: str
    quote: str


class ReadBrief(_Read):
    business: str = ""
    owner_name: str = ""
    products: list[ReadProduct] = []
    rules: list[ReadRule] = []
    ask_first: list[ReadLimit] = []


class ReadPrice(_Read):
    product: str
    price_usd: int
    quote: str


class ReadChange(_Read):
    prices: list[ReadPrice] = []
    rules: list[ReadRule] = []
    ask_first: list[ReadLimit] = []


class CannotRead(NotYet):
    """The owner's words could not be turned into records safely."""


_COPY_RULE = f"""ask_first lists only actions the owner says must wait for their approval. Its kinds are:
{", ".join(kind for kind in Kind)}.
Every quote must be copied word for word from the text. Leave out anything the text does not say."""

BRIEF_PROMPT = f"""You turn a business owner's brief into records. Answer with one JSON object:
{{"business": "", "owner_name": "", "products": [{{"id": "short-slug", "name": "", "delivers": "", "price_usd": 0,
"price_quote": "", "does_not_do": [""], "claims": [{{"text": "", "quote": "", "evidence": "file or source named"}}]}}],
"rules": [{{"text": "", "quote": ""}}], "ask_first": [{{"kind": "", "quote": ""}}]}}
{_COPY_RULE}"""

CHANGE_PROMPT = f"""A business owner changed something. Turn it into records. Answer with one JSON object:
{{"prices": [{{"product": "id from the list", "price_usd": 0, "quote": ""}}], "rules": [{{"text": "", "quote": ""}}],
"ask_first": [{{"kind": "", "quote": ""}}]}}
{_COPY_RULE}"""


async def read_brief(model: Model, run: Run, base: Registry, brief: str) -> Registry:
    """Build this run's owner and product records from the brief."""
    answer = await _ask(model, run, BRIEF_PROMPT, brief, ReadBrief)
    products = {}
    for read in answer.products:
        if not _says_price(brief, read.price_quote, read.price_usd):
            continue
        claims = [
            Claim(id=f"c{n}", text=claim.text, evidence=claim.evidence or "owner's brief", tested_on="1")
            for n, claim in enumerate(answer_claims(read, brief), start=1)
        ]
        product_id = re.sub(r"[^a-z0-9]+", "-", read.id.lower()).strip("-") or "product"  # it becomes a file name
        products[product_id] = Product(
            id=product_id, name=read.name, owner=base.owner.id, status="live", version="1", price_usd=read.price_usd,
            delivers=read.delivers, delivery_channel="world", does_not_do=read.does_not_do, claims=claims, known_gaps=[],
        )  # fmt: skip
    if not products:
        raise CannotRead("no product with a price could be read from the brief")
    owner = base.owner.model_copy(
        update={
            "name": answer.owner_name or base.owner.name,
            "business": answer.business or base.owner.business,
            "tiers": _tighter(base.owner.tiers, answer.ask_first, brief),
            "rules": [*base.owner.rules, *_new_rules(answer.rules, brief, start=1)],
        }
    )
    return Registry(owner=owner, products=products, agents=base.agents)


def answer_claims(product: ReadProduct, brief: str) -> list[ReadClaim]:
    return [claim for claim in product.claims if _says(brief, claim.quote)]


async def read_change(model: Model, run: Run, registry: Registry, text: str) -> Registry:
    """Apply an owner's change. The new versions make every approval given before it void."""
    listing = "\n".join(f"{p.id}: {p.name}, price {p.price_usd}" for p in registry.products.values())
    answer = await _ask(model, run, CHANGE_PROMPT, f"Products now:\n{listing}\n\nThe owner says:\n{text}", ReadChange)
    products = dict(registry.products)
    for change in answer.prices:
        if change.product not in products or not _says_price(text, change.quote, change.price_usd):
            raise CannotRead(f"the new price {change.price_usd} for '{change.product}' is not in the owner's words")
        products[change.product] = products[change.product].model_copy(update={"price_usd": change.price_usd})
    already = sum(rule.id.startswith("B") for rule in registry.owner.rules)
    rules = _new_rules(answer.rules, text, start=already + 1)
    tiers = _tighter(registry.owner.tiers, answer.ask_first, text)
    if not answer.prices and not rules and tiers == registry.owner.tiers:  # keep the owner's own words rather than lose them
        rules = [Rule(id=f"B{already + 1}", scope="business", check="not_built", text=text[:500])]
    owner = registry.owner.model_copy(
        update={"version": registry.owner.version + 1, "tiers": tiers, "rules": [*registry.owner.rules, *rules]}
    )
    return Registry(owner=owner, products=products, agents=registry.agents)


def _tighter(tiers: dict[Kind, Tier], limits: list[ReadLimit], text: str) -> dict[Kind, Tier]:
    """Reading a text can add an approval. It can never take one away."""
    asked = {limit.kind for limit in limits if _says(text, limit.quote)}
    return {kind: Tier.WAIT if kind in asked and tier is not Tier.NEVER else tier for kind, tier in tiers.items()}


def _new_rules(rules: list[ReadRule], text: str, start: int) -> list[Rule]:
    kept = [rule for rule in rules if _says(text, rule.quote)]
    return [Rule(id=f"B{n}", scope="business", check="not_built", text=r.text) for n, r in enumerate(kept, start=start)]


async def _ask(model: Model, run: Run, prompt: str, text: str, shape: type[_Read]):
    answer = await model.ask(prompt, text, tier="writer", run_id=run.envelope["run_id"], agent="intake")
    try:
        return shape.model_validate(answer)
    except ValidationError as error:
        raise CannotRead(str(error)[:300]) from error


def _flat(text: str) -> str:
    return " ".join(text.split()).lower()


def _says(text: str, quote: str) -> bool:
    return bool(quote.strip()) and _flat(quote) in _flat(text)


def _says_price(text: str, quote: str, price: int) -> bool:
    numbers = {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", quote)}
    return _says(text, quote) and price in numbers
