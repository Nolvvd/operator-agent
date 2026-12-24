import pytest

from operator_agent.memory import Memory
from operator_agent.state import State


@pytest.fixture
def memory():
    return Memory(State(":memory:").db)


def test_a_newer_fact_replaces_the_older_one(memory):
    memory.remember("prospect", "yonas", "budget", "USD 3,000", source="mail-1", at="day 1")
    memory.remember("prospect", "yonas", "budget", "USD 4,000", source="mail-7", at="day 6")
    [entry] = memory.recall("prospect", "yonas")
    assert entry == ("budget", "USD 4,000", "mail-7", "day 6")


def test_handling_an_old_event_again_does_not_bring_back_an_old_fact(memory):
    memory.remember("prospect", "yonas", "budget", "USD 3,000", source="mail-1", at="day 1")
    memory.remember("prospect", "yonas", "budget", "USD 4,000", source="mail-7", at="day 6")
    memory.remember("prospect", "yonas", "budget", "USD 3,000", source="mail-1", at="day 1")
    assert memory.recall("prospect", "yonas")[0].text == "USD 4,000"


def test_one_prospect_never_sees_another(memory):
    memory.remember("prospect", "yonas", "budget", "USD 4,000", source="mail-1", at="day 1")
    assert memory.recall("prospect", "samson") == []


def test_forget_erases_old_versions_too(memory):
    for text in ("USD 3,000", "USD 4,000"):
        memory.remember("prospect", "yonas", "budget", text, source=text, at="day 1")
    assert memory.forget("prospect", "yonas") == 2
    assert memory.recall("prospect", "yonas") == []
    assert memory._db.execute("SELECT DISTINCT text FROM memory").fetchall() == [("",)]


def test_a_name_with_a_capital_is_the_same_person(memory):
    memory.remember("work", "Yonas", "pilot order", "ordered", source="e1", at="2026-12-28T09:00:00Z")
    assert [e.text for e in memory.recall("work", "yonas")] == ["ordered"]
    assert memory.forget("work", "YONAS") == 1
