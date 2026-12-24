# Operator agent

A multi-agent system that sells the products its owner registers, inside limits the owner sets.
TRP2 Week 3. Test mode only: it has no real mailbox and no real customer data.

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
| Context | `context.py` | Builds what one agent sees, from the list in its record |
| Intake | `intake.py` | Turns the owner's brief and later changes into records, checked against the owner's own words |
| Bindings | `binding.py`, `registry/bindings/` | Maps our words to one market's tool names |
| Pipeline | `pipeline.py` | Prospects, their stage and their messages |
| Model | `model.py` | Paid and free model routes, with a cap of USD 3.00 a week on the shared key |
| World | `world.py` | Calls the run's tools and logs their real shapes in `data/runs/` |

The code is in `src/operator_agent/`. `relay.py` and `mcp_http.py` are adapted from my Week 2 harness
(github.com/Nolvvd/agent-factory-harness). The rest is new.

## How one event is handled

1. The front door saves the event, then hands it to the team.
2. Code picks who looks at it. An opt-out ends here. Only the heartbeat asks the lead agent.
3. The chosen specialist gets its own context and proposes actions. It holds no tools.
4. The gate checks each action. Allowed ones go through the outbox; others wait for the owner or are refused.

Each run writes `trace.jsonl`: the trigger, the agent, what it saw and what it answered. The gate's decisions
are in the `decisions` table of the run's `run.db`.

The market, the evals and the binding for the real Sim Hours tools are not built yet. `CLAIMS.md` lists the known gaps.
