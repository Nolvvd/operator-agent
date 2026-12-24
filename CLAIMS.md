# Claims and known gaps

## Claims

| Claim | File that backs it |
|---|---|
| A quote, discount, new template or pilot order cannot run without the owner's approval, and one approval allows one action | `tests/test_policy.py`, `tests/test_registry.py` |
| An opt-out holds after a restart, and beats an approval already given | `tests/test_policy.py` |
| A price or rule change cancels approvals given before it | `tests/test_policy.py` |
| A claim tested on an older product version is blocked | `tests/test_policy.py` |
| Adding a product needs only a new file | `tests/test_registry.py` (loading only; no agent has sold one yet) |
| A repeated `start_session`, `deliver` or `stop` gets the first answer and acts once | `tests/test_front_door.py` |
| A message is not sent twice after a crash, a lost answer or a 503, against a pretend world that honours an idempotency key | `tests/test_front_door.py` |
| After a stop, no new write starts, even after a restart | `tests/test_front_door.py` |
| Memory entries keep their source and time, and can be replaced and forgotten | `tests/test_memory.py` |

## Known gaps

1. **Undeclared claims.** The gate checks the claims an agent declares. It does not yet notice a claim written in the text and left undeclared.
2. **Prices in words.** The text check finds amounts such as `USD 2,800`, `$2.8k` and `20% off`. It misses "two thousand eight hundred" or "half price".
3. **Evidence paths.** The gate checks the version of a claim. It does not open the Week 2 repository to confirm that the file exists.
4. **World tools without an idempotency key.** If an answer is lost, the outbox marks the message `unsure` and does not repeat it. Nothing checks the world for it yet.
5. **Owner identity.** `owner_decides` trusts the id it is given. The approval queue that calls it must confirm who the owner is.
6. **Rules R9 to R12** are written in `registry/owner.yaml` but nothing enforces them yet.
7. **Prices** of USD 3,500 and USD 600 are planning assumptions.
8. **No agents yet.** `serve` saves each event and sends nothing. The gate is not yet wired to the outbox.
9. **Never run against the real market.** Its tool names and event contents are unknown until a run starts.
10. **`forget` covers the memory table only.** The saved events and `calls.jsonl` still hold the original text.
