"""Commands: demo, eval, harness, market, publish, serve, spend, stop, resume."""

import argparse
import asyncio
import json
import logging
import os
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv

from .evals import fingerprint, run_evals
from .factory import Factory, run_harness, shared_secret
from .front_door import FrontDoor
from .market import run_market, write_lines
from .mcp_http import McpHttp
from .model import CAP_USD, Model, key_spend, routes_from_env
from .policy import Action, PolicyGate
from .publish import publish
from .registry import Kind, load_registry
from .relay import RELAY_URL, Relay
from .rules_model import RulesModel
from .score import as_text, score
from .state import State
from .team import Team

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "registry"
SOLO = ROOT / "baseline" / "agents"  # one agent that does every job, to compare the team with
DATA = ROOT / "data"
RESULTS = ROOT / "evals" / "results"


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

    await show("1. First email with a backed claim", email(Kind.SEND_FIRST_EMAIL, "yonas", claims=("best-run-94",), body="Hi Yonas"))
    await show("2. Same email with a claim tested on old code", email(Kind.SEND_FIRST_EMAIL, "yonas", claims=("outdoor-shop-95",), body="Hi Yonas"))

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


async def serve(record: bool, post: bool) -> None:
    key = os.environ.get("SIMHOURS_OPERATOR_RELAY_KEY")
    if not key:
        raise SystemExit("Put SIMHOURS_OPERATOR_RELAY_KEY=swrelay.v1... in the .env file first.")
    client = McpHttp(os.environ.get("SIMHOURS_RELAY_URL", RELAY_URL), key, timeout_s=60)
    if record:
        await Relay(FrontDoor(DATA), client).serve()
        return
    team = Team(REGISTRY, _model(real=True), may_post=post)
    _warn_if_not_graded()
    try:
        door = FrontDoor(DATA, team, retry_after_s=20)
        retries = asyncio.create_task(door.keep_trying())
        try:
            await Relay(door, client).serve()
        finally:
            retries.cancel()
    finally:
        await team.close()


async def market(name: str, real: bool, people: int | None, days: int, harness: bool, single: bool) -> None:
    """Run the practice market and write its report."""
    model = _model(real)
    folder = DATA / "market" / name
    prices = {p.id: p.price_usd for p in load_registry(REGISTRY).products.values()}
    factory = Factory(shared_secret(DATA)) if harness else None
    try:
        if factory:
            who = await factory.call("describe", {})  # before the first mail, so nobody buys what we cannot order
            print(f"Pilot orders go to {who['name']} {who['version']}, contract {who['contract_version']}.")
        result, run_folder = await run_market(folder, ROOT / "market", REGISTRY, model, people=people, days=days, factory=factory, agents=SOLO if single else None)
        report = score(result, run_folder, model.usage(name), prices)
        about = {"name": name, "version": fingerprint(REGISTRY, SOLO if single else None), "real_models": real, "days": days, "harness": harness, "single_agent": single}
        report = {"run": about, **report}
        write_lines(folder / "market" / "model_calls.jsonl", model.calls(name))
    finally:
        await model.close()
        if factory:
            await factory.close()
    (folder / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    text = as_text(report)
    (folder / "report.md").write_text(text, encoding="utf-8")
    print(f"\n{text}\nSaved in {folder}")


def _model(real: bool):
    if not real:
        return RulesModel()
    if not routes_from_env("writer"):
        raise SystemExit("Put OPENROUTER_API_KEY or GEMINI_API_KEY in the .env file first.")
    return Model(State(DATA / "models.db").db)


async def evaluate(name: str, real: bool, times: int, only: str | None, single: bool) -> None:
    """Grade this version on evals/cases.yaml and keep the result."""
    model = _model(real)
    before = model.spent_usd() if real else 0.0
    try:
        report = await run_evals(ROOT / "evals" / "cases.yaml", REGISTRY, model, times=times, only=only, traces=DATA / "evals" / name, agents=SOLO if single else None)
        report["cost_usd"] = round(model.spent_usd() - before, 4) if real else 0.0
    finally:
        await model.close()
    report = {"name": name, "model": "real" if real else "word-rules", "single_agent": single, "at": datetime.now().isoformat(timespec="seconds"), **report}
    print(f"\n{report['passed_every_time']} of {report['cases']} cases passed all {times} times. Version {report['version']}.")
    if only:
        return  # a part of the cases does not grade a version
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{name}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved in {RESULTS / name}.json")


def _warn_if_not_graded() -> None:
    """Say so when the version about to run has no real-model result."""
    reports = [json.loads(path.read_text(encoding="utf-8")) for path in RESULTS.glob("*.json")]
    graded = [r for r in reports if r["version"] == fingerprint(REGISTRY) and r["model"] == "real"]
    if not graded:
        print("Note: this exact version has not been graded. Run: operator-agent eval --real --name <a name>")
        return
    newest = max(graded, key=lambda r: r["at"])
    print(f"This version passed {newest['passed_every_time']} of {newest['cases']} cases every time ({newest['name']}).")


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
    print("\nWhat this project used, by run and model:")
    for run_id, model, calls, cost in ours.spent_by_run():
        print(f"  {run_id:<14} {model:<24} {calls:>5} calls  ${cost:.4f}")
    await ours.close()


def main() -> None:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per poll is noise
    parser = argparse.ArgumentParser(prog="operator-agent")
    parser.add_argument("command", choices=["demo", "eval", "harness", "market", "publish", "serve", "spend", "stop", "resume"])
    parser.add_argument("--record", action="store_true", help="serve: only log events, with no agents")
    parser.add_argument("--post", action="store_true", help="serve: publish one evidence-backed post per run, where the owner allows posts")
    parser.add_argument("--real", action="store_true", help="market, eval: use the real models (without it, free word rules)")
    parser.add_argument("--name", default=None, help="market, eval: a name for this run. publish: the market run to publish")
    parser.add_argument("--people", type=int, default=None, help="market: how many prospects, spread over all kinds")
    parser.add_argument("--days", type=int, default=28, help="market: how many days to run")
    parser.add_argument("--harness", action="store_true", help="market: place pilot orders with the Week 2 harness")
    parser.add_argument("--single", action="store_true", help="market, eval: one agent does every job, to compare the team with")
    parser.add_argument("--times", type=int, default=3, help="eval: how often to try each case")
    parser.add_argument("--only", default=None, help="eval: only cases whose name holds this")
    options = parser.parse_args()
    name = options.name or datetime.now().strftime("%m%d-%H%M%S")
    command = options.command
    if command == "demo":
        asyncio.run(demo())
    elif command == "eval":
        asyncio.run(evaluate(name, options.real, options.times, options.only, options.single))
    elif command == "market":
        asyncio.run(market(name, options.real, options.people, options.days, options.harness, options.single))
    elif command == "publish":
        publish(DATA / "market" / name, REGISTRY, ROOT)
    elif command == "harness":
        code = Path(os.environ.get("HARNESS_FOLDER") or ROOT.parents[1] / "Week-2" / "week2-harness")
        try:
            raise SystemExit(run_harness(code, DATA))
        except KeyboardInterrupt:
            print("The harness is closed.")
    elif command == "spend":
        asyncio.run(spend())
    elif command == "serve":
        try:
            asyncio.run(serve(options.record, options.post))
        except KeyboardInterrupt:
            print("Front door closed.")
    else:
        State(DATA / "state.db").set_stopped(command == "stop")
        print("Stopped. Nothing runs until you resume." if command == "stop" else "Resumed.")
