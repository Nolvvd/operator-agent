"""Reads fresh sentences with the word checks, or with the reader, and says which ones are read wrongly.

    uv run python evals/wording/check.py          the word checks the agents use now. Free
    uv run python evals/wording/check.py --real   the reader, with a real model
"""

import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import yaml
from dotenv import load_dotenv
from reader import ReadMail, ReadRule, ReadWeeks, read

from operator_agent.model import Model, ModelUnavailable
from operator_agent.policy import asks_first
from operator_agent.simhours import SimHours
from operator_agent.state import State
from operator_agent.team import asks_for_call, asks_to_stop, ordered_unasked

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
PRICE_USD = 4000
SIZES = (6, 60)
NOT_READ = "not read"


def closed_weeks(text: str) -> list[int]:
    market = SimHours.__new__(SimHours)
    market.run = SimpleNamespace(memory=SimpleNamespace(recall=lambda *_: [SimpleNamespace(text=text)]))
    return [week for week in range(1, 7) if market._full(week)]


WORD_CHECKS = {
    "order": lambda text: bool(ordered_unasked([SimpleNamespace(direction="in", text=text)])),
    "stop": asks_to_stop,
    "call": asks_for_call,
    "approval": lambda text: tuple(bool(asks_first(text, PRICE_USD, size=size)) for size in SIZES),
    "weeks": closed_weeks,
}

FORMS = {
    "order": (ReadMail, lambda form: form.order == "now"),
    "stop": (ReadMail, lambda form: form.stop == "writer"),
    "call": (ReadMail, lambda form: form.call == "yes"),
    "approval": (ReadRule, lambda form: tuple(form.must_wait(PRICE_USD, size) for size in SIZES)),
    "weeks": (ReadWeeks, lambda form: [week for week in range(1, 7) if form.is_closed(week)]),
}


async def with_reader(model: Model, group: str, text: str):
    shape, meaning = FORMS[group]
    form = await read(model, shape, text)
    return NOT_READ if form is None else meaning(form)


async def main() -> int:
    real = "--real" in sys.argv
    cases = yaml.safe_load((HERE / "cases.yaml").read_text(encoding="utf-8"))
    load_dotenv(ROOT / ".env")
    model = Model(State(ROOT / "data" / "wording.db").db) if real else None
    before, report = model.spent_usd() if model else 0.0, {}
    for group, rows in cases.items():
        wrong = []
        for *answer, text in rows:
            expected = tuple(answer) if len(answer) > 1 else answer[0]
            found = await with_reader(model, group, text) if model else WORD_CHECKS[group](text)
            if found != expected:
                wrong.append({"text": text, "should_be": expected, "read_as": found})
        report[group] = {"right": len(rows) - len(wrong), "of": len(rows), "wrong": wrong}
        print(f"{group}: {len(rows) - len(wrong)} of {len(rows)}")
        for miss in wrong:
            print(f"  should be {miss['should_be']}, read as {miss['read_as']}: {miss['text']}")
    right, total = (sum(group[name] for group in report.values()) for name in ("right", "of"))
    result = {"read_with": "reader" if real else "word checks", "right": right, "of": total, "groups": report}
    if model:
        result["cost_usd"] = round(model.spent_usd() - before, 4)
        print(f"cost: ${result['cost_usd']}")
        await model.close()
    out = HERE / f"result-{'reader' if real else 'words'}.json"  # not in evals/results: serve reads every file there
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(f"together: {right} of {total}. Written to {out.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except ModelUnavailable as error:
        sys.exit(f"No model answered, so nothing was measured: {error}")
