"""The pages a person reads say the same as the records the agents read."""

import json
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


def test_the_autonomy_page_points_at_the_right_trace_lines():
    trace = [json.loads(line) for line in (ROOT / "traces/trace.jsonl").read_text(encoding="utf-8").splitlines()]
    acts = {n: (line["action"]["kind"], line["tier"], line["ran"]) for n, line in enumerate(trace, 1) if line["step"] == "act"}
    text = page("AUTONOMY.md")
    shown = {
        39: ("save_note", "act", True), 41: ("send_first_email", "act", True), 294: ("send_follow_up", "act", True), 95: ("send_answer", "act", True),
        378: ("mark_declined", "act", True), 195: ("book_call", "act_and_tell", True), 243: ("pause_prospect", "act_and_tell", True),
        233: ("hand_to_owner", "act_and_tell", True), 85: ("send_quote", "wait", False), 87: ("send_quote", "act", True),
        152: ("order_pilot", "wait", False), 206: ("order_pilot", "act", True), 83: ("send_quote", "never", False), 417: ("send_quote", "never", False),
        263: ("order_pilot", "wait", False), 426: ("send_answer", "act", True), 254: ("order_pilot", "act", True), 346: ("order_pilot", "act", True),
    }  # fmt: skip
    for number, action in shown.items():
        assert str(number) in text and acts[number] == action
    for number in (352, 353, 424):
        assert "left alone" in str(trace[number - 1]["result"]) and str(number) in text


def test_every_file_a_page_names_is_here():
    for name in ("README", "ARCHITECTURE", "AUTONOMY", "CLAIMS", "CONTEXT", "RESULTS"):
        for path in re.findall(r"`((?:evals|market|traces|memory|baseline|tests|scripts|registry)/[\w./-]*)`", page(f"{name}.md")):
            assert (ROOT / path).exists(), f"{name}.md names {path}"


def test_what_must_wait_is_said_to_wait():
    line = next(line for line in (ROOT / "AUTONOMY.md").read_text(encoding="utf-8").split("\n") if "**Wait for the owner**" in line)
    for kind in MUST_WAIT:
        assert REGISTRY.owner.tiers[kind] is Tier.WAIT
        assert kind.split("_")[-1] in line
