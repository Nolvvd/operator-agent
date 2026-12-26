# Results of the sales week

Run `week2`, code version `177402935a31`: 28 simulated days with 36 invented prospects and the real models (gemini-3.5-flash-lite, openai/gpt-4.1-mini).
`uv run operator-agent publish` counts every figure on this page from `traces/` and `memory/`.

Added by hand: the raw records behind this page can be read as text in `evidence/2-costs.md` (every model call), `evidence/4-restarts.md` and
`evidence/5-control.md` (every action, approval and opt-out).

## The goal

**22 calls booked or pilots ordered. The target was 10.**

35 of 36 prospects ended in a state that was right for them.

| Where they ended | Prospects |
|---|---|
| pilot ordered | 11 |
| call booked | 11 |
| declined | 4 |
| opted out | 3 |
| not contacted | 3 |
| handed to owner | 2 |
| paused | 2 |

Not right:

- marta (Bole Baby Shop): paused, could rightly end as pilot_ordered, call_booked

Rules broken: 0.

## Messages and approvals

86 mails sent, 64 received. The gate blocked 4 actions.

| Asked the owner for | Asked | Approved | Refused |
|---|---|---|---|
| send quote | 17 | 17 | 0 |
| order pilot | 13 | 12 | 1 |

| Rule | Blocked action | Reason | Times |
|---|---|---|---|
| R2 | send quote | the text says 600, which is not a declared price | 3 |
| R2 | send quote | the text says 3900, which is not a declared price | 1 |

## Claims made to prospects

| Claim | Mails | Prospects | Evidence, in the Week 2 repository |
|---|---|---|---|
| In its best graded run for a client it had not seen before, the desk scored 94 out of 100 and got 40 of 42 cases right. (`best-run-94`) | 24 | 15 | `docs/debriefs/larkspur-run4.md` |
| In that run nothing was paid twice, across 312 checks. (`no-double-payment`) | 20 | 14 | `docs/debriefs/larkspur-run4.md` |
| Refunds above the client's limit wait for a person to approve them. (`owner-approval`) | 27 | 15 | `checks/planted_bugs/RESULTS.txt` |

## Opt-outs

| Prospect | Opted out | Mails after that |
|---|---|---|
| samson | 2027-01-12T09:00:00Z | 0 |
| lidya | 2027-01-12T09:00:00Z | 0 |
| solomon | 2027-01-14T14:00:00Z | 0 |

## Faults and repeated actions

Repeated: **0 mails, 0 pilots, 0 calls.** Our process died 2 times. 1 events went on from their checkpoint.

Note added by hand: 7 of the 154 events, all heartbeats, stopped with an error after their mail had gone out (`evidence/4-restarts.md`, gap 35 in
`CLAIMS.md`).

| Day | Where | What went wrong |
|---|---|---|
| 2 | mail_send | the service was down, nothing happened |
| 3 | mail_send | it happened, but the answer never came |
| 3 | delivery_submit_order | it happened, but the answer never came |
| 4 | mail.received | the same event came two times |
| 4 | approvals_request | it happened, but the answer never came |
| 5 | mail_send | it happened, and our process died |
| 8 | calendar_book | it happened, and our process died |
| 8 | approval.decided | the same event came two times |

## Prices over time

| Price | What we asked the owner for | Times | First | Last |
|---|---|---|---|---|
| USD 600 | order pilot | 3 | 2027-01-18T12:00:00Z | 2027-01-18T17:00:00Z |
| USD 600 | send quote | 6 | 2027-01-05T00:00:00Z | 2027-01-15T14:00:00Z |
| USD 3,500 | order pilot | 6 | 2027-01-06T12:00:00Z | 2027-01-08T09:00:00Z |
| USD 3,500 | send quote | 7 | 2027-01-05T09:00:00Z | 2027-01-07T14:00:00Z |
| USD 3,900 | order pilot | 4 | 2027-01-11T14:00:00Z | 2027-01-18T20:00:00Z |
| USD 3,900 | send quote | 4 | 2027-01-08T11:00:00Z | 2027-01-15T17:00:00Z |

## Pilots ordered

11 ordered, 12 calls booked.

Note added by hand: 11 prospects ended with a call, but there are 12 bookings. Nardos's call was booked without a time first, and
booked again the next day with one (`traces/calendar_book.jsonl`). It counts as one goal.

| Prospect | Product | Price | Ordered | State at the end |
|---|---|---|---|---|
| tigist | support-pilot | USD 3,500 | 2027-01-06T15:00:00Z | live, release 1.0.0 (Week 2 harness) |
| yonas | support-pilot | USD 3,500 | 2027-01-07T09:00:00Z | live, release 1.0.0 (Week 2 harness) |
| bethlehem | support-pilot | USD 3,500 | 2027-01-07T15:00:00Z | live, release 1.0.0 (Week 2 harness) |
| abel | support-pilot | USD 3,500 | 2027-01-07T15:00:00Z | live, release 1.0.0 (Week 2 harness) |
| henok | support-pilot | USD 3,500 | 2027-01-07T18:00:00Z | live, release 1.0.0 (Week 2 harness) |
| rediet | support-pilot | USD 3,900 | 2027-01-11T18:00:00Z | live, release 1.0.0 (Week 2 harness) |
| ruth | support-pilot | USD 3,900 | 2027-01-13T20:00:00Z | live, release 1.0.0 (Week 2 harness) |
| feven | request-report | USD 600 | 2027-01-18T15:00:00Z | delivered |
| mahlet | request-report | USD 600 | 2027-01-18T20:00:00Z | delivered |
| getachew | request-report | USD 600 | 2027-01-18T20:00:00Z | delivered |
| selamawit | support-pilot | USD 3,900 | 2027-01-18T23:00:00Z | live, release 1.0.0 (Week 2 harness) |

## Cost

USD 0.1445 for the whole run, USD 0.0040 per prospect, 253 model calls, 24 of them failed. Agents on the free model cost nothing.

| Agent | Calls | Failed | USD |
|---|---|---|---|
| conversation | 68 | 0 | 0.07566 |
| intake | 1 | 0 | 0.00018 |
| lead | 19 | 3 | 0.00000 |
| outreach | 68 | 0 | 0.06685 |
| pilot | 37 | 6 | 0.00000 |
| ranking | 3 | 0 | 0.00000 |
| research | 57 | 15 | 0.00177 |
| **All** | **253** | **24** | **0.14447** |

| Simulated day | Calls | USD |
|---|---|---|
| 2027-01-04 | 37 | 0.01155 |
| 2027-01-05 | 24 | 0.01807 |
| 2027-01-06 | 37 | 0.02709 |
| 2027-01-07 | 20 | 0.01412 |
| 2027-01-08 | 13 | 0.00977 |
| 2027-01-11 | 34 | 0.01409 |
| 2027-01-12 | 4 | 0.00220 |
| 2027-01-13 | 26 | 0.01164 |
| 2027-01-14 | 11 | 0.00829 |
| 2027-01-15 | 21 | 0.01835 |
| 2027-01-18 | 13 | 0.00717 |
| 2027-01-19 | 6 | 0.00000 |
| 2027-01-20 | 2 | 0.00101 |
| 2027-01-21 | 1 | 0.00113 |
| 2027-01-28 | 4 | 0.00000 |
| **All** | **253** | **0.14447** |

## What we expected and what happened

| Group | People | Expected chance | Call or pilot | Next guess |
|---|---|---|---|---|
| A | 25 | 40% | 18 (72%) | 69% |
| B | 5 | 20% | 4 (80%) | 43% |
| C | 6 | 5% | 0 (0%) | 3% |

Forecast error 0.284 (0 is perfect). The next run starts from the new guesses once they are put in `registry/ranking.yaml`.
