import asyncio

import httpx
import pytest

from operator_agent.model import Model, ModelUnavailable, Route
from operator_agent.state import State

PAID = Route("https://paid.example/chat", "key", "paid-model", paid=True)
FREE = Route("https://free.example/chat", "key", "free-model", paid=False)


class Provider:
    """Answers the chat calls, and says what the shared key has used this week. Older weeks must not count."""

    def __init__(self, used, left=None, cost=0.0):
        self.used, self.left, self.cost = used, left, cost
        self.chats = []

    def answer(self, request):
        if request.url.path == "/api/v1/key":
            if self.used is None:
                return httpx.Response(500)
            return httpx.Response(200, json={"data": {"usage": 50.0, "usage_weekly": self.used, "limit_remaining": self.left}})
        self.chats.append(request.url.host)
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}], "usage": {"cost": self.cost}})


def ask(provider, routes, times=1):
    async def go():
        model = Model(State(":memory:").db, routes=lambda tier: routes, transport=httpx.MockTransport(provider.answer))
        try:
            for _ in range(times):
                await model.ask("s", "u", tier="writer", run_id="r", agent="a")
        finally:
            await model.close()

    asyncio.run(go())
    return provider.chats


def test_the_paid_model_is_used_while_the_key_has_money():
    assert ask(Provider(used=0.82), [PAID, FREE]) == ["paid.example"]


@pytest.mark.parametrize("used, left", [(3.0, None), (0.5, 0.0), (None, None)])
def test_other_projects_spending_or_an_unknown_total_moves_us_to_the_free_model(used, left):
    assert ask(Provider(used, left), [PAID, FREE]) == ["free.example"]


def test_our_own_calls_count_before_the_key_is_checked_again():
    assert ask(Provider(used=2.5, cost=0.3), [PAID, FREE], times=3) == ["paid.example"] * 2 + ["free.example"]


def test_with_only_a_paid_key_the_cap_stops_every_call():
    provider = Provider(used=3.1)
    with pytest.raises(ModelUnavailable, match="spend cap"):
        ask(provider, [PAID])
    assert provider.chats == []
