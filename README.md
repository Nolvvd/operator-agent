# Operator agent

A multi-agent system that sells the products its owner registers, inside limits the owner sets.
TRP2 Week 3. Test mode only: it has no real mailbox and no real customer data.

## Evidence, readable on this site

The raw records of the runs are in this repository as `.json` and `.jsonl` files. These pages show them as text, with the file and line of each row.
`uv run python scripts/evidence.py` makes them again from those files, and stops if a total differs from `RESULTS.md`.

| Page | What it shows | Raw files |
|---|---|---|
| [Evals and Sim Hours runs](evidence/1-evals-and-runs.md) | Every case in every version, before and after each fix, and all 11 Sim Hours runs | `evals/results/`, `evals/simhours/`, `evals/wording/` |
| [Costs](evidence/2-costs.md) | All 253 model calls, added up per agent and day | `traces/model_calls.jsonl` |
| [Contexts](evidence/3-contexts.md) | One whole real context for each agent, and the tokens measured over 204 steps | `traces/trace.jsonl` |
| [Restarts](evidence/4-restarts.md) | The two crashes, what went on, and what was sent again | `traces/faults.jsonl`, `traces/events.jsonl`, `traces/outbox.jsonl`, `traces/tool_calls.jsonl` |
| [Control](evidence/5-control.md) | All 168 gate decisions, approvals, opt-outs and planted instructions | `traces/trace.jsonl`, `traces/owner_decisions.jsonl`, `evals/simhours/planted-instruction.jsonl` |
| [Team and second product](evidence/6-team-and-second-product.md) | Five agents against one, and three sales of the second product | `baseline/team-week1/`, `baseline/results/`, `traces/trace.jsonl` |

## Run it

```
uv sync
uv run pytest
uv run operator-agent demo
```

`uv run operator-agent spend` shows what the OpenRouter key has used this week in every project.

`uv run operator-agent stop` stops everything, in every run, and `resume` clears it.

## Connect it to Sim Hours

1. In Sim Hours, open My agents, then Endpoints, and register a new endpoint: contract `operator`, transport Relay.
2. Copy `.env.example` to `.env`. Paste the relay key into it (it is shown once), and at least one model key.
3. Run `uv run operator-agent serve` and leave it running.
4. Press Check health, then Check contract.

`uv run operator-agent serve --post` also publishes one post per run, made by code from the owner's evidence list.
`uv run operator-agent serve --record` only logs what a market sends and offers. It needs no model key and sends nothing.

## What exists today

| Part | File | What it does |
|---|---|---|
| Registries | `registry/`, `registry.py` | Owner, products and agents as YAML, checked against a schema |
| Policy gate | `policy.py` | Checks each action before its tool runs |
| Front door | `front_door.py` | The five tools of Operator contract v1 |
| Relay | `relay.py` | Connects out to Sim Hours and pulls its calls |
| Run | `run.py` | One run's database and its events, which survive a restart |
| Outbox | `outbox.py` | Writes each change down first, then sends it once |
| Memory | `memory.py` | Three scopes, with source, time, replacing and forgetting |
| Team | `team.py` | The LangGraph graph: lead, then specialists, then the gate. A checkpoint after every step |
| Hand-overs | `handover.py` | The goal, reason, limits, exact customer words and expected result that go with each task, checked by code |
| Context | `context.py` | Builds what one agent sees, from the list in its record |
| Intake | `intake.py` | Turns the owner's brief and later changes into records, checked against the owner's own words |
| Harness link | `factory.py` | Orders pilots from the Week 2 harness and asks how they stand |
| Bindings | `binding.py`, `registry/bindings/` | Maps our words to one market's tool names |
| Pipeline | `pipeline.py` | Prospects, their stage and their messages |
| Model | `model.py` | Paid and free model routes, with a cap of USD 3.00 a week on the shared key |
| Practice market | `market.py`, `sandbox.py`, `score.py`, `rules_model.py` | Plays the prospects, the owner and the faults, then scores the run |
| Contacts | `contacts.py` | One active contact per company (rule R9), asked by the gate before every action |
| Ranking | `ranking.py`, `registry/ranking.yaml` | Best chance first, everyone gets a turn; results in the run move the chances a little |
| Evals | `evals.py`, `evals/cases.yaml` | 23 small situations, each tried several times for every version |
| Fresh wordings | `evals/wording/` | 96 new sentences that measure how well free words are read (`CLAIMS.md`, gap 23) |
| Sim Hours results | `evals/simhours/runs.json` | The score and misses of each run in the market we did not write |
| World | `world.py` | Calls the run's tools and logs their real shapes in `data/runs/` |

**Framework and models.** LangGraph runs the steps and saves the checkpoints. The lead, research and pilot agents use
gemini-3.5-flash-lite on the free tier. Outreach and conversation use openai/gpt-4.1-mini through OpenRouter.

The code is in `src/operator_agent/`. `relay.py` and `mcp_http.py` are adapted from my Week 2 harness
(github.com/Nolvvd/agent-factory-harness). The rest is new.

## The practice market

36 invented people at 33 companies in `market/prospects.yaml`, 14 of whom are hard cases, and a scripted owner in
`market/owner.yaml` who raises a price partway. Four weeks run in a few minutes, with failed sends and two crashes.

```
uv run operator-agent market --name dry                      free: simple word rules play the model
uv run operator-agent market --real --people 6 --name try1   six prospects with the real models
uv run operator-agent market --real --name week1             all of them
```

Each run is saved in `data/market/<name>/`: `report.md`, the memory after each week, the market's own records and
the full trace. The score comes from the market's records, not from what the agents say.

### From a run to the repo

```
uv run operator-agent publish --name week2       writes RESULTS.md, memory/ and traces/ from that run
```

It counts every figure from the run's own files, so the page cannot say more than the traces do. The repository holds the result
for `week2`, 36 prospects over four simulated weeks. `market/results/week1.md` is the full week before it, on older code.

### One agent instead of five

`--single` gives all the work to one agent, `baseline/agents/solo.yaml`, with the same offer, memory, gate and code checks. It works for
`market` and `eval`. `uv run python scripts/compare.py week1 solo1` puts two finished runs side by side.

### Pilot orders to the Week 2 harness

With `--harness`, a pilot is ordered from the real Week 2 harness (Factory contract v1) and followed until it is live.
It needs two terminals, and that repository in `Week-2/week2-harness`, or its folder in `.env` as `HARNESS_FOLDER`.

```
uv run operator-agent harness                                opens the harness on this computer; leave it running
uv run operator-agent market --harness --people 1 --name order1
```

`factory.py` signs each order and sends the same message id on every retry, so one order is built once. All that the
harness writes goes to `data/harness/`. It gets no GitHub account and no model key, so an order costs nothing.

## Grade a version

```
uv run operator-agent eval --name words                         free: checks the code only
uv run operator-agent eval --real --name v1                     each case three times with the real models
uv run operator-agent eval --real --times 1 --only price        one try of the cases about prices
```

With `--only`, each agent's answer is printed too. Every try's full trace is kept in `data/evals/<name>/`.

A case passes only if it passes every time. The result is saved in `evals/results/<name>.json` with a version code
made from the code and the records, so a changed prompt is a new version. `serve` warns when the current version
has no real-model result.

`uv run python scripts/without_safeguards.py` plays my interim scenarios with their safeguard taken out and with it in place. Free.

## How one event is handled

1. The front door saves the event, then hands it to the team.
2. Code picks who looks at it. An opt-out ends here. Only the heartbeat asks the lead agent.
3. The chosen specialist gets its own context and proposes actions. It holds no tools.
4. An agent may hand the work on. Code checks the hand-over first: a bad one goes back once, then is dropped.
   The next agent is asked again once if it does not give back what was asked.
5. The gate checks each action. Allowed ones go through the outbox; others wait for the owner or are refused.

Each run writes `trace.jsonl`: the trigger, the agent, what it saw, what it answered and how the event ended. The gate's decisions
are in the `decisions` table of the run's `run.db`.

`simhours.py` holds the binding for the real Sim Hours tools.

## The other pages

| Page | What it answers |
|---|---|
| `OFFER.md` | What we sell, at what price, and what we may claim |
| `RULES.md` | The owner's rules and where each is enforced |
| `ARCHITECTURE.md` | The agents, how work moves, how a run survives a crash |
| `CONTEXT.md` | What each agent sees, and how memory works |
| `AUTONOMY.md` | What the agents do alone and what waits |
| `RESULTS.md` | The sales week `week2`: the goal, approvals, claims, faults, pilots and costs |
| `FAILURES.md` | What went wrong and what we changed |
| `CLAIMS.md` | The evidence for each claim, and the known gaps |
