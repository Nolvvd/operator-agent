# Traces of the sales week

Run `week2`, code version `177402935a31`. Everything stayed in the sandbox.

| File | What it holds |
|---|---|
| `trace.jsonl` | Every step: 204 agent answers with their whole context, 168 actions with the gate's tier and reason, 147 finished events, 36 forecasts |
| `mail_send.jsonl` | Mails we sent |
| `inbox.jsonl` | Mails they sent |
| `approvals_request.jsonl` | What we asked the owner |
| `owner_decisions.jsonl` | What the owner decided |
| `calendar_book.jsonl` | Calls booked |
| `delivery_submit_order.jsonl` | Pilots ordered |
| `pipeline_update.jsonl` | Stages written to the pipeline |
| `faults.jsonl` | Faults the market threw at us |
| `model_calls.jsonl` | Every model call, with its tokens and cost |
| `events.jsonl` | Every event, its status, attempts and note. Added by `scripts/export_records.py`, like the next two |
| `outbox.jsonl` | Every write, its key and its end state |
| `tool_calls.jsonl` | Every write call to the market, its key and answer |

In `trace.jsonl`, `trigger` is the event that started the step. `cost_usd` there is the last call of that step; `model_calls.jsonl`
has every call, also those that were asked again.

## What the gate did

| Action | Result | Tier | Rule | Times | First on line |
|---|---|---|---|---|---|
| book call | done | act_and_tell | - | 12 | 195 |
| hand to owner | done | act_and_tell | - | 2 | 233 |
| mark declined | done | act | - | 4 | 378 |
| order pilot | done | act | R3 | 12 | 206 |
| order pilot | waited for the owner | wait | R3 | 13 | 152 |
| pause prospect | done | act_and_tell | - | 2 | 243 |
| save note | done | act | - | 16 | 39 |
| send answer | done | act | - | 30 | 95 |
| send first email | done | act | - | 30 | 41 |
| send follow up | done | act | - | 9 | 294 |
| send quote | blocked | never | R2 | 4 | 83 |
| send quote | done | act | R3 | 17 | 87 |
| send quote | waited for the owner | wait | R3 | 17 | 85 |
