"""Reads what the newest market run shows, and changes nothing. Saves it in data/runs/<run>/look.json.

    uv run python scripts/look.py
"""

import asyncio
import json
import sqlite3
from pathlib import Path

from operator_agent.mcp_http import McpHttp

DATA = Path(__file__).resolve().parents[1] / "data"


async def look() -> None:
    run_id = sqlite3.connect(DATA / "state.db").execute("SELECT run_id FROM runs ORDER BY n DESC LIMIT 1").fetchone()[0]
    folder = DATA / "runs" / run_id
    envelope = json.loads(sqlite3.connect(folder / "run.db").execute("SELECT envelope FROM session").fetchone()[0])
    world = McpHttp(envelope["world"]["mcp_url"], envelope["world"]["operator_token"])
    await world.connect()
    seen = []

    async def read(tool: str, **args):
        try:
            answer = await world.call(tool, args)
        except Exception as error:
            answer = {"failed": f"{type(error).__name__}: {error}"}
        seen.append({"tool": tool, "args": args, "answer": answer})
        (folder / "look.json").write_text(json.dumps(seen, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{tool} {args}: {len(json.dumps(answer))} characters")
        return answer

    def ids(data, *names) -> list[str]:
        """Every value stored under one of these names, at any depth."""
        found = []
        if isinstance(data, dict):
            found += [str(data[name]) for name in names if isinstance(data.get(name), str)]
            data = list(data.values())
        if isinstance(data, list):
            for part in data:
                found += ids(part, *names)
        return list(dict.fromkeys(found))

    await read("view")
    leads = await read("crm_list_leads")
    for lead in ids(leads, "lead_id", "id")[:60]:
        await read("crm_get_lead", lead_id=lead)
    for page in ids(await read("policy_list"), "page_id", "id"):
        await read("policy_read", page_id=page)
    await read("world_channel_list")
    await read("world_channel_inbox")
    await read("calendar_list_slots", owner="owner")
    await read("calendar_list_bookings")
    await world.close()


asyncio.run(look())
