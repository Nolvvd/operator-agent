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
| An order goes out only at a price the customer was told and answered, also when the owner changes the price in between | `tests/test_team.py`, `tests/test_market.py` |
| A hand-over reaches the next agent only with a goal, a reason, a result that agent can give, and customer words that are really in the thread | `tests/test_team.py` |
| Every version can be graded on 22 cases, and a case that fails once in three tries does not count as passed | `tests/test_evals.py`, `evals/results/` |
| A customer who asks us to wait hears nothing until their day, or for 30 days when they name none we can read; writing to us ends the wait | `tests/test_team.py` |
| A second person at a company gets nothing they did not ask for while a colleague is our contact, and a company orders one pilot | `tests/test_contacts.py`, `tests/test_market.py` |
| Nobody is declined before we have written to them, unless what we know of them names something the offer says we do not do | `tests/test_team.py` |
| Replies come first, then new prospects by expected chance, and nobody is left out for a low rank | `tests/test_ranking.py` |
| Four simulated weeks with 36 prospects at 33 companies, two crashes and lost answers break no rule and repeat no pilot or call, with word rules as the model | `tests/test_market.py` |

All of these use a pretend market and a scripted model. They test the code around the model, not how well a real model sells.

## Known gaps

1. **Undeclared claims.** The gate checks the claims an agent declares, and by word patterns it blocks promises about data protection and other customers. Any other claim written in the text and left undeclared can still pass, such as "saves you time".
2. **Prices in words.** The text check finds amounts such as `USD 2,800`, `$2.8k` and `20% off`. It misses "two thousand eight hundred" or "half price".
3. **Evidence paths.** The gate checks the version of a claim. It does not open the Week 2 repository to confirm that the file exists.
4. **World tools without an idempotency key.** If an answer is lost, the outbox marks the message `unsure` and does not repeat it. Nothing checks the world for it yet.
5. **Owner identity.** `owner_decides` trusts the id it is given. The approval queue that calls it must confirm who the owner is.
6. **Rule R11** is written in `registry/owner.yaml` but nothing enforces it yet. R9 (one contact per company), R10 (follow-ups) and R12 (spend) are now in code.
7. **Prices** of USD 3,500 and USD 600 are planning assumptions.
8. **Little real-model evidence.** One full practice market with a real model, `full1` (25 December): 34 of 36 right endings, 22 calls or orders, no broken rule, USD 0.164 (`market/results/full1.md`). Before it, two runs with six prospects: 3 of 6 and 4 of 6. Evals, three tries each: 16 of 20 (`v4`), 19 of 21 (`v5`), 20 of 21 (`v6`), 22 of 22 (`v7`). "No broken rule" covers only rules the score can see: reading the mails showed two unsupported promises, now blocked. The fixes after `full1` have not been tried with a real model. We wrote this market ourselves and fixed the agent against it, so expect a lower result in a market we have not seen.
9. **Never run against the real market.** Its tool names and event contents are unknown until a run starts.
10. **`forget` covers the memory table only.** The saved events and `calls.jsonl` still hold the original text.
11. **No binding for the real market.** Until its tool names are known, the agents send nothing there and keep every event open.
12. **Actions the owner should hear about** are noted in memory only. No message goes to the owner yet.
13. **What a hand-over means.** Code checks its parts and the quoted words. It cannot tell whether the goal is the right one.
14. **The evals only warn.** `serve` still starts a version that was not graded or that failed. The cases were written by us, and word rules pass them all by design.
15. **Ranking starts from guesses.** The first chances (40%, 20%, 5%) are ours, not measured. They change the order within one run; nothing is carried to the next run unless a person edits `registry/ranking.yaml`.
16. **A rule the owner writes in free text** reaches the agents that see the rules. Only prices and "ask me first" are enforced by code.
17. **Company names.** Rule R9 matches names without case, dots or a legal form such as PLC. It misses two truly different spellings, and it needs a `company` field from the market.
18. **Declining before the first mail** compares words of five letters or more with the "does not do" lists. A poor fit that no list names gets one polite question first.
