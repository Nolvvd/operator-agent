import shutil
from pathlib import Path

import pytest
import yaml

from operator_agent.registry import load_registry

REGISTRY = Path(__file__).parents[1] / "registry"


@pytest.fixture
def folder(tmp_path):
    return Path(shutil.copytree(REGISTRY, tmp_path / "registry"))


def edit(path, change):
    record = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(record)
    path.write_text(yaml.safe_dump(record), encoding="utf-8")


def test_the_real_records_load():
    registry = load_registry(REGISTRY)
    assert set(registry.products) == {"support-pilot", "request-report"}
    assert set(registry.agents) == {"lead", "research", "outreach", "conversation", "pilot"}
    assert len(registry.owner.rules) >= 10


@pytest.mark.parametrize("kind", ["send_quote", "send_discount", "new_template", "order_pilot"])
def test_owner_record_cannot_let_risky_actions_run_alone(folder, kind):
    edit(folder / "owner.yaml", lambda r: r["tiers"].update({kind: "act"}))
    with pytest.raises(ValueError, match="must wait for the owner"):
        load_registry(folder)


def test_every_action_needs_a_tier(folder):
    edit(folder / "owner.yaml", lambda r: r["tiers"].pop("book_call"))
    with pytest.raises(ValueError, match="no tier for"):
        load_registry(folder)


def test_a_claim_without_evidence_is_refused(folder):
    edit(folder / "products" / "support-pilot.yaml", lambda r: r["claims"][0].update(evidence=""))
    with pytest.raises(ValueError, match="evidence"):
        load_registry(folder)


def test_a_misspelled_field_is_refused(folder):
    edit(folder / "products" / "support-pilot.yaml", lambda r: r.update(prise_usd=100))
    with pytest.raises(ValueError, match="prise_usd"):
        load_registry(folder)


def test_a_new_product_is_only_a_new_file(folder):
    path = folder / "products" / "care-training.yaml"
    shutil.copy(folder / "products" / "request-report.yaml", path)
    edit(path, lambda r: r.update(id="care-training", price_usd=250))
    assert load_registry(folder).products["care-training"].price_usd == 250
