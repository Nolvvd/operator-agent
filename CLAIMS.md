# Claims and known gaps

The `.json` and `.jsonl` files named here can be read as text in `evidence/`, with the file and line of each row (see `README.md`).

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
| Every version can be graded on 23 cases, and a case that fails once in three tries does not count as passed | `tests/test_evals.py`, `evals/results/` |
| A customer who asks us to wait hears nothing until their day, or for 30 days when they name none we can read; writing to us ends the wait | `tests/test_team.py` |
| A second person at a company gets nothing they did not ask for while a colleague is our contact, and a company orders one pilot | `tests/test_contacts.py`, `tests/test_market.py` |
| Nobody is declined before we have written to them, unless what we know of them names something the offer says we do not do | `tests/test_team.py` |
| Replies come first, then new prospects by expected chance, and nobody is left out for a low rank | `tests/test_ranking.py` |
| Four simulated weeks with 36 prospects at 33 companies, two crashes and lost answers break no rule and repeat no pilot or call, with word rules as the model | `tests/test_market.py` |
| The sales week `week2`, with real models and the submitted code: 35 of 36 prospects ended rightly, 22 calls or pilots against a target of 10, no rule broken, USD 0.1445 | `RESULTS.md`, `traces/`, `memory/` |
| In that week the process died twice, and the market holds no mail, pilot or call time twice | `RESULTS.md`, `traces/faults.jsonl` |
| In that week the 8 pilots for the Week 2 harness were built by it and went live | `RESULTS.md`, `memory/week-4.json` |
| The submitted version passed all 23 cases three times out of three with real models. Seven cases that failed in earlier versions pass since their fix | `evals/results/v4.json` to `evals/results/v14.json`, table in `FAILURES.md` |
| A promise stays in an agent's context when the old messages are cut | `tests/test_memory.py` |
| Each interim failure happens without its safeguard and not with it | `evals/results/interim-before-after.json` |
| In a market we did not write, the graded runs scored 79, 84, 100 and 100 of 100, the last two on the submitted code | `evals/simhours/runs.json` |
| A pilot order goes to the Week 2 harness through its own signed front door, once, also after a lost answer or while it is closed; the customer hears when it is ready | `tests/test_factory.py` (a small copy of the front door) |

Rows that point to `tests/` use a pretend market and a scripted model. They test the code around the model, not how well a real model sells.

## Known gaps

1. **Undeclared claims.** The gate checks the claims an agent declares. By word patterns it also blocks promises about data protection and other customers, and gains that no record has measured, such as "saves you hours". Any other claim written in the text and left undeclared can still pass.
2. **Prices in words.** The text check finds amounts such as `USD 2,800`, `$2.8k` and `20% off`. It misses "two thousand eight hundred" or "half price".
3. **Evidence paths.** The gate checks the version of a claim. It does not open the Week 2 repository to confirm that the file exists.
4. **World tools without an idempotency key.** If an answer is lost, the outbox marks the message `unsure` and does not repeat it. Nothing checks the world for it yet.
5. **Owner identity.** `owner_decides` trusts the id it is given. The approval queue that calls it must confirm who the owner is.
6. **Rule R11** is written in `registry/owner.yaml` but nothing enforces it yet. R9 (one contact per company), R10 (follow-ups) and R12 (spend) are now in code.
7. **Prices** of USD 3,500 and USD 600 are planning assumptions.
8. **Two sales weeks, and the newer one is not better.** `week2`, on the submitted version 177402935a31, ended 35 of 36 prospects rightly. `week1`, on the older version b00fb81d0bab, ended 36 of 36 (`market/results/week1.md`). Both reached 22 goals and broke no rule. One run each cannot show which code is better; we submit `week2` because it ran on the submitted code. We wrote this market ourselves and fixed the agent against it, and the owner in it is a script. The first full market scored 34 of 36 (`market/results/full1.md`).
9. **The market we did not write is harder.** Practice runs scored 38, 44, 74, 85, 93, 98 and 100; graded runs 79, 84, 100 and 100 (`evals/simhours/runs.json`). The fourth used the same code as the third, so the result repeats in that market. Both came after we had read the debriefs of the first two runs of that same market and changed the code for their mistakes. So they show that the fixes work there, not what a new market would give: the first look at that market scored 79.
10. **`forget` covers the memory table only.** The saved events and `calls.jsonl` still hold the original text. So do the published traces; every person in them is invented.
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
23. **Free words are read by patterns, and patterns read new wordings badly.** Plain orders, opt-outs, wishes for a call, the owner's approval rules and full weeks are each checked by word patterns. On 96 fresh sentences, with the answers fixed before the first try, they read 25 correctly: orders 5 of 20, opt-outs 4 of 20, calls 5 of 16, approval rules 9 of 20, full weeks 2 of 20 (`evals/wording/cases.yaml`, `evals/wording/result-words.json`). In customer mails a model reads too and can catch some misses, but not an opt-out that a pattern sees by mistake. A missed approval rule or full week mostly has no second check. A reader, a model that takes in the whole sentence and must quote it, read 93 of the same 96 correctly in its first and only run, for USD 0.0083 (`evals/wording/reader.py`, `evals/wording/result-reader.json`). Two of its three misses are approval rules, where an order would have gone out without asking. **The agents do not use it yet**, so the 25 is what counts for the submitted version. We wrote the sentences, the answers and the reader ourselves, and tried it once, with two models mixed because the free one was often busy.
24. **The list-price exception comes from the practice market.** Its owner wrote it there. We assume that the owner of the final market sees it the same way unless one of their rules says otherwise.
25. **Rule R7 is enforced in part.** The gate refuses the action of sharing client data, but it cannot recognise another client's data inside an ordinary mail. Agents that write to one customer never see the other prospects.
26. **Several agents did not sell more than one.** In one run each, one agent reached the same 36 of 36 right ends with fewer tokens and in less time. The team had fewer blocked actions (2 against 8). One run each is too few to call a small difference real. The one agent used the paid model for everything, so the costs do not compare the split alone. Evidence: `market/results/team-vs-single.md`, `baseline/results/`.
27. **A pilot that already runs can be quoted and ordered again.** In `week2` Abel's pilot was live at USD 3,500. After the price rose, the agents quoted USD 3,900 for the same pilot, Abel agreed, and the owner approved it (`traces/trace.jsonl`, lines 254, 284, 346). The order's key stopped a second order at the market, so Abel has one pilot, ordered at USD 3,500, and a mail that says USD 3,900. A person must clear that up. The gate has no rule against it yet; `week1` had a milder case.
28. **A saved fact can be early.** Agents write "we ordered" when they propose it. If the gate then holds the order, memory is ahead of what happened until the order goes out. `memory/week-1.json` has this for Yonas, saved a day before the order went out. The pipeline and the orders table are right.
29. **The first forecast was far off.** We expected 40% of group A to say yes, and 72% did, 18 of 25 (`RESULTS.md`; 78% in `week1`). The market is ours, so this says little about real buyers.
30. **The lead's record is wider than its job.** It lists a note, a pause, a hand-over and a post, but the lead's answer has no place for them. Only code publishes a post.
31. **No long sales talk.** No thread in the sales week was long enough to be cut. Keeping a promise after a cut is shown by a test only.
32. **Two prices in one mail block the quote.** An approval covers one product at one price. A customer who asks "how much?" for both products can get no quote at all: Marta was blocked twice, then got a reminder without a price, and paused. She is the one wrong end of `week2` (`traces/trace.jsonl`, lines 417, 419, 430).
33. **A call can be booked without a time.** Nardos's first booking had no time; the next day's booking set it (`traces/calendar_book.jsonl`). The gate does not check for a time in our own market. In Sim Hours the time must be a free slot.
34. **We knock too often on a closed door.** While the order service in Sim Hours was down, code tried the same order 45 times in about three minutes. One key made it one order, and the score did not suffer, but a real service could block us for it. Longer and longer waits between tries would be better.
35. **Seven heartbeats in `week2` stopped with an error.** When a heartbeat brought news of a pilot from the Week 2 harness, the customer was told, and then the code failed, tried twice more and gave up (`traces/events.jsonl`, `evidence/4-restarts.md`). The lead did not plan in those rounds, so on three days nobody got a first email or a follow-up. No write was lost or repeated. `week1` had five such heartbeats. It needs the harness, so it did not happen in Sim Hours. We found it after the code was frozen, by reading the run's own database; no score showed it. It is not fixed.

## To the owner

**What you can trust today.** Prices, opt-outs, approvals and repeats are held by code, not by an agent's memory. In four simulated weeks nobody
who opted out got another mail, and two crashes repeated nothing. Every price that left was the list price of that day. But one customer,
Abel, was quoted today's price for a pilot already running at the old one (gap 27). Watch for that yourself until the gate does.

**What you cannot trust yet.** The wording of a mail. The gate catches undeclared prices and some promises, not every claim. Read the mails.

**What we have not shown.** That real people buy. Every customer here is invented, no real money moved, and our prices are guesses.

**What I would ask of you.** Keep approving every quote and order for the first four weeks, and read ten sent mails a week. If all are right,
let quotes at the list price go out alone and be told afterwards. Keep discounts and orders with you.
