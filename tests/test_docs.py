"""The pages a person reads say the same as the records the agents read."""

import re
from pathlib import Path

from operator_agent.registry import MUST_WAIT, Tier, load_registry

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = load_registry(ROOT / "registry")


def page(name):
    return " ".join((ROOT / name).read_text(encoding="utf-8").split())


def test_the_offer_page_matches_the_product_records():
    offer = page("OFFER.md")
    for product in REGISTRY.products.values():
        assert f"`{product.id}`" in offer and f"USD {product.price_usd:,}" in offer and product.delivers in offer
        assert all(limit in offer for limit in product.does_not_do)
        for claim in product.claims:
            fresh = claim.tested_on == product.version
            assert (claim.text in offer) is fresh and f"`{claim.id}`" in offer
            assert not fresh or claim.evidence in offer


def test_the_rules_page_matches_the_owners_record():
    rules = page("RULES.md")
    for rule in REGISTRY.owner.rules:
        assert f"| {rule.id} | {rule.text} |" in rules
        assert (f"{rule.id} | {rule.text} | Not enforced yet" in rules) is (rule.check == "not_built")


def test_the_context_page_matches_the_agents_records():
    text = page("CONTEXT.md")
    for agent in REGISTRY.agents.values():
        row = re.search(rf"\| {agent.id.title()} \| ([^|]+) \| ([\d,]+) \|", text)
        assert row and row[2] == f"{agent.max_input_tokens:,}"
        assert row[1].count(",") + 1 == len(agent.context)


def test_what_must_wait_is_said_to_wait():
    line = next(line for line in (ROOT / "AUTONOMY.md").read_text(encoding="utf-8").split("\n") if "**Wait for the owner**" in line)
    for kind in MUST_WAIT:
        assert REGISTRY.owner.tiers[kind] is Tier.WAIT
        assert kind.split("_")[-1] in line
