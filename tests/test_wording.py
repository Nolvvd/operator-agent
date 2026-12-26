"""The reader's own checks, without a model: what code does with a form that a model filled in."""

import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "evals" / "wording"))
from reader import ReadMail, ReadRule, ReadWeeks, read


class Scripted:
    def __init__(self, *answers: dict):
        self.answers, self.asked = list(answers), []

    async def ask(self, system: str, user: str, **_) -> dict:
        self.asked.append(user)
        return self.answers.pop(0)


def test_a_quote_that_is_not_in_the_mail_is_sent_back_once_and_then_nothing_is_believed():
    invented = {"order": "now", "quote": "we order ten pilots"}
    model = Scripted(invented, {"order": "now", "quote": "Count us in"})
    assert asyncio.run(read(model, ReadMail, "Count us in for the pilot.")).order == "now"
    assert "word for word" in model.asked[1]
    assert asyncio.run(read(Scripted(invented, invented), ReadMail, "Count us in for the pilot.")) is None


@pytest.mark.parametrize(
    "form, people, waits",
    [
        ({"wait": "yes", "max_people": 9}, 9, True),
        ({"wait": "yes", "max_people": 9}, 10, False),
        ({"wait": "yes", "max_people": 9}, None, True),  # a size we do not know may be small
        ({"wait": "yes", "min_people": 50}, 49, False),
        ({"wait": "yes", "above_usd": 5000}, 6, False),
        ({"wait": "yes"}, 600, True),
        ({"wait": "unclear"}, 600, True),
        ({"wait": "no"}, 6, False),
    ],
)
def test_code_works_out_which_orders_wait(form, people, waits):
    assert ReadRule(**form).must_wait(4000, people) is waits


@pytest.mark.parametrize(
    "form, closed",
    [({"closed": [2]}, [2]), ({"closed_before": 3}, [1, 2]), ({"closed_after": 4}, [5, 6]), ({"only_open": [2]}, [1, 3, 4, 5, 6]), ({}, [])],
)
def test_code_works_out_the_closed_weeks(form, closed):
    assert [week for week in range(1, 7) if ReadWeeks(**form).is_closed(week)] == closed
