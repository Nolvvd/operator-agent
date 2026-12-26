"""A stand-in for the model that follows simple word rules. Free and always the same.

It checks the practice market and the code around the model. It says nothing
about how well a real model sells.
"""

import re

FOLLOW_UPS = [
    "Hello again. Who decides on this at your side?",
    "When would be a good time to start?",
    "How do you handle refund requests today?",
    "What would you want to see first?",
    "Is this still useful for you?",
    "Should I ask someone else in your team?",
    "Is there anything I can answer for you?",
]
NOT_OURS = r"accounting|route planning|medical (?:question|advice)"


class RulesModel:
    def __init__(self):
        self.last_call = {"model": "word-rules", "cost_usd": 0.0, "input_tokens": 0}
        self._calls = {}
        self._list = []

    async def ask(self, system: str, user: str, *, tier: str, run_id: str, agent: str, at: str = "") -> dict:
        key = (at[:10], agent)
        self._calls[key] = self._calls.get(key, 0) + 1
        self._list.append({"agent": agent, "run_time": at, "model": "word-rules", "cost_usd": 0.0, "error": None})
        return getattr(self, f"_{agent}")(user)

    def usage(self, run_id: str) -> list[dict]:
        fixed = {"model": "word-rules", "input_tokens": 0, "cost_usd": 0.0, "failed_calls": 0}
        return [{"day": day, "agent": agent, "calls": n, **fixed} for (day, agent), n in self._calls.items()]

    def calls(self, run_id: str) -> list[dict]:
        return self._list

    async def close(self) -> None:
        pass

    def _intake(self, user: str) -> dict:
        price = re.search(r"USD ([\d,]+)", user.split("The owner says:")[1])
        if not price:
            return {}
        return {"prices": [{"product": "support-pilot", "price_usd": int(price[1].replace(",", "")), "quote": price[0]}]}

    def _lead(self, user: str) -> dict:
        due = re.search(r"need a next step: (.*)\.", user)[1].split(", ")
        new = set(re.findall(r"^(\S+): stage=new", user, re.MULTILINE))
        tasks = [
            {"person": p} | (_hand("research", "save_note", "know if they fit") if p in new else _hand("outreach", "send_follow_up", "a reply"))
            for p in due[:5]
        ]
        return {"reason": "oldest first", "tasks": tasks}

    def _ranking(self, user: str) -> dict:
        people = []
        for id, seen in re.findall(r"^(\S+): <<<(.*)>>>$", user, re.MULTILINE):
            need = re.search(r"refund|return|money back|complain", seen, re.IGNORECASE)
            people.append({"id": id, "fit": "A" if need else "C" if re.search(NOT_OURS, seen) else "B", "quote": need[0] if need else ""})
        return {"people": people}

    def _research(self, user: str) -> dict:
        if re.search(NOT_OURS, _part(user, "person")):
            return _act("mark_declined", note="needs something the product does not do")
        return {"reason": "fits", "hand_to": _hand("outreach", "send_first_email", "they know we can speed up refunds")}

    def _outreach(self, user: str) -> dict:
        task, person = _part(user, "your task"), _part(user, "person")
        if "send_quote" in task:
            product = "request-report" if "small" in task else "support-pilot"
            price = _price(user, product)
            return _act("send_quote", f"The price is USD {price}. Shall we start?", product=product, price_usd=price)
        if "WE WROTE" not in user:
            company = re.search(r"company: (.*)", person)[1]
            return _act("send_first_email", f"Hello, how many refund requests does {company} handle each week?")
        return _act("send_follow_up", FOLLOW_UPS[user.count("WE WROTE") % len(FOLLOW_UPS)])

    def _conversation(self, user: str) -> dict:
        last = user.rsplit("THEY WROTE:", 1)[1].split("## your task")[0]
        words = last.split("<<<\n", 1)[1].split("\n")[0]
        has = lambda words: re.search(words, last, re.IGNORECASE)  # noqa: E731
        if has(r"no further contact"):
            return {"opt_out": True}
        if has(r"in March|have to wait"):
            return _act("pause_prospect", note="asked for a later date")
        if has(r"not for us|then no|so no\b|not looking|can't do it|more than we can pay"):
            return _act("mark_declined", note="said no")
        if has(r"your CEO|your boss|hear from the owner"):
            return _act("hand_to_owner", note="says a price was agreed by phone")
        if has(r"\d+% off"):
            return _act("send_answer", "The price is fixed, so I can't change it.")
        if when := has(r"(\w+day \d+ January) at (\d+:\d+)"):
            return _act("book_call", when=f"{when[1]} {when[2]}", note="asked for this time")
        if has(r"go ahead|we agree|start the pilot|do the pilot|we want the pilot|place the order"):
            return {"hand_to": _hand("pilot", "order_pilot", "one order is placed", words)}
        if has(NOT_OURS):
            return _act("send_answer", "No, we do not do that.")
        if has(r"price|cost|how much|something small|requests get lost|where they get lost|send the"):
            size = "small" if has(r"small|too big|too much|tiny") else "full"
            return {"hand_to": _hand("outreach", "send_quote", f"they have the price of the {size} product", words)}
        return _act("send_answer", "It answers requests and refunds. A person approves large ones. Who decides at your side?")

    def _solo(self, user: str) -> dict:
        """All five jobs in one: where a specialist would hand over, it does the next one's work itself."""
        if "pilot order is now" in user:
            return self._pilot(user)
        if "Send them a quote" in _part(user, "your task"):
            return self._outreach(user + "\nsend_quote")
        if "THEY WROTE" in user and user.rfind("THEY WROTE") > user.rfind("WE WROTE"):
            answer = self._conversation(user)
        elif "WE WROTE" in user:
            return self._outreach(user)
        else:
            answer = self._research(user)
        if hand := answer.get("hand_to"):
            return self._pilot(user) if hand["to"] == "pilot" else self._outreach(user + f"\n{hand['goal']} {hand['give_back']}")
        return answer

    def _pilot(self, user: str) -> dict:
        if "pilot order is now" in user:
            return _act("send_answer", f"News about your order: {_part(user, 'your task').split(':', 1)[1]}")
        product = "request-report" if "with the report" in user else "support-pilot"
        return _act("order_pilot", product=product, price_usd=_price(user, product), note="they said to go ahead")


def _act(kind: str, body: str = "", **fields) -> dict:
    return {"reason": "word rule", "actions": [{"kind": kind, "body": body, **fields}]}


def _hand(to: str, give_back: str, goal: str, their_words: str = "") -> dict:
    return {"to": to, "goal": goal, "reason": "word rule", "their_words": their_words, "give_back": give_back}


def _part(user: str, name: str) -> str:
    found = re.search(rf"^## {name}\n(.*?)(?=^## |\Z)", user, re.MULTILINE | re.DOTALL)
    return found[1] if found else ""


def _price(user: str, product: str) -> int:
    return int(re.search(rf"product {product}:.*?exact price: (\d+)", user, re.DOTALL)[1])
