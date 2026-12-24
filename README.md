# Operator agent

A multi-agent system that sells the products its owner registers, inside limits the owner sets.
TRP2 Week 3. Test mode only: it has no real mailbox and no real customer data.

## Run it

```
uv sync
uv run pytest
uv run operator-agent demo
```

`uv run operator-agent stop` stops everything, in every run, and `resume` clears it.

## Connect it to Sim Hours

1. In Sim Hours, open My agents, then Endpoints, and register a new endpoint: contract `operator`, transport Relay.
2. Copy `.env.example` to `.env` and paste the relay key into it. The key is shown once.
3. Run `uv run operator-agent serve` and leave it running.
4. Press Check health, then Check contract.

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
| World | `world.py` | Calls the run's tools and logs their real shapes in `data/runs/` |

The code is in `src/operator_agent/`. `relay.py` and `mcp_http.py` are adapted from my Week 2 harness
(github.com/Nolvvd/agent-factory-harness). The rest is new.

The agents, mail sandbox, market and evals are not built yet. `CLAIMS.md` lists the known gaps.
