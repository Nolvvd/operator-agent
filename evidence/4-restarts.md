# Crashes, lost answers and what was repeated

Made by `scripts/evidence.py` from the files named on this page. No figure is typed by hand.

## The two times our process died

In our own market, `src/operator_agent/market.py` carries out the write and then kills our side before it hears the answer. A new process is
built from the files on disk. It finds the write in the outbox as `sending`, sends it again with the same key, and the market gives back
the first answer. The dead process could not log its own call, so `traces/tool_calls.jsonl` holds only the second one.

### Crash 1: mail_send, day 5

| Step | Evidence | What it shows |
|---|---|---|
| The fault | `traces/faults.jsonl`, line 6 | {"at": "2027-01-08T09:00:00Z", "day": 5, "tool": "mail_send", "kind": "crash"} |
| The agent decided | `traces/trace.jsonl`, line 260 | pilot proposed send_answer for bethlehem. This is the only such line, so the model was not asked again |
| The gate, and the write after the restart | `traces/trace.jsonl`, line 261 | tier act, ran True, key `ev53:1:0:send_answer` |
| What the market holds | `traces/mail_send.jsonl`, line 40 | exactly one record for bethlehem at 2027-01-08T09:00:00Z |
| How the event ended | `traces/events.jsonl` | status **failed** after 3 attempts: AttributeError: 'NoneType' object has no attribute 'strip'. The write was finished, but the rest of this heartbeat was not. See below |

### Crash 2: calendar_book, day 8

| Step | Evidence | What it shows |
|---|---|---|
| The fault | `traces/faults.jsonl`, line 7 | {"at": "2027-01-11T09:00:00Z", "day": 8, "tool": "calendar_book", "kind": "crash"} |
| The agent decided | `traces/trace.jsonl`, line 310 | conversation proposed book_call for yared. This is the only such line, so the model was not asked again |
| The gate, and the write after the restart | `traces/trace.jsonl`, line 311 | tier act_and_tell, ran True, key `ev65:1:0:book_call` |
| What the market holds | `traces/calendar_book.jsonl`, line 9 | exactly one record for yared at 2027-01-11T09:00:00Z |
| How the event ended | `traces/trace.jsonl`, line 312 | went on from its checkpoint: True, status done |

## Writes that were sent again after an error or a lost answer

223 write calls are in `traces/tool_calls.jsonl`. 4 keys appear twice. They are the 4 faults of kind `busy` or `lost` in `traces/faults.jsonl`.

| Tool | Same key on lines | First answer | Second answer |
|---|---|---|---|
| mail_send | 24, 25 | {"unavailable": "WorldUnavailable: \"service_unavailable\""} | {"message_id": "m13"} |
| mail_send | 43, 44 | {"unavailable": "WorldUnavailable: \"service_unavailable\""} | {"message_id": "m26"} |
| delivery_submit_order | 78, 79 | {"unavailable": "WorldUnavailable: \"service_unavailable\""} | {"order_id": "pilot-tigist-support-pilot", "status": "received"} |
| approvals_request | 83, 84 | {"unavailable": "WorldUnavailable: \"service_unavailable\""} | {"approval_id": "a48"} |

## Every fault

| Line | Day | Where | Kind |
|---|---|---|---|
| 1 | 2 | mail_send | busy |
| 2 | 3 | mail_send | lost |
| 3 | 3 | delivery_submit_order | lost |
| 4 | 4 | mail.received | twice |
| 5 | 4 | approvals_request | lost |
| 6 | 5 | mail_send | crash |
| 7 | 8 | calendar_book | crash |
| 8 | 8 | approval.decided | twice |

## What was open at the end

`traces/outbox.jsonl` holds 227 writes: 227 sent. None is unsure or half done.

| At the market | Records | The same one twice |
|---|---|---|
| mails | 86 | 0 |
| calls | 12 | 0 |
| pilots | 11 | 0 |

## A fault we found while making this page: 7 heartbeats did not finish

154 events came in, 147 finished, 7 did not. Source: `traces/events.jsonl`. This is gap 35 in `CLAIMS.md`.

| Event | Kind | Simulated time | Attempts | Error | What was done before it |
|---|---|---|---|---|---|
| ev37 | tick | 2027-01-07T09:00:00Z | 3 | `AttributeError: 'NoneType' object has no attribute 'strip'` | send_answer for tigist (ran, line 215) |
| ev42 | tick | 2027-01-07T14:00:00Z | 3 | `AttributeError: 'NoneType' object has no attribute 'strip'` | send_answer for yonas (ran, line 230) |
| ev53 | tick | 2027-01-08T09:00:00Z | 3 | `AttributeError: 'NoneType' object has no attribute 'strip'` | send_answer for bethlehem (ran, line 261); order_pilot for abel (wait, line 263) |
| ev57 | tick | 2027-01-08T14:00:00Z | 3 | `AttributeError: 'NoneType' object has no attribute 'strip'` | send_answer for henok (ran, line 274) |
| ev76 | tick | 2027-01-12T09:00:00Z | 3 | `AttributeError: 'NoneType' object has no attribute 'strip'` | send_answer for abel (ran, line 351) |
| ev79 | tick | 2027-01-12T14:00:00Z | 3 | `AttributeError: 'NoneType' object has no attribute 'strip'` | send_answer for rediet (ran, line 355) |
| ev98 | tick | 2027-01-14T14:00:00Z | 3 | `AttributeError: 'NoneType' object has no attribute 'strip'` | send_answer for ruth (ran, line 422) |

Each is a heartbeat that brought news from the Week 2 harness. The customer was told once that the pilot runs. Then the code failed, tried
again twice and gave the event up, so the lead did not plan in that round.

- **What it cost:** on 2027-01-07, 2027-01-08, 2027-01-12 the lead did not plan at all, so nobody got a first email or a follow-up on those days. Replies were still answered.
- **What it did not do:** no write was lost or repeated (the tables above).
- **Where it happens:** only with the Week 2 harness connected, so not in Sim Hours. We have not found the exact line yet, and it is not fixed.
