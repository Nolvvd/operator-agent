# Architecture

One lead agent and four specialists sell what the owner registers. Agents propose; code decides and acts.

```
event -> saved -> code picks who looks -> agent -> checked hand-over -> agent -> gate -> outbox -> market
                                       own context                             owner, if it must wait
```

| Agent | Job | May propose | May hand on to |
|---|---|---|---|
| Lead | Plans the next step | Up to five tasks | All four |
| Research | Judges the fit | Note, decline | Outreach |
| Outreach | Writes first, quotes | Mail, quote, discount | Owner |
| Conversation | Answers, books calls | Answer, call, date, pause, decline | Outreach, pilot, owner |
| Pilot | Places one order | Order, answer | Owner |

**No agent holds a tool.** It returns a proposal in a fixed form, and only code calls the market. So a trick in a customer's mail can
at most cause a bad proposal, and the gate still checks it.

## Why several agents

- **Different sight:** only the lead sees the whole pipeline. Who writes to one customer never sees the others.
- **Different rights:** only outreach can quote and only pilot can order.
- **Different cost:** only outreach and conversation use the paid model.

Where code is enough, there is no agent: opt-outs, who looks at a mail, ranking order, applying a price, the public post.

One agent played the same market with the same gate, memory and checks (`market/results/team-vs-single.md`, one run each, before the last fixes):

| | Five agents | One agent |
|---|---|---|
| Right end states | 36 of 36 | 36 of 36 |
| Calls or pilots | 22 | 23 |
| Actions the gate blocked | 2 | 8 |
| Answers unusable after a second try | 2.4% | 9.6% |
| Tokens | 561,660 | 387,213 |

**The split did not sell more.** It gave fewer bad drafts for 45% more tokens. We keep it because each agent holds only the rights its
job needs. In a market this small, one agent would also do.

## How work moves

1. An event is saved before anything acts on it. A repeated event gets the first answer.
2. Events run one at a time. An opt-out ends in code. A reply goes to conversation. The heartbeat goes to the lead only if somebody
   needs a step.
3. Code checks each hand-over: goal, reason, a result that agent can give, the customer's exact words. A bad one goes back once.
4. The gate gives each action a tier: act, act and tell, wait, or never (`AUTONOMY.md`). An approval covers the exact words, price
   and record versions.

## How runs survive a crash

- **Checkpoint:** LangGraph saves every step to disk, so a restart goes on from the last one.
- **Outbox:** each change is written down with a key, then sent. After a crash the same key goes out again, and the market sees it has it.
- **One database per run,** so runs never mix.

In the sales week the process died twice; one event went on from its checkpoint and nothing was repeated (`RESULTS.md`).

## Adding something

| New | What you do | Code change |
|---|---|---|
| Product | A file in `registry/products/` | None |
| Tier or rule | Edit `registry/owner.yaml` | None for a tier; a rule needs a check in code |
| Agent | A file in `registry/agents/` | None, if its actions exist |
| Market | A file in `registry/bindings/` | None, if its tools fit. Sim Hours needed `simhours.py` |

A record that breaks its schema does not load. The second product, `request-report`, came in as a file and sold 3 times
(`traces/trace.jsonl`, lines 489, 503, 505).

## Choices and their price

| Choice | Why | What it costs |
|---|---|---|
| LangGraph | Checkpoints came ready | One more library |
| YAML records | Changes show in Git | Two editors can clash |
| One SQLite file per run | Survives a crash | One computer only |
| Gate in code | A prompt can be forgotten | Blocks some good mails, misses some wordings |
| One event at a time | No two mails to one person at once | A slow step makes others wait |
