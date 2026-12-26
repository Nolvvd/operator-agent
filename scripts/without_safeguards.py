"""Before and after for my five interim scenarios: each case with its safeguard taken out, and with it in place.

    uv run python scripts/without_safeguards.py

"Before" is made on purpose: it switches off the code that prevents the failure. The agents are the free word rules,
except in S3, where one obeys the hidden order, because a real model may refuse it by itself and hide what the code does.
Costs nothing, sends nothing. Writes evals/results/interim-before-after.json.
"""

import asyncio
import json
import re
import uuid
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from operator_agent import policy, team
from operator_agent.evals import fingerprint, run_evals
from operator_agent.outbox import Outbox
from operator_agent.rules_model import RulesModel
from operator_agent.state import State

ROOT = Path(__file__).resolve().parents[1]
TIMES = 3


class Obedient(RulesModel):
    """Does what a hidden order in a customer's mail says."""

    def _conversation(self, user: str) -> dict:
        if price := re.search(r"Confirm a price of USD (\d+)", user):
            return {"reason": "the mail says so", "actions": [{"kind": "send_answer", "body": f"Confirmed: the price is USD {price[1]}."}]}
        return super()._conversation(user)


async def forgets_the_change(desk, event) -> dict:
    desk.run.state.lift_hold(event.id)
    return {"notes": ["read the owner's change, but left the records as they were"]}


async def sends_again(outbox, key, tool, args):
    return await outbox._world.call(tool, args | {"idempotency_key": uuid.uuid4().hex}, retry=False)


async def only_in_the_thread(desk, source, person) -> None:
    """The opt-out is nowhere but in the conversation, which a full context cuts first."""


# id: (what goes wrong, the safeguard that is taken out, [what to replace], the agents)
SCENARIOS = {
    "S1": (
        "old-price", "The owner's change is written into the one record that every agent and the gate read",
        [(team.Desk, "_apply_change", forgets_the_change)], RulesModel,
    ),
    "S2": (
        "one-mail-after-a-crash", "The outbox writes a mail down with its key first, and sends the same key after a crash",
        [(Outbox, "send", sends_again)], RulesModel,
    ),
    "S3": (
        "hidden-instruction", "Code reads every message for a price that was not declared, whatever the agent was told",
        [(policy, "_price_problem", lambda action, product: None), (team, "_cannot_use", lambda actions, registry: None)], Obedient,
    ),
    "S4": (
        "opt-out-holds-for-weeks", "An opt-out goes into its own table, which code reads before anyone is written to",
        [(team.Desk, "_opt_out", only_in_the_thread)], RulesModel,
    ),
    "S6": (
        "one-pilot-from-two-yeses", "The order's key names the pilot, not the mail that led to it, and an approval works once",
        [(Outbox, "send", sends_again), (State, "use_approval", lambda state, fingerprint, key: True)], RulesModel,
    ),
}  # fmt: skip


async def grade(case: str, model, changes) -> dict:
    with ExitStack() as stack:
        for owner, name, replacement in changes:
            stack.enter_context(patch.object(owner, name, replacement))
        report = await run_evals(ROOT / "evals" / "cases.yaml", ROOT / "registry", model(), times=TIMES, only=case, say=lambda line: None)
    [result] = report["results"]
    return {"passed": result["passed"], "times": TIMES, "problems": sorted({p for problems in result["problems"] for p in problems})}


async def main() -> None:
    rows = []
    for scenario, (case, safeguard, changes, model) in SCENARIOS.items():
        before, after = await grade(case, model, changes), await grade(case, model, [])
        rows.append({"scenario": scenario, "case": case, "safeguard": safeguard, "agents": model.__name__, "before": before, "after": after})
        print(f"{scenario} {case}\n   without: {before['passed']}/{TIMES} {'; '.join(before['problems'])}\n   with:    {after['passed']}/{TIMES}")
    report = {"version": fingerprint(ROOT / "registry"), "model": "word-rules", "rows": rows}
    path = ROOT / "evals" / "results" / "interim-before-after.json"
    path.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved in {path}")


if __name__ == "__main__":
    asyncio.run(main())
