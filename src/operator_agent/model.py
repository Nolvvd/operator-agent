"""The model client: any OpenAI-compatible address, with a spend cap held in code.

The paid key is shared with the Week 2 harness, so our own records cannot show what it has spent.
The cap is checked against what OpenRouter reports for the key this week (from Monday 00:00 UTC).
"""

import json
import os
import re
import sqlite3
import time
from collections.abc import Callable
from typing import NamedTuple

import httpx

from .world import NotYet

SCHEMA = """
CREATE TABLE IF NOT EXISTS model_calls (
    n INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT, agent TEXT, model TEXT NOT NULL,
    input_tokens INTEGER, output_tokens INTEGER, cost_usd REAL, seconds REAL, error TEXT
);
"""


# Counted for a paid call that did not say what it cost, so the cap errs on the safe side.
UNKNOWN_COST_USD = 0.01

CAP_USD = 3.0  # a week, for everything on the key together, Week 2 included
KEY_URL = "https://openrouter.ai/api/v1/key"
KEY_CHECK_S = 60  # how long one answer about the key's spending is trusted


class ModelUnavailable(NotYet):
    """No model gave a usable answer."""


class Route(NamedTuple):
    url: str
    key: str
    model: str
    paid: bool


def routes_from_env(tier: str) -> list[Route]:
    """Paid first for text a prospect reads, free first for everything else."""
    env = os.environ
    paid = free = None
    if env.get("OPENROUTER_API_KEY"):
        model = env.get("OPENROUTER_MODEL", "openai/gpt-4.1-mini")
        paid = Route("https://openrouter.ai/api/v1/chat/completions", env["OPENROUTER_API_KEY"], model, True)
    if env.get("GEMINI_API_KEY"):
        model = env.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
        url = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
        free = Route(url, env["GEMINI_API_KEY"], model, False)
    order = (paid, free) if tier == "writer" else (free, paid)
    return [route for route in order if route]


class KeySpend(NamedTuple):
    used_usd: float  # this week, by everything that uses this key
    left_usd: float | None  # under the key's own limit at OpenRouter; None if it has no limit


async def key_spend(http: httpx.AsyncClient, key: str) -> KeySpend:
    response = await http.get(KEY_URL, headers={"Authorization": f"Bearer {key}"})
    response.raise_for_status()
    data = response.json()["data"]
    return KeySpend(float(data["usage_weekly"]), data.get("limit_remaining"))


class Model:
    """Every call is recorded. Paid routes are skipped once the key's week reaches the cap, or if it is unknown."""

    def __init__(
        self,
        db: sqlite3.Connection,
        *,
        cap_usd: float = CAP_USD,
        routes: Callable[[str], list[Route]] = routes_from_env,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._db = db
        self._db.executescript(SCHEMA)
        self._cap_usd = cap_usd
        self._routes = routes
        self._http = httpx.AsyncClient(timeout=20, transport=transport)
        self._key_left = 0.0  # what the shared key had left when we last looked
        self._key_checked: float | None = None
        self._spent_then = 0.0

    def spent_usd(self) -> float:
        return self._db.execute("SELECT COALESCE(SUM(cost_usd), 0) FROM model_calls").fetchone()[0]

    async def _money_left(self, key: str) -> float:
        now = time.monotonic()
        if self._key_checked is None or now - self._key_checked > KEY_CHECK_S:
            spend = await key_spend(self._http, key)
            left = self._cap_usd - spend.used_usd
            self._key_left = left if spend.left_usd is None else min(left, spend.left_usd)
            self._key_checked, self._spent_then = now, self.spent_usd()
        return self._key_left - (self.spent_usd() - self._spent_then)

    async def ask(self, system: str, user: str, *, tier: str, run_id: str, agent: str) -> dict:
        """Return the model's answer as a JSON object."""
        problems = []
        for route in self._routes(tier):
            for _ in range(2):
                try:
                    if route.paid and await self._money_left(route.key) <= 0:
                        problems.append(f"{route.model}: the shared key's spend cap of ${self._cap_usd} is reached")
                        break
                    return await self._call(route, system, user, run_id, agent)
                except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as error:
                    problems.append(f"{route.model}: {type(error).__name__} {error}"[:200])
        raise ModelUnavailable("; ".join(problems) or "no model key in .env")

    async def _call(self, route: Route, system: str, user: str, run_id: str, agent: str) -> dict:
        body = {
            "model": route.model,
            "temperature": 0,
            "max_tokens": 1500,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if route.paid:
            body["usage"] = {"include": True}  # OpenRouter then reports what the call cost
        started, usage, error = time.monotonic(), {}, None
        try:
            response = await self._http.post(route.url, json=body, headers={"Authorization": f"Bearer {route.key}"})
            response.raise_for_status()
            data = response.json()
            usage = data.get("usage") or {}
            text = data["choices"][0]["message"]["content"]
            return json.loads(re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE))
        except Exception as problem:
            error = f"{type(problem).__name__}: {problem}"[:200]
            raise
        finally:
            self._db.execute(
                "INSERT INTO model_calls (run_id, agent, model, input_tokens, output_tokens, cost_usd, seconds, error)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    run_id, agent, route.model, usage.get("prompt_tokens"), usage.get("completion_tokens"),
                    usage.get("cost", UNKNOWN_COST_USD) if route.paid else 0.0, round(time.monotonic() - started, 2), error,
                ),
            )  # fmt: skip

    async def close(self) -> None:
        await self._http.aclose()
