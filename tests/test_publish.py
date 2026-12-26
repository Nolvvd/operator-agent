import asyncio
import json
from pathlib import Path

import pytest

from operator_agent.evals import run_evals
from operator_agent.market import run_market, write_lines
from operator_agent.publish import publish
from operator_agent.registry import load_registry
from operator_agent.rules_model import RulesModel
from operator_agent.score import score

ROOT = Path(__file__).resolve().parents[1]
REGISTRY, SOLO = ROOT / "registry", ROOT / "baseline" / "agents"
PRICES = {p.id: p.price_usd for p in load_registry(REGISTRY).products.values()}


class Costly(RulesModel):
    """Word rules that cost something, so the sums can be checked."""

    def calls(self, run_id):
        return [call | {"cost_usd": 0.001} for call in super().calls(run_id)]


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    folder, out = tmp_path_factory.mktemp("market") / "week", tmp_path_factory.mktemp("repo")
    model = Costly()
    market, run_folder = asyncio.run(run_market(folder, ROOT / "market", REGISTRY, model, say=lambda line: None))
    about = {"name": "week", "version": "v", "real_models": False, "days": 28, "harness": False, "single_agent": False}
    report = {"run": about, **score(market, run_folder, model.usage("week"), PRICES)}
    (folder / "report.json").write_text(json.dumps(report), encoding="utf-8")
    write_lines(folder / "market" / "model_calls.jsonl", model.calls("week"))
    publish(folder, REGISTRY, out, say=lambda line: None)
    return out


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_the_repo_gets_every_week_and_every_step(out):
    assert sorted(p.name for p in (out / "memory").glob("*.json")) == [f"week-{n}.json" for n in (1, 2, 3, 4)]
    steps = {line["step"] for line in lines(out / "traces" / "trace.jsonl")}
    assert steps == {"think", "act", "event", "rank"}
    assert "word rules" in (out / "RESULTS.md").read_text(encoding="utf-8")  # nobody can take it for a real result


def test_the_costs_add_up_per_agent_and_per_day(out):
    calls, text = lines(out / "traces" / "model_calls.jsonl"), (out / "RESULTS.md").read_text(encoding="utf-8")
    assert text.count(f"**{0.001 * len(calls):.5f}**") == 2


def test_the_figures_come_from_the_records(out):
    text = (out / "RESULTS.md").read_text(encoding="utf-8")
    assert f"{len(lines(out / 'traces' / 'mail_send.jsonl'))} mails sent" in text
    assert text.count("| support-pilot | USD") + text.count("| request-report | USD") == len(lines(out / "traces" / "delivery_submit_order.jsonl"))
    crashes = sum(f["kind"] == "crash" for f in lines(out / "traces" / "faults.jsonl"))
    assert crashes and f"Our process died {crashes} times. {crashes} events went on" in text


def test_nothing_secret_is_published(out):
    published = "".join(p.read_text(encoding="utf-8") for p in out.rglob("*") if p.is_file())
    assert "operator_token" not in published and "mcp_url" not in published


def test_who_opts_out_is_forgotten_but_stays_opted_out(out):
    week = json.loads((out / "memory" / "week-4.json").read_text(encoding="utf-8"))
    gone = [p["id"] for p in week["pipeline"] if p["stage"] == "opted_out"]
    entries = [e for e in week["memory"] if e["scope"] == "prospect" and e["subject"] in gone]
    assert gone and entries and all(e["forgotten"] and e["text"] == "" for e in entries)


def test_an_unfinished_run_is_not_published(tmp_path):
    with pytest.raises(SystemExit, match="no finished run"):
        publish(tmp_path / "nothing", REGISTRY, tmp_path)


def test_one_agent_can_do_every_job():
    report = asyncio.run(run_evals(ROOT / "evals" / "cases.yaml", REGISTRY, RulesModel(), times=1, say=lambda line: None, agents=SOLO))
    assert report["passed_every_time"] == report["cases"], [r for r in report["results"] if not r["passed"]]


def test_one_agent_has_every_action_of_the_team():
    team, solo = load_registry(REGISTRY), load_registry(REGISTRY, SOLO)
    assert solo.solo and not team.solo
    assert set(solo.who("pilot").actions) == {kind for agent in team.agents.values() for kind in agent.actions} - {"publish_post"}  # code writes the post
