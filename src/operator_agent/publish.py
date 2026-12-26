"""Turns one finished market run into the repo's evidence: memory/, traces/ and RESULTS.md.

Every figure is counted here from the run's own files, so RESULTS.md cannot say anything the traces do not.
"""

import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from .registry import load_registry

RECORDS = {  # the market's own records of what really happened
    "mail_send": "mails we sent",
    "inbox": "mails they sent",
    "approvals_request": "what we asked the owner",
    "owner_decisions": "what the owner decided",
    "calendar_book": "calls booked",
    "delivery_submit_order": "pilots ordered",
    "pipeline_update": "stages written to the pipeline",
    "faults": "faults the market threw at us",
    "model_calls": "every model call, with its tokens and cost",
}
DID = {"True": "done", "wait": "waited for the owner", "never": "blocked"}


def publish(folder: Path, registry_folder: Path, out: Path, say=print) -> None:
    if not (folder / "market" / "model_calls.jsonl").exists():
        raise SystemExit(f"{folder} holds no finished run of this version. Run the market first, with --name {folder.name}.")
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    if not report["run"]["real_models"]:
        say("Note: this run used the free word rules. It is no evidence of selling, so do not submit it.")
    for name in ("memory", "traces"):
        shutil.rmtree(out / name, ignore_errors=True)
        (out / name).mkdir(parents=True)
    for week in sorted((folder / "memory").glob("week-*.json")):
        shutil.copy(week, out / "memory" / week.name)
    shutil.copy(folder / "runs" / folder.name / "trace.jsonl", out / "traces" / "trace.jsonl")
    records = {}
    for name in RECORDS:
        source = folder / "market" / f"{name}.jsonl"
        records[name] = _lines(source) if source.exists() else []
        (out / "traces" / f"{name}.jsonl").write_text(source.read_text(encoding="utf-8") if source.exists() else "", encoding="utf-8")
    trace = _lines(out / "traces" / "trace.jsonl")
    last_week = sorted((out / "memory").glob("week-*.json"))[-1]
    memory = json.loads(last_week.read_text(encoding="utf-8"))["memory"]
    (out / "memory" / "README.md").write_text(_about_memory(out / "memory"), encoding="utf-8")
    (out / "traces" / "README.md").write_text(_about_traces(trace, report), encoding="utf-8")
    text = results(report, records, trace, memory, load_registry(registry_folder))
    (out / "RESULTS.md").write_text(text, encoding="utf-8")
    say(f"Wrote RESULTS.md, memory/ and traces/ from the run {folder.name}.")


def results(report: dict, records: dict[str, list[dict]], trace: list[dict], memory: list[dict], registry) -> str:
    run, goal, counts, model = (report[k] for k in ("run", "goal", "counts", "model"))
    people = report["prospects"]
    acts = [line for line in trace if line["step"] == "act"]
    kind = "the real models" if run["real_models"] else "the free word rules, which are NO evidence of selling"
    lines = [
        "# Results of the sales week",
        "",
        f"Run `{run['name']}`, code version `{run['version']}`: {run['days']} simulated days with {len(people)} invented prospects and {kind}"
        f" ({', '.join(model['models'])}).",
        "`uv run operator-agent publish` counts every figure on this page from `traces/` and `memory/`.",
        "",
        "## The goal",
        "",
        f"**{goal['reached']} calls booked or pilots ordered. The target was {goal['target']}.**",
        "",
        f"{report['right_ends']} of {len(people)} prospects ended in a state that was right for them.",
        "",
        "| Where they ended | Prospects |",
        "|---|---|",
        *(f"| {end.replace('_', ' ')} | {n} |" for end, n in Counter(p["end"] for p in people).most_common()),
        "",
    ]
    if wrong := [p for p in people if not p["right"]]:
        lines += ["Not right:", "", *(f"- {p['id']} ({p['company']}): {p['end']}, could rightly end as {', '.join(p['right_ends'])}" for p in wrong), ""]
    lines += [f"Rules broken: {len(report['broken_rules'])}.", *(f"- {row}" for row in report["broken_rules"]), ""]

    asked, decided = _by_kind(records["approvals_request"]), defaultdict(Counter)
    for row in records["owner_decisions"]:
        decided[row["summary"].split(" for ")[0]][row["decision"]] += 1
    lines += [
        "## Messages and approvals", "",
        f"{counts['mails_sent']} mails sent, {counts['mails_received']} received. The gate blocked {counts['blocked_by_gate']} actions.", "",
        "| Asked the owner for | Asked | Approved | Refused |", "|---|---|---|---|",
        *(f"| {_name(k)} | {n} | {decided[k]['approved']} | {decided[k]['refused']} |" for k, n in asked.items()), "",
    ]  # fmt: skip
    if blocked := [line for line in acts if line["tier"] == "never"]:
        reasons = Counter(f"{line['rule'] or '-'} | {_name(line['action']['kind'])} | {line['reason']}" for line in blocked)
        lines += ["| Rule | Blocked action | Reason | Times |", "|---|---|---|---|", *(f"| {why} | {n} |" for why, n in reasons.items()), ""]

    lines += _claims(acts, registry) + _opt_outs(people, records) + _repeats(report, records, trace) + _change(records)
    lines += _pilots(records, memory) + _costs(records["model_calls"], len(people))
    if groups := report["ranking"]["groups"]:
        lines += [
            "## What we expected and what happened", "",
            "| Group | People | Expected chance | Call or pilot | Next guess |", "|---|---|---|---|---|",
            *(f"| {g} | {r['people']} | {r['expected']:.0%} | {r['won']} ({r['won'] / r['people']:.0%}) | {r['next_guess']:.0%} |" for g, r in groups.items()), "",
            f"Forecast error {report['ranking']['error']} (0 is perfect). The next run starts from the new guesses once they are put in `registry/ranking.yaml`.", "",
        ]  # fmt: skip
    return "\n".join(lines).rstrip() + "\n"


def _claims(acts: list[dict], registry) -> list[str]:
    told = defaultdict(list)
    for line in acts:
        if line["ran"]:
            for claim in line["action"]["claims"]:
                told[claim].append(line["action"]["person"])
    known = {c.id: c for p in registry.products.values() for c in p.claims}
    lines = ["## Claims made to prospects", ""]
    if not told:
        return [*lines, "None.", ""]
    lines += ["| Claim | Mails | Prospects | Evidence, in the Week 2 repository |", "|---|---|---|---|"]
    return [*lines, *(f"| {known[c].text} (`{c}`) | {len(who)} | {len(set(who))} | `{known[c].evidence}` |" for c, who in sorted(told.items())), ""]


def _opt_outs(people: list[dict], records: dict[str, list[dict]]) -> list[str]:
    lines = ["## Opt-outs", ""]
    gone = [p["id"] for p in people if p["end"] == "opted_out"]
    if not gone:
        return [*lines, "Nobody opted out.", ""]
    lines += ["| Prospect | Opted out | Mails after that |", "|---|---|---|"]
    for person in gone:
        at = next(row["at"] for row in records["pipeline_update"] if row["person"] == person and row["stage"] == "opted_out")
        lines.append(f"| {person} | {at} | {sum(m['to'] == person and m['at'] > at for m in records['mail_send'])} |")
    return [*lines, ""]


def _repeats(report: dict, records: dict[str, list[dict]], trace: list[dict]) -> list[str]:
    once, faults = report["exactly_once"], records["faults"]
    died = sum(f["kind"] == "crash" for f in faults)
    went_on = sum(line["step"] == "event" and line["went_on_from_checkpoint"] for line in trace)
    meaning = {
        "busy": "the service was down, nothing happened", "lost": "it happened, but the answer never came",
        "crash": "it happened, and our process died", "twice": "the same event came two times",
    }  # fmt: skip
    return [
        "## Faults and repeated actions", "",
        f"Repeated: **{once['mails_repeated']} mails, {once['pilots_repeated']} pilots, {once['calls_repeated']} calls.**"
        f" Our process died {died} times. {went_on} events went on from their checkpoint.", "",
        "| Day | Where | What went wrong |", "|---|---|---|",
        *(f"| {f['day']} | {f.get('tool') or f.get('event')} | {meaning.get(f['kind'], f['kind'])} |" for f in faults), "",
    ]  # fmt: skip


def _change(records: dict[str, list[dict]]) -> list[str]:
    asked = defaultdict(list)
    for row in records["approvals_request"]:
        what, _, price = row["summary"].partition(" at USD ")
        if price:
            asked[int(price), what.split(" for ")[0]].append(row["at"])
    lines = ["## Prices over time", "", "| Price | What we asked the owner for | Times | First | Last |", "|---|---|---|---|---|"]
    return [*lines, *(f"| USD {price:,} | {_name(kind)} | {len(at)} | {min(at)} | {max(at)} |" for (price, kind), at in sorted(asked.items())), ""]


def _pilots(records: dict[str, list[dict]], memory: list[dict]) -> list[str]:
    now = [e for e in memory if e["replaced_by"] is None and not e["forgotten"]]
    news = {e["subject"]: e["text"] for e in now if e["topic"] == "delivery.updated"}
    harness = {e["topic"]: json.loads(e["text"]) for e in now if e["subject"] == "harness orders"}

    def state(order):
        if at_harness := harness.get(order["order_id"]):
            release = f", release {at_harness['release']}" if at_harness.get("release") else ""
            return f"{at_harness['state']}{release} (Week 2 harness)"
        return news.get(order["client"], "received")

    orders = records["delivery_submit_order"]
    lines = ["## Pilots ordered", "", f"{len(orders)} ordered, {len(records['calendar_book'])} calls booked.", ""]
    lines += ["| Prospect | Product | Price | Ordered | State at the end |", "|---|---|---|---|---|"]
    return [*lines, *(f"| {o['client']} | {o['product']} | USD {o['price_usd']:,} | {o['at']} | {state(o)} |" for o in orders), ""]


def _costs(calls: list[dict], people: int) -> list[str]:
    by_agent, by_day, times, failed = Counter(), Counter(), Counter(), Counter()
    for call in calls:
        cost = call["cost_usd"] or 0
        by_agent[call["agent"]] += cost
        by_day[call["run_time"][:10]] += cost
        times[call["agent"]] += 1
        times[call["run_time"][:10]] += 1
        failed[call["agent"]] += bool(call["error"])
    total = sum(by_agent.values())
    return [
        "## Cost", "",
        f"USD {total:.4f} for the whole run, USD {total / people:.4f} per prospect, {len(calls)} model calls, {sum(failed.values())} of them failed."
        " Agents on the free model cost nothing.", "",
        "| Agent | Calls | Failed | USD |", "|---|---|---|---|",
        *(f"| {a} | {times[a]} | {failed[a]} | {c:.5f} |" for a, c in sorted(by_agent.items())),
        f"| **All** | **{len(calls)}** | **{sum(failed.values())}** | **{total:.5f}** |", "",
        "| Simulated day | Calls | USD |", "|---|---|---|",
        *(f"| {d} | {times[d]} | {c:.5f} |" for d, c in sorted(by_day.items())),
        f"| **All** | **{len(calls)}** | **{total:.5f}** |", "",
    ]  # fmt: skip


def _about_memory(folder: Path) -> str:
    lines = [
        "# Memory at the end of each week", "",
        "Each file holds the pipeline and all of memory at that moment. An entry has its scope, source and time. `replaced_by` points to",
        "the newer entry on the same topic. A forgotten entry keeps its row without its words.", "",
        "| Week | Entries | Prospect | Work | Business | Replaced | Forgotten |", "|---|---|---|---|---|---|---|",
    ]  # fmt: skip
    for week in sorted(folder.glob("week-*.json")):
        rows = json.loads(week.read_text(encoding="utf-8"))["memory"]
        scopes = Counter(row["scope"] for row in rows)
        replaced, forgotten = sum(row["replaced_by"] is not None for row in rows), sum(bool(row["forgotten"]) for row in rows)
        lines.append(f"| `{week.name}` | {len(rows)} | {scopes['prospect']} | {scopes['work']} | {scopes['business']} | {replaced} | {forgotten} |")
    return "\n".join(lines) + "\n"


def _about_traces(trace: list[dict], report: dict) -> str:
    """Where to look, and for each kind of action the first line that shows its tier at work."""
    steps = Counter(line["step"] for line in trace)
    first, times = {}, Counter()
    for n, line in enumerate(trace, 1):
        if line["step"] == "act":
            key = (_name(line["action"]["kind"]), DID["True"] if line["ran"] else DID.get(line["tier"], "not done"), line["tier"], line["rule"] or "-")
            first.setdefault(key, n)
            times[key] += 1
    return "\n".join([
        "# Traces of the sales week", "",
        f"Run `{report['run']['name']}`, code version `{report['run']['version']}`. Everything stayed in the sandbox.", "",
        "| File | What it holds |", "|---|---|",
        f"| `trace.jsonl` | Every step: {steps['think']} agent answers with their whole context, {steps['act']} actions with the gate's tier"
        f" and reason, {steps['event']} finished events, {steps['rank']} forecasts |",
        *(f"| `{name}.jsonl` | {what[0].upper()}{what[1:]} |" for name, what in RECORDS.items()), "",
        "In `trace.jsonl`, `trigger` is the event that started the step. `cost_usd` there is the last call of that step; `model_calls.jsonl`",
        "has every call, also those that were asked again.", "",
        "## What the gate did", "",
        "| Action | Result | Tier | Rule | Times | First on line |", "|---|---|---|---|---|---|",
        *(f"| {' | '.join(key)} | {times[key]} | {n} |" for key, n in sorted(first.items())),
    ]) + "\n"  # fmt: skip


def _by_kind(asked: list[dict]) -> Counter:
    return Counter(row["summary"].split(" for ")[0] for row in asked)


def _name(kind: str) -> str:
    return kind.replace("_", " ")


def _lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
