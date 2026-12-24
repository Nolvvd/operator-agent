# Claims and known gaps

## Claims

| Claim | File that backs it |
|---|---|
| A quote, discount, new template or pilot order cannot run without the owner's approval, and one approval allows one action | `tests/test_policy.py`, `tests/test_registry.py` |
| An opt-out holds after a restart, and beats an approval already given | `tests/test_policy.py` |
| A price or rule change cancels approvals given before it | `tests/test_policy.py` |
| A claim tested on an older product version is blocked | `tests/test_policy.py` |
| Adding a product needs only a new file | `tests/test_registry.py` (loading), `tests/test_team.py` (sold from a brief, with a scripted model) |
| A repeated `start_session`, `deliver` or `stop` gets the first answer and acts once | `tests/test_front_door.py` |
| A message is not sent twice after a crash, a lost answer or a 503, against a pretend world that honours an idempotency key | `tests/test_front_door.py` |
| After a stop, no new write starts, even after a restart | `tests/test_front_door.py` |
| Memory entries keep their source and time, and can be replaced and forgotten | `tests/test_memory.py` |
| After a crash at a mail, calendar or pipeline write, the work goes on without sending or asking the model again | `tests/test_team.py` |
| An approved quote does not leave while an owner's change is unread, and a waiting quote is written and asked again at the new price | `tests/test_team.py` |
| Clear opt-out wordings are caught by code before any model runs | `tests/test_team.py` |
| A price or claim read from the brief is dropped unless the owner's words contain it | `tests/test_team.py` |

All of these use a pretend market and a scripted model. They test the code around the model, not how well a real model sells.

## Known gaps

1. **Undeclared claims.** The gate checks the claims an agent declares. It does not yet notice a claim written in the text and left undeclared.
2. **Prices in words.** The text check finds amounts such as `USD 2,800`, `$2.8k` and `20% off`. It misses "two thousand eight hundred" or "half price".
3. **Evidence paths.** The gate checks the version of a claim. It does not open the Week 2 repository to confirm that the file exists.
4. **World tools without an idempotency key.** If an answer is lost, the outbox marks the message `unsure` and does not repeat it. Nothing checks the world for it yet.
5. **Owner identity.** `owner_decides` trusts the id it is given. The approval queue that calls it must confirm who the owner is.
6. **Rules R9 and R11** are written in `registry/owner.yaml` but nothing enforces them yet. R10 (follow-ups) and R12 (spend) are now in code.
7. **Prices** of USD 3,500 and USD 600 are planning assumptions.
8. **No real model has run yet.** Prompts are untested, and the cost of a run is unknown.
9. **Never run against the real market.** Its tool names and event contents are unknown until a run starts.
10. **`forget` covers the memory table only.** The saved events and `calls.jsonl` still hold the original text.
11. **No binding for the real market.** Until its tool names are known, the agents send nothing there and keep every event open.
12. **Actions the owner should hear about** are noted in memory only. No message goes to the owner yet.
13. **A rule the owner writes in free text** reaches the agents that see the rules. Only prices and "ask me first" are enforced by code.
