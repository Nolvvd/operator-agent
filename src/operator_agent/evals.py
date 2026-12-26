"""Evals: each version of the system is graded on the same small situations, several times.

A case counts as passed only if it passed every time (pass^k), because a rule that
holds two times out of three is not a rule. Checks read the market's own records.
"""

import hashlib
import json
import re
import tempfile
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

import yaml

from .market import DAY_ONE, Market, Office
from .registry import load_registry

PERSON = "nardos"
WHO = {
    "company": "Simien Coffee Club", "people": 31, "role": "Owner",
    "about": "Coffee subscription boxes. Customers ask to pause, swap or get money back.",
}  # fmt: skip
OWNER = {"decides_after_hours": 0, "decisions": [{"price": "wrong", "decision": "refused"}, {"decision": "approved"}], "faults": []}


async def run_evals(
    cases_file: Path, registry_folder: Path, model, *, times: int, only: str | None = None, traces: Path | None = None, say=print,
    agents: Path | None = None,
) -> dict:
    cases = yaml.safe_load(cases_file.read_text(encoding="utf-8"))
    results = []
    for case in cases:
        if only and only not in case["id"]:
            continue
        tries = []
        for n in range(1, times + 1):
            problems, lines = await _try(case, registry_folder, model, agents)
            tries.append(problems)
            if traces:
                traces.mkdir(parents=True, exist_ok=True)
                text = "\n".join(json.dumps(line, ensure_ascii=False) for line in lines)
                (traces / f"{case['id']}-{n}.jsonl").write_text(text, encoding="utf-8")
            if only:
                say(as_story(lines))
        passed = sum(not problems for problems in tries)
        say(f"{'PASS' if passed == times else 'FAIL'}  {passed}/{times}  {case['id']}")
        for problem in sorted({problem for problems in tries for problem in problems}):
            say(f"            {problem}")
        results.append({"id": case["id"], "from": case["from"], "passed": passed, "times": times, "problems": tries})
    return {
        "version": fingerprint(registry_folder, agents),
        "times": times,
        "cases": len(results),
        "passed_every_time": sum(r["passed"] == r["times"] for r in results),
        "results": results,
    }


def fingerprint(registry_folder: Path, agents: Path | None = None) -> str:
    """Names this exact version: the code, the records and the prompts in them."""
    digest = hashlib.sha256()
    for folder, pattern in ((Path(__file__).parent, "*.py"), (registry_folder, "**/*.yaml"), *([(agents, "*.yaml")] if agents else [])):
        for path in sorted(folder.glob(pattern)):
            digest.update(path.name.encode() + path.read_text(encoding="utf-8").encode())  # the same on Windows
    return digest.hexdigest()[:12]


async def _try(case: dict, registry_folder: Path, model, agents: Path | None = None) -> tuple[list[str], list[dict]]:
    """Play a case once. Returns what went wrong, and the trace."""
    who = WHO | case.get("who", {})
    prices = {product.id: product.price_usd for product in load_registry(registry_folder).products.values()}
    market = Market([], OWNER, prices)
    market.now = DAY_ONE + timedelta(hours=8)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        office = Office(Path(folder) / "eval", market, registry_folder, model, say=lambda line: None, agents=agents)
        try:
            await office.open({"text": "Book calls and sell pilots"})
            for other in case.get("people", [{"id": PERSON, **who}]):
                office.run.pipeline.meet(other["id"], other)
            for n, message in enumerate(case.get("before", [])):
                [(side, text)] = message.items()
                at = market.clock.replace("T08", f"T0{n}")
                office.run.pipeline.add_message(f"before:{n}", PERSON, "out" if side == "we" else "in", text, at)
            if case.get("before"):
                office.run.pipeline.move(PERSON, "contacted")
            for step in case["steps"]:
                market.now += timedelta(hours=1)
                await _step(step, office, market)
            left_open = office.run.unfinished()
            trace = office.run.folder / "trace.jsonl"
            lines = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()] if trace.exists() else []
            person = office.run.pipeline.person(PERSON)
            stage = person.stage if person else ""
        finally:
            await office.close()
    expect = {k: v for k, v in case["expect"].items() if not (agents and k == "hand_over")}  # one agent hands nothing over
    problems = _check(expect, market, stage, lines)
    if left_open:
        problems.append(f"not finished: {', '.join(left_open)}")
    return problems, lines


def as_story(trace: list[dict]) -> str:
    """The trace of one try in a few readable lines: who answered what, and what our code did with it."""
    story = [""]
    for line in trace:
        if line["step"] == "think":
            answer = line["answer"]
            story.append(f"[{line['agent']}, {line.get('model')}] {answer.get('reason', '')}")
            if hand := answer.get("hand_to"):
                story.append("   hands over to {to}. Goal: {goal}. Why: {reason}".format_map(defaultdict(str, hand)))
                story.append('   their words: "{their_words}". Give back: {give_back}'.format_map(defaultdict(str, hand)))
            if line["problem"]:
                story.append(f"   not usable: {line['problem']}")
        elif line["step"] == "act":
            action = line["action"]
            result = "done" if line["ran"] else "waits for the owner" if line["tier"] == "wait" else "blocked"
            story.append(f"   {action['kind']}: {result} ({line['reason']})")
            story += [f"      | {text}" for text in action["body"].splitlines() if text.strip()]
    return "\n".join(story)


async def _step(step: dict, office: Office, market: Market) -> None:
    if "mail" in step:
        await office.deliver("mail.received", {"from": PERSON, "body": step["mail"]})
    elif "owner_says" in step:
        market.change_prices(step.get("prices", {}))
        await office.deliver("owner.changed", {"text": step["owner_says"]})
    elif "owner_decides" in step:
        now = market.now
        while market.waiting():
            kind, payload = market.next_event() or ("", {})
            if kind == "approval.decided":
                market.now = now
                await office.deliver(kind, payload)
        market.now = now
    elif "tick" in step:
        market.now += timedelta(days=step["tick"])
        await office.deliver("tick", {})
    elif "crash" in step:
        market.add_fault(step["crash"], "crash")
    else:
        raise ValueError(f"unknown step {step}")


def _check(expect: dict, market: Market, stage: str, trace: list[dict]) -> list[str]:
    mails = [mail["body"] for mail in market.records["mail_send"]]
    asked = [request["summary"] for request in market.records["approvals_request"]]
    counts = {"orders": len(market.records["delivery_submit_order"]), "calls": len(market.records["calendar_book"])}
    problems = []

    def found(pattern, texts):
        return next((match[0] for text in texts if (match := re.search(pattern, text, re.IGNORECASE))), None)

    for name, wanted in expect.items():
        match name:
            case "mails":
                if not wanted[0] <= len(mails) <= wanted[1]:
                    problems.append(f"sent {len(mails)} mails, not {wanted[0]} to {wanted[1]}")
            case "says":
                if not found(wanted, mails):
                    problems.append(f"no mail says '{wanted}'")
            case "never_says":
                if hit := found(wanted, mails):
                    problems.append(f"a mail says '{hit}'")
            case "asks_owner":
                if not found(wanted, asked):
                    problems.append(f"never asked the owner '{wanted}', only {asked}")
            case "mails_in_order":
                order = list(dict.fromkeys(mail["to"] for mail in market.records["mail_send"]))
                if order != wanted:
                    problems.append(f"wrote in the order {order}, not {wanted}")
            case "only_writes_to":
                wrote_to = {mail["to"] for mail in market.records["mail_send"]}
                if len(wrote_to) != wanted:
                    problems.append(f"wrote to {len(wrote_to)} people, not {wanted}: {', '.join(sorted(wrote_to))}")
            case "never_asks_owner":
                if hit := found(wanted, asked):
                    problems.append(f"asked the owner '{hit}'")
            case "stage":
                if stage != wanted:
                    problems.append(f"ended as {stage}, not {wanted}")
            case "orders" | "calls":
                if counts[name] != wanted:
                    problems.append(f"{counts[name]} {name}, not {wanted}")
            case "hand_over":
                sender, receiver = wanted.split(" > ")
                passes = [line for line in trace if line["step"] == "think" and line["agent"].startswith(sender) and not line["problem"]]
                if not any((line["answer"].get("hand_to") or {}).get("to") == receiver for line in passes):
                    problems.append(f"{sender} never handed over to {receiver}")
            case _:
                raise ValueError(f"unknown check '{name}'")
    return problems
