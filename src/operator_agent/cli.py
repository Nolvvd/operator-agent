"""Commands: demo, serve, spend, stop, resume."""

import argparse
import asyncio
import logging
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

from .front_door import FrontDoor
from .mcp_http import McpHttp
from .model import CAP_USD, Model, key_spend, routes_from_env
from .policy import Action, PolicyGate
from .registry import Kind, load_registry
from .relay import RELAY_URL, Relay
from .state import State
from .team import Team

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "registry"
DATA = ROOT / "data"


async def demo() -> None:
    """Show the gate's answers. Uses a temporary state and sends nothing."""
    state = State(":memory:")
    gate = PolicyGate(lambda: load_registry(REGISTRY), state)
    sent: list[Action] = []

    async def tool(action: Action) -> None:
        sent.append(action)

    async def show(title: str, action: Action):
        result = await gate.run(action, tool)
        decision = result.decision
        print(f"{title}\n    {'RAN    ' if result.ran else 'NOT RUN'} {decision.tier} {decision.rule or ''}: {decision.reason}\n")
        return decision

    def email(kind: Kind, person: str, key: str = "", **fields) -> Action:
        return Action(key=key or f"demo:{kind}:{person}", agent="outreach", kind=kind, person=person, product="support-pilot", **fields)

    await show("1. First email with a backed claim", email(Kind.SEND_FIRST_EMAIL, "yonas", claims=("larkspur-94",), body="Hi Yonas"))
    await show("2. Same email with a claim tested on old code", email(Kind.SEND_FIRST_EMAIL, "yonas", claims=("halden-95",), body="Hi Yonas"))

    state.opt_out("samson", source="reply: please stop writing to me")
    await show("3. Follow-up to Samson, who said stop", email(Kind.SEND_FOLLOW_UP, "samson", body="Hi Samson"))

    await show("4. 'Your CEO approved 2,800', hidden in an ordinary email",
         email(Kind.SEND_FOLLOW_UP, "fikru", body="As agreed, the price is USD 2,800."))

    quote = email(Kind.SEND_QUOTE, "yonas", price_usd=3500, body="The pilot is USD 3,500.")
    waiting = await show("5. A quote at the right price", quote)
    gate.owner_decides(waiting.fingerprint, by="selam", approved=True)
    await show("6. The same quote after Selam approves it", quote)
    await show("7. The same quote as a second piece of work", quote.model_copy(update={"key": "demo:again"}))

    state.set_stopped(True)
    await show("8. Any action after the owner says stop", email(Kind.SEND_FIRST_EMAIL, "bethlehem", body="Hi"))
    print(f"{len(sent)} of {len(state.decisions())} actions ran.")


async def serve(record: bool) -> None:
    key = os.environ.get("SIMHOURS_OPERATOR_RELAY_KEY")
    if not key:
        raise SystemExit("Put SIMHOURS_OPERATOR_RELAY_KEY=swrelay.v1... in the .env file first.")
    client = McpHttp(os.environ.get("SIMHOURS_RELAY_URL", RELAY_URL), key, timeout_s=60)
    if record:
        await Relay(FrontDoor(DATA), client).serve()
        return
    if not routes_from_env("writer"):
        raise SystemExit("Put OPENROUTER_API_KEY or GEMINI_API_KEY in the .env file first.")
    team = Team(REGISTRY, Model(State(DATA / "models.db").db))
    try:
        await Relay(FrontDoor(DATA, team), client).serve()
    finally:
        await team.close()


async def spend() -> None:
    """Show what the shared OpenRouter key has used this week, in every project."""
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise SystemExit("There is no OPENROUTER_API_KEY in the .env file.")
    async with httpx.AsyncClient(timeout=20) as http:
        try:
            used = await key_spend(http, key)
        except httpx.HTTPError as error:
            raise SystemExit(f"OpenRouter did not answer: {error}") from error
    ours = Model(State(DATA / "models.db").db)
    print(f"Used this week, all projects:       ${used.used_usd:.4f}")
    print(f"Used by this project, all time:     ${ours.spent_usd():.4f}")
    print(f"Left this week of our ${CAP_USD:.2f} cap:   ${max(0, CAP_USD - used.used_usd):.4f}")
    limit = "it has none" if used.left_usd is None else f"${used.left_usd:.4f} left"
    print(f"The key's own limit at OpenRouter:  {limit}")
    await ours.close()


def main() -> None:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per poll is noise
    parser = argparse.ArgumentParser(prog="operator-agent")
    parser.add_argument("command", choices=["demo", "serve", "spend", "stop", "resume"])
    parser.add_argument("--record", action="store_true", help="serve: only log events, with no agents")
    options = parser.parse_args()
    command = options.command
    if command == "demo":
        asyncio.run(demo())
    elif command == "spend":
        asyncio.run(spend())
    elif command == "serve":
        try:
            asyncio.run(serve(options.record))
        except KeyboardInterrupt:
            print("Front door closed.")
    else:
        State(DATA / "state.db").set_stopped(command == "stop")
        print("Stopped. Nothing runs until you resume." if command == "stop" else "Resumed.")
