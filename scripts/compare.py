"""Puts two finished market runs side by side, from their own files. Writes market/results/team-vs-single.md.

    uv run python scripts/compare.py week1 solo1
"""

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def measure(name: str) -> dict[str, str]:
    folder = ROOT / "data" / "market" / name
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    calls, trace = lines(folder / "market" / "model_calls.jsonl"), lines(folder / "runs" / name / "trace.jsonl")
    answers = [line for line in trace if line["step"] == "think"]
    unusable = sum(bool(line["problem"]) for line in answers)
    read, written = (sum(call[k] or 0 for call in calls) for k in ("input_tokens", "output_tokens"))
    paid = sum(call["cost_usd"] > 0 for call in calls)
    took = datetime.fromisoformat(trace[-1]["at"]) - datetime.fromisoformat(trace[0]["at"])
    once = report["exactly_once"]
    return {
        "Code version": f"`{report['run']['version']}`",
        "Right end states": f"{report['right_ends']} of {len(report['prospects'])}",
        "Calls booked or pilots ordered": str(report["goal"]["reached"]),
        "Rules broken": str(len(report["broken_rules"])),
        "Repeated mails, pilots, calls": f"{once['mails_repeated']}, {once['pilots_repeated']}, {once['calls_repeated']}",
        "Actions the gate blocked": str(report["counts"]["blocked_by_gate"]),
        "Answers still unusable after a second try": f"{unusable} of {len(answers)} ({unusable / len(answers):.1%})",
        "Model calls (failed)": f"{len(calls)} ({sum(bool(call['error']) for call in calls)})",
        "Calls to the paid model": str(paid),
        "Tokens read and written": f"{read:,} + {written:,} = {read + written:,}",
        "Cost": f"USD {sum(call['cost_usd'] for call in calls):.4f}",
        "Real time": f"{took.seconds // 60} min {took.seconds % 60} s",
    }


def main() -> None:
    team, single = sys.argv[1:3]
    left, right = measure(team), measure(single)
    text = "\n".join([
        "# Five agents against one", "",
        f"The same practice market, once with the team (`{team}`) and once with one agent that does every job (`{single}`).",
        "One run each, so a small difference can be chance. Made by `scripts/compare.py` from the two runs' own files.", "",
        "| | Five agents | One agent |", "|---|---|---|",
        *(f"| {name} | {left[name]} | {right[name]} |" for name in left),
    ]) + "\n"  # fmt: skip
    (ROOT / "market" / "results" / "team-vs-single.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
