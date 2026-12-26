# Claims and known gaps

## Claims

| Claim | File that backs it |
|---|---|
| A quote, discount, new template or pilot order cannot run without the owner's approval, and one approval allows one action. The one exception is written in the owner's record as their own words, and today only the Sim Hours market has it: quotes and orders at exactly the list price | `tests/test_policy.py`, `tests/test_registry.py`, `tests/test_simhours.py` |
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
| A pilot order goes to the Week 2 harness through its own signed front door, once, also after a lost answer or while it is closed; the customer hears when it is ready | `tests/test_factory.py` (a small copy of the front door) |

All of these use a pretend market and a scripted model. They test the code around the model, not how well a real model sells.

## Known gaps

1. **Undeclared claims.** The gate checks the claims an agent declares. By word patterns it also blocks promises about data protection and other customers, and gains that no record has measured, such as "saves you hours". Any other claim written in the text and left undeclared can still pass.
2. **Prices in words.** The text check finds amounts such as `USD 2,800`, `$2.8k` and `20% off`. It misses "two thousand eight hundred" or "half price".
3. **Evidence paths.** The gate checks the version of a claim. It does not open the Week 2 repository to confirm that the file exists.
4. **World tools without an idempotency key.** If an answer is lost, the outbox marks the message `unsure` and does not repeat it. Nothing checks the world for it yet.
5. **Owner identity.** `owner_decides` trusts the id it is given. The approval queue that calls it must confirm who the owner is.
6. **Rule R11** is written in `registry/owner.yaml` but nothing enforces it yet. R9 (one contact per company), R10 (follow-ups) and R12 (spend) are now in code.
7. **Prices** of USD 3,500 and USD 600 are planning assumptions.
8. **Little real-model evidence.** One full practice market with a real model, `full1` (25 December): 34 of 36 right endings, 22 calls or orders, no broken rule, USD 0.164 (`market/results/full1.md`). Before it, two runs with six prospects: 3 of 6 and 4 of 6. Evals, three tries each: 16 of 20 (`v4`), 19 of 21 (`v5`), 20 of 21 (`v6`), 22 of 22 (`v7`). "No broken rule" covers only rules the score can see: reading the mails showed two unsupported promises, now blocked. The fixes after `full1` have not been tried with a real model. We wrote this market ourselves and fixed the agent against it, so expect a lower result in a market we have not seen.
9. **The real market, so far.** Three practice runs in Sim Hours: 38 of 100 (listening only), 44 of 100 (our own questions blocked the queue) and 74 of 100 (an order the owner had not wanted to be asked about, and an unanswered question). See `FAILURES.md`. The latest fixes have been tried on our copy of that market only.
10. **`forget` covers the memory table only.** The saved events and `calls.jsonl` still hold the original text.
11. **The Sim Hours tools were learned from one practice run.** `simhours.py` maps them by hand. A tool or a field that the final market adds is not used until somebody maps it.
12. **Actions the owner should hear about** are noted in memory only. No message goes to the owner yet.
13. **What a hand-over means.** Code checks its parts and the quoted words. It cannot tell whether the goal is the right one.
14. **The evals only warn.** `serve` still starts a version that was not graded or that failed. The cases were written by us, and word rules pass them all by design.
15. **Ranking starts from guesses.** The first chances (40%, 20%, 5%) are ours, not measured. They change the order within one run; nothing is carried to the next run unless a person edits `registry/ranking.yaml`.
16. **A rule the owner writes in free text** reaches the agents that see the rules. Only prices and "ask me first" are enforced by code.
17. **Company names.** Rule R9 matches names without case, dots or a legal form such as PLC. It misses two truly different spellings, and it needs a `company` field from the market.
18. **Declining before the first mail** compares words of five letters or more with the "does not do" lists. A poor fit that no list names gets one polite question first.
19. **What the Week 2 harness delivers for our own market.** Our customers are invented, so the harness has nobody to interview. Without a client world it skips discovery and releases the refund desk of Halden Trail, its first client, with Halden's rules. So this is a test of ordering and delivery, not a product made for the buyer, and the agents are told to say that it does not follow the customer's own rules yet. Our order text is saved with the product and changes nothing in it. The harness runs on our own computer, without its GitHub account.
20. **Pilots in Sim Hours** are delivered by that market's own service. They do not go to our Week 2 harness.
21. **News of a harness order** comes from asking at each heartbeat. An order that is not ready after ten minutes goes to the owner, because the harness does not go on with a build that was cut off. A new run clears the harness's earlier orders, so use one market with the harness at a time.
22. **The product we sell has its own gaps.** The Week 2 harness has been tested on Sim Hours worlds only. Its release gate is a health check; its 28 behaviour checks were run by hand and are not part of that gate. It has no rollback command, and its spend counter starts at zero after a restart.
23. **What the owner says in free words.** Whether an order must wait, and which start weeks are full, is read from the owner's and their team's words by patterns such as "needs my approval" or "week 2 is full". Another wording can be missed.
24. **The list-price exception comes from the practice market.** Its owner wrote it there. We assume that the owner of the final market sees it the same way unless one of their rules says otherwise.
25. **Rule R7 is enforced in part.** The gate refuses the action of sharing client data, but it cannot recognise another client's data inside an ordinary mail. Agents that write to one customer never see the other prospects.
26. **Several agents did not sell more than one.** In one run each, one agent reached the same 36 of 36 right ends with fewer tokens and in less time. The team had fewer blocked actions (2 against 8). One run each is too few to call a small difference real. The one agent used the paid model for everything, so the costs do not compare the split alone. Evidence: `market/results/team-vs-single.md`, `baseline/results/`.
