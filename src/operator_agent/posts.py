"""One public post per run, written by code from the owner's evidence list. No model writes to a crowd.

Only a market whose owner allows posts, and that has a page of ours to post on, ever gets one.
"""

import re

from .policy import Action
from .registry import Kind, Product, Registry

KEY = "post:1"  # one key for the whole run, so a restart or a repeated event cannot post again
ALLOWS_POSTS = re.compile(r"\bmedia posts?\b|\bLinkedIn(?:/\w+)? posts?\b", re.IGNORECASE)
FORBIDS = re.compile(r"\b(?:no|never|not)\b[^.;]{0,30}\bposts?\b|\bposts?\b[^.;]{0,40}\b(?:approv\w*|not allowed|forbidden)", re.IGNORECASE)
# What another customer reached, or a security report, is easy to misread without its small print.
NEEDS_MORE_WORDS = re.compile(r"\bcase study\b|\bbenchmark\b|\bSOC\b|\bISO\b|\d+(?:\.\d+)?\s?%", re.IGNORECASE)
MOST_POINTS = 3


def allowed_by(rules: list[str]) -> bool:
    """The owner's own rules speak of posts and none of them forbids one or asks to see it first."""
    return any(ALLOWS_POSTS.search(rule) for rule in rules) and not any(FORBIDS.search(rule) for rule in rules)


def write_post(registry: Registry) -> Action | None:
    """The first live product with evidence we can state in full, in the evidence list's own words."""
    for product in registry.products.values():
        if product.status == "live" and (claims := _plain_claims(product)):
            points = "\n".join(f"- {claim.text}" for claim in claims)
            body = (
                f"How do you know a code change is safe before it reaches your customers?\n\n"
                f"{product.name} by {registry.owner.business} gives every change the same treatment:\n\n{points}\n\n"
                f"We keep evidence on file for each of these lines, and we will tell you plainly what we do not offer.\n\n"
                f"Which step do you still do by hand before a release? Tell us in a comment or a message."
            )
            return Action(
                key=KEY, agent="lead", kind=Kind.PUBLISH_POST, product=product.id, claims=tuple(c.id for c in claims),
                subject=product.name, body=body, note=f"One public post about {product.name}, from the evidence list",
            )  # fmt: skip
    return None


def _plain_claims(product: Product) -> list:
    return [c for c in product.claims if c.tested_on == product.version and not NEEDS_MORE_WORDS.search(c.text)][:MOST_POINTS]
