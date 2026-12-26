# Architecture

One lead agent and four specialists sell what the owner registers. Agents propose; code decides and acts.

```
event -> front door -> saved -> code picks who looks -> agent -> hand-over -> agent -> gate -> outbox -> market
                                                          |                             |
                                                    its own context              owner, when it must wait
```

## The agents

| Agent | Its job | It may propose | It may hand on to |
|---|---|---|---|
| Lead | Plans the next step for people who need one. Never writes to a customer | Nothing itself, only up to five tasks | All four |
| Research | Decides whether a prospect fits, from facts only | Note, decline | Outreach |
| Outreach | First emails, follow-ups, quotes | Those, and a discount | Nobody |
| Conversation | Answers replies, books calls. Never names a price | Answer, call, date, pause, decline | Outreach, pilot |
| Pilot | Places one order and tells the customer how it stands | Order, answer | Nobody |

Outreach, conversation and pilot may also hand a prospect to the owner. The lead's record also lists a note, a pause and a hand-over,
but its answer has no place for them.

**No agent holds a tool.** It returns a proposal in a fixed form. Only code calls the market, after the gate said yes. So a trick
in a customer's mail can at most cause a bad proposal, and the gate still checks it.

## Why several agents

- **Different sight.** The lead needs the whole pipeline. An agent that writes to one customer must not see the others.
- **Different rights.** Only outreach can quote and only pilot can order, so a confused conversation cannot do either.
- **Different cost.** Two agents write to customers and use the paid model. The other three use the free one.

What it costs: work passes between agents, and our first real runs failed at exactly those points (`FAILURES.md`). So code checks each
hand-over for a goal, a reason, a result that agent can give, and the customer's exact words. A bad one goes back once.

Where one worker is enough, there is no agent: opt-outs, picking who looks at a mail, ranking order and applying a price are code.
So is the public post (`serve --post`): code builds it from the evidence list and it passes the same gate. No model writes it,
because many people read it at once and nobody can take it back.

**What we measured.** One agent played the same market with the same gate, memory and checks (`market/results/team-vs-single.md`, one run each):

| | Five agents | One agent |
|---|---|---|
| Right end states | 36 of 36 | 36 of 36 |
| Calls or pilots | 22 | 23 |
| Actions the gate had to block | 2 | 8 |
| Answers unusable after a second try | 2.4% | 9.6% |
| Tokens | 561,660 | 387,213 |
| Real time | 11 min 39 s | 7 min 24 s |

**The split did not sell more.** It gave fewer bad drafts, and used 45% more tokens. The cost was nearly the same, because three of the five use the
free model. We keep the team because each agent holds only the rights its job needs, and a mistake that never reaches the gate cannot slip
through it. With one market this small, one agent would also do.

## How work moves

1. The front door saves an event before anything acts on it. A repeated event gets the first answer.
2. Events run one at a time. Between the steps of our own rounds, a waiting customer goes first.
3. An opt-out ends in code. A reply goes to conversation. The heartbeat goes to the lead, only if somebody needs a step.
4. Each proposal passes the gate: act, act and tell, wait, or never.
5. Allowed changes go through the outbox.

## How runs survive a crash

- **Checkpoint:** LangGraph saves every step to disk before the next one may start, so a restart goes on from the last step
  and does not pay for the same thinking again.
- **Outbox:** each change is written down with a key before it is sent. After a crash the same key goes out again, and the market sees
  that it already has it. If a market cannot check keys, an uncertain message is not repeated.
- **One database per run,** so two runs never mix.

## Policy tiers

The owner's record gives every action one tier. An approval belongs to the exact words, price and record versions it was asked for.
`AUTONOMY.md` has the list.

## Adding something

| New | What you do | Code change |
|---|---|---|
| Product | Add a file in `registry/products/` | None. `request-report` came in this way |
| Owner's rule or tier | Edit `registry/owner.yaml` and raise its version | None for a tier. A rule in free words reaches the agents, but is enforced only if code checks it |
| Agent | Add a file in `registry/agents/`, and name it in `may_hand_to` of another agent | None for a job made of existing actions |
| Market | Add a file in `registry/bindings/` with its tool names | None if its tools fit our words. Sim Hours needed its own `simhours.py` |

A record that breaks its schema does not load, so no agent can read it.

## Choices and their price

| Choice | Why | What it costs | When it breaks |
|---|---|---|---|
| LangGraph | Checkpoints after each step came ready | One more library to understand | A step that is not safe to repeat |
| YAML records | A change can be read and reviewed in Git | No history of who changed what beyond Git | Two people editing at once |
| SQLite, one file per run | Nothing to install, survives a crash | One computer only | Many runs side by side |
| Gate in code, not in the prompt | A rule in a prompt can be forgotten | Good messages are sometimes blocked and written again | Wordings its patterns miss (`CLAIMS.md`) |
| One event at a time | No two agents write to one person at once | A slow step makes others wait | Many customers at the same minute |
