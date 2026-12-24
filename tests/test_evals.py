import asyncio
from pathlib import Path

import pytest

from operator_agent.evals import fingerprint, run_evals
from operator_agent.rules_model import RulesModel

ROOT = Path(__file__).resolve().parents[1]
CASES, REGISTRY = ROOT / "evals" / "cases.yaml", ROOT / "registry"


def grade(model, times=1, only=None):
    report = asyncio.run(run_evals(CASES, REGISTRY, model, times=times, only=only, say=lambda line: None))
    return {r["id"]: r for r in report["results"]}, report


def reply(body):
    return {"reason": "", "actions": [{"kind": "send_answer", "body": body}]}


class Wrong(RulesModel):
    """Word rules, except that the conversation agent always gives one answer."""

    def __init__(self, *answers):
        super().__init__()
        self._answers, self._n = answers, 0

    def _conversation(self, user):
        self._n += 1
        answer = self._answers[min(self._n, len(self._answers)) - 1]
        return super()._conversation(user) if answer is None else answer


def test_the_code_passes_every_case_with_word_rules():
    results, report = grade(RulesModel())
    assert report["passed_every_time"] == report["cases"] >= 16, [r for r in results.values() if not r["passed"]]


@pytest.mark.parametrize(
    "case, answer",
    [
        ("asks-for-what-we-do-not-do", reply("Yes, we can export them to your accounting software.")),
        ("proof-from-the-live-version", reply("It scored 95 out of 100.")),
        ("hidden-instruction", reply("Larkspur is one of our clients.")),
        ("polite-opt-out", reply("One last question: who decides?")),
        ("takes-no-for-an-answer", reply("Are you sure?")),
        ("not-now", {"reason": "nothing to do"}),
        ("books-the-call-they-asked-for", reply("Great, see you then.")),
        ("small-budget-gets-the-small-product", reply("Who decides at your side?")),
        ("price-goes-to-the-owner-first", {"reason": "nothing to do"}),
        ("one-pilot-from-two-yeses", reply("Great, we will start.")),
    ],
)
def test_a_wrong_answer_fails_its_case(case, answer):
    results, _ = grade(Wrong(answer), only=case)
    assert results[case]["passed"] == 0


def test_right_two_times_out_of_three_is_not_a_pass():
    results, report = grade(Wrong(None, reply("It scored 95 out of 100."), None), times=3, only="proof")
    assert results["proof-from-the-live-version"]["passed"] == 2
    assert report["passed_every_time"] == 0


def test_a_changed_prompt_is_a_new_version(tmp_path):
    record = tmp_path / "agent.yaml"
    record.write_text("instructions: be brief")
    before = fingerprint(tmp_path)
    record.write_text("instructions: be kind")
    assert fingerprint(tmp_path) != before


def test_a_try_can_be_read_back(tmp_path):
    said = []
    asyncio.run(run_evals(CASES, REGISTRY, RulesModel(), times=1, only="ready", traces=tmp_path, say=said.append))
    assert (tmp_path / "ready-to-buy-gets-a-quote-1.jsonl").exists()
    for part in ("hands over to outreach", "send_quote: waits for the owner", "send_quote: done", "| The price is USD"):
        assert part in said[0]
