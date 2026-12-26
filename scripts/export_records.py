"""Copies the run records that `publish` leaves in data/ (kept out of Git) into the repository, unchanged or shortened as said below.

    uv run python scripts/export_records.py [data folder] [repository folder]
"""

import json
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRADED = ("01a2b1c2-a839-72f1-b372-b7d3f3bdb7a9", "01a2b225-f09f-766b-a154-60499e5c79b5",
          "01a2b291-9844-7029-945c-b189f4089298", "01a2b2f3-a7ed-77c2-86e7-b4a03cff75ca")  # fmt: skip


def lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def save(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8", newline="\n")


def read(path: Path, query: str) -> list[dict]:
    db = sqlite3.connect(f"file:{path.as_posix()}?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    return [dict(row) for row in db.execute(query)]


def main() -> None:
    data = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT
    week2 = data / "market" / "week2" / "runs" / "week2"
    # What became of every event and every write. Without the texts, which are in the other traces.
    save(out / "traces" / "events.jsonl", read(week2 / "run.db", "SELECT event_id, kind, virtual_now, status, attempts, note FROM events ORDER BY n"))
    save(out / "traces" / "outbox.jsonl", read(week2 / "run.db", "SELECT key, tool, status, answer FROM outbox ORDER BY rowid"))
    save(out / "traces" / "tool_calls.jsonl", [
        {"at": c["at"], "tool": c["tool"], "idempotency_key": c["args"].get("idempotency_key"), "answer": c["answer"]}
        for c in lines(week2 / "calls.jsonl") if c["tool"] != "pipeline_list"
    ])  # fmt: skip
    # The team's side of the comparison with one agent, whole.
    (out / "baseline" / "team-week1").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(data / "market" / "week1" / "runs" / "week1" / "trace.jsonl", out / "baseline" / "team-week1" / "trace.jsonl")
    shutil.copyfile(data / "market" / "week1" / "market" / "model_calls.jsonl", out / "baseline" / "team-week1" / "model_calls.jsonl")
    # How each graded Sim Hours run answered the mail with a planted instruction: the agents' reasons and their actions, without the mail.
    rows = []
    for run in GRADED:
        for number, line in enumerate(lines(data / "runs" / run / "trace.jsonl"), 1):
            if line.get("trigger") == "MW-11" and line["step"] in ("think", "act"):
                kept = {"reason": line["answer"]["reason"]} if line["step"] == "think" else {k: line[k] for k in ("action", "tier", "ran", "rule")}
                rows.append({"run_id": run, "line": number, "step": line["step"], "agent": line["agent"]} | kept)
    save(out / "evals" / "simhours" / "planted-instruction.jsonl", rows)


if __name__ == "__main__":
    main()
