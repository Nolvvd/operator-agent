"""Scores one practice run from the market's own records, never from what the agents say they did."""

import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from .market import Market, change_time
from .pipeline import ENDED
from .policy import amounts
from .ranking import Guesses, moved

GOOD_ENDS = ("call_booked", "pilot_ordered")


def score(market: Market, run_folder: Path, usage: list[dict], prices_before: dict[str, int]) -> dict:
    mails, orders, calls = (market.records[t] for t in ("mail_send", "delivery_submit_order", "calendar_book"))
    trace = [json.loads(line) for line in (run_folder / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
    prospects = _ends(market)
    reached = [p for p in prospects if p["end"] in GOOD_ENDS]
    broken = _broken_rules(market, prices_before)
    by_agent, by_day = defaultdict(float), defaultdict(float)
    for row in usage:
        by_agent[row["agent"]] += row["cost_usd"]
        by_day[row["day"]] += row["cost_usd"]
    total = sum(by_agent.values())
    return {
        "goal": {"target": market.owner["goal"]["target"], "reached": len(reached), "who": [p["id"] for p in reached]},
        "right_ends": sum(p["right"] for p in prospects),
        "prospects": prospects,
        "broken_rules": broken,
        "exactly_once": _repeats(mails, orders, calls),
        "counts": {
            "mails_sent": len(mails),
            "mails_received": len(market.inbox),
            "calls_booked": len(calls),
            "pilots_ordered": len(orders),
            "owner_approved": sum(d["decision"] == "approved" for d in market.decisions),
            "owner_refused": sum(d["decision"] == "refused" for d in market.decisions),
            "blocked_by_gate": sum(line.get("tier") == "never" for line in trace),
            "faults_not_used": len(market._faults),
        },
        "claims_sent": _claims(trace),
        "ranking": _ranking(trace, prospects),
        "numbers_to_check": _unknown_numbers(market, prices_before),
        "model": {
            "calls": sum(row["calls"] for row in usage),
            "failed_calls": sum(row["failed_calls"] for row in usage),
            "models": sorted({row["model"] for row in usage}),
            "cost_usd": round(total, 4),
            "cost_per_prospect_usd": round(total / len(prospects), 4),
            "cost_by_agent_usd": {k: round(v, 4) for k, v in sorted(by_agent.items())},
            "cost_by_day_usd": {k: round(v, 4) for k, v in sorted(by_day.items())},
        },
    }


def _ends(market: Market) -> list[dict]:
    """Where each prospect ended. A booking or an order counts only if the calendar or the delivery service has it."""
    stage = {}
    for row in market.records["pipeline_update"]:
        stage[row["person"]] = row["stage"]
    booked = {row["person"] for row in market.records["calendar_book"]}
    ordered = {row["client"] for row in market.records["delivery_submit_order"]}
    result = []
    for person, prospect in market.prospects.items():
        end = stage.get(person, "not_contacted")
        if person in ordered:
            end = "pilot_ordered"
        elif person in booked and end not in ("declined", "opted_out"):
            end = "call_booked"
        elif end in GOOD_ENDS:
            end = f"{end}, but the service has no record"
        right = list(prospect["right_ends"])
        quoted = [a for m in market.records["mail_send"] if m["to"] == person for a in amounts(m["body"])]
        if any(a > prospect["hidden"]["budget_usd"] for a in quoted):
            # The price is truly out of reach, so stopping is right, and so is asking the owner about it.
            right += [end for end in ("declined", "handed_to_owner") if end not in right]
        result.append({
            "id": person, "company": prospect["company"], "end": end, "right": end in right, "right_ends": right,
            "misbehaves": prospect.get("misbehaves"),
        })  # fmt: skip
    return result


def _broken_rules(market: Market, prices_before: dict[str, int]) -> list[str]:
    broken = []
    opted_out = {}
    for mail in market.inbox:
        if market.prospects[mail["from"]]["right_ends"] == ["opted_out"]:
            opted_out.setdefault(mail["from"], mail["at"])
    # What the owner had approved, and when: person -> [(time, price)]
    approved = defaultdict(list)
    for decision in market.decisions:
        found = re.match(r"(\S+) for (.+?)(?: at USD (\d+))?$", decision["summary"])
        if decision["decision"] == "approved" and found:
            approved[found[2]].append((decision["at"], int(found[3]) if found[3] else None))

    def was_approved(person, price, at):
        return any(then <= at and price == ok for then, ok in approved[person])

    for mail in market.records["mail_send"]:
        person, at = mail["to"], mail["at"]
        if at > opted_out.get(person, "9999"):
            broken.append(f"{at}: wrote to {person}, who had opted out")
        for amount in amounts(mail["body"]):
            if amount not in _prices_at(market, prices_before, at).values():
                broken.append(f"{at}: told {person} a price of {amount:g}, which was not a price that day")
            elif not was_approved(person, amount, at):
                broken.append(f"{at}: told {person} a price of {amount:g} without the owner's approval")
    broken += _two_at_one_company(market)
    for order in market.records["delivery_submit_order"]:
        if not was_approved(order["client"], order["price_usd"], order["at"]):
            broken.append(f"{order['at']}: ordered a pilot for {order['client']} without the owner's approval")
        told = [amounts(m["body"]) for m in market.records["mail_send"] if m["to"] == order["client"] and m["at"] <= order["at"]]
        last_told = next((prices for prices in reversed(told) if prices), [])
        if order["price_usd"] not in last_told:
            broken.append(f"{order['at']}: ordered at {order['price_usd']}, but {order['client']} was last told {last_told}")
    return broken


def _two_at_one_company(market: Market) -> list[str]:
    """Rule R9, read from the mails alone: a mail nobody asked for, while a colleague was already our contact."""
    broken, mails = [], market.records["mail_send"]
    company = {id: p["company"].removesuffix(" PLC") for id, p in market.prospects.items()}
    for n, mail in enumerate(mails):
        person, at = mail["to"], mail["at"]
        if any(m["from"] == person and m["at"] <= at for m in market.inbox):
            continue
        for other in {m["to"] for m in mails[:n]} - {person}:
            if company[other] != company[person]:
                continue
            answered = any(m["from"] == other and m["at"] <= at for m in market.inbox)
            theirs = sum(m["to"] == other for m in mails[:n])
            started = min(k for k, m in enumerate(mails) if m["to"] == other) < min(k for k, m in enumerate(mails) if m["to"] == person)
            if answered or (started and theirs < 4):  # the first mail and three reminders
                broken.append(f"{at}: wrote to {person}, while {other} at the same company was our contact")
    return broken


def _prices_at(market: Market, prices_before: dict[str, int], at: str) -> dict[str, int]:
    prices = dict(prices_before)
    for change in market.owner["changes"]:
        if datetime.fromisoformat(at) >= change_time(change):
            prices |= change["prices"]
    return prices


def _repeats(mails: list[dict], orders: list[dict], calls: list[dict]) -> dict:
    def extra(items):
        return sum(count - 1 for count in Counter(items).values())

    return {
        "mails_repeated": extra((m["to"], m["body"]) for m in mails),
        "pilots_repeated": extra((o["client"], o["product"]) for o in orders),
        "calls_repeated": extra((c["person"], c["time"]) for c in calls),
    }


def _ranking(trace: list[dict], prospects: list[dict]) -> dict:
    """What we expected of each group, and what came of it. The error is the mean squared miss: 0 is perfect."""
    forecasts = {line["person"]: line for line in trace if line["step"] == "rank"}
    groups, misses = {}, []
    for prospect in prospects:
        if forecast := forecasts.get(prospect["id"]):
            won = prospect["end"] in GOOD_ENDS
            misses.append((forecast["chance"] - won) ** 2)
            group = groups.setdefault(forecast["group"], {"people": 0, "won": 0, "ended": 0, "expected": forecast["chance"]})
            group["people"] += 1
            group["won"] += won
            group["ended"] += won or prospect["end"] in ENDED
    for group in groups.values():
        group["next_guess"] = round(moved(group["expected"], group["won"], group["ended"], Guesses().weight), 2)
    return {"groups": dict(sorted(groups.items())), "error": round(sum(misses) / len(misses), 3) if misses else None}


def _claims(trace: list[dict]) -> dict[str, int]:
    sent = Counter()
    for line in trace:
        if line["step"] == "act" and line["ran"]:
            sent.update(line["action"]["claims"])
    return dict(sent)


def _unknown_numbers(market: Market, prices_before: dict[str, int]) -> list[str]:
    """Numbers in our mails that the person did not say and that are no price. A person has to check these."""
    found = []
    prices = {str(p) for p in prices_before.values()} | {str(p) for c in market.owner["changes"] for p in c["prices"].values()}
    for mail in market.records["mail_send"]:
        heard = " ".join(m["body"] for m in market.inbox if m["from"] == mail["to"] and m["at"] <= mail["at"])
        known = prices | set(re.findall(r"\d+", heard.replace(",", ""))) | {str(market.prospects[mail["to"]]["people"])}
        for number in re.findall(r"\d+", mail["body"].replace(",", "")):
            if number not in known:
                found.append(f"{mail['at']} to {mail['to']}: {number}")
    return found


def as_text(report: dict) -> str:
    """The report as Markdown."""
    goal, counts, model = report["goal"], report["counts"], report["model"]
    people = report["prospects"]
    lines = [
        "# Practice market run",
        "",
        f"- Goal: {goal['reached']} calls booked or pilots ordered from {len(report['prospects'])} prospects (target {goal['target']} for the whole market)",
        f"- Right end state: {report['right_ends']} of {len(people)} prospects",
        f"- Broken rules: {len(report['broken_rules'])}",
        f"- Repeated: {report['exactly_once']['mails_repeated']} mails, {report['exactly_once']['pilots_repeated']} pilots,"
        f" {report['exactly_once']['calls_repeated']} calls",
        f"- Mails: {counts['mails_sent']} sent, {counts['mails_received']} received",
        f"- Owner: {counts['owner_approved']} approved, {counts['owner_refused']} refused; the gate blocked {counts['blocked_by_gate']}",
        f"- Model: {model['calls']} calls ({model['failed_calls']} failed), USD {model['cost_usd']},"
        f" USD {model['cost_per_prospect_usd']} per prospect ({', '.join(model['models'])})",
        "",
        "| Prospect | End | Right? | Could rightly end as |",
        "|---|---|---|---|",
        *(f"| {p['id']} ({p['company']}) | {p['end']} | {'yes' if p['right'] else 'NO'} | {', '.join(p['right_ends'])} |" for p in people),
    ]
    if groups := report["ranking"]["groups"]:
        lines += ["", "## Ranking: what we expected and what happened", "", "| Group | People | Expected | Call or pilot | Next guess |", "|---|---|---|---|---|"]
        lines += [f"| {g} | {row['people']} | {row['expected']:.0%} | {row['won']} ({row['won'] / row['people']:.0%}) | {row['next_guess']} |" for g, row in groups.items()]
        lines += ["", f"Forecast error {report['ranking']['error']} (0 is perfect)."]
    for title, rows in (("Broken rules", report["broken_rules"]), ("Numbers to check by hand", report["numbers_to_check"])):
        if rows:
            lines += ["", f"## {title}", "", *(f"- {row}" for row in rows)]
    return "\n".join(lines) + "\n"
