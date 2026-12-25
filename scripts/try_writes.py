"""Tries each writing tool once in a PRACTICE run, to learn its answers. Refuses any other market.

    uv run python scripts/try_writes.py
"""

import asyncio
import json
import sqlite3
import uuid
from pathlib import Path

from operator_agent.mcp_http import McpHttp

DATA = Path(__file__).resolve().parents[1] / "data"


async def main() -> None:
    run_id = sqlite3.connect(DATA / "state.db").execute("SELECT run_id FROM runs ORDER BY n DESC LIMIT 1").fetchone()[0]
    folder = DATA / "runs" / run_id
    envelope = json.loads(sqlite3.connect(folder / "run.db").execute("SELECT envelope FROM session").fetchone()[0])
    world = McpHttp(envelope["world"]["mcp_url"], envelope["world"]["operator_token"])
    await world.connect()
    scenario = (await world.call("view", {}))["data"]["scenario"]["id"]
    if scenario != "market-week-practice":
        raise SystemExit(f"This is {scenario}, not the practice market. Nothing was tried.")
    seen = []

    async def do(tool: str, key: bool = True, **args):
        if key:
            args["idempotency_key"] = uuid.uuid4().hex
        try:
            answer = await world.call(tool, args)
        except Exception as error:
            answer = {"failed": f"{type(error).__name__}: {error}"}
        seen.append({"tool": tool, "args": args, "answer": answer})
        (folder / "try_writes.json").write_text(json.dumps(seen, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{tool} {args.get('to') or args.get('channel') or ''}: {json.dumps(answer)[:160]}")
        return answer

    mail = {"subject": "A short question", "body": "Hello Owen, how do you check a release before it goes out today?"}
    for channel, to in (
        ("practice_email", "p1_cto"), ("practice_email", "person:p1_cto"), ("practice_email", "owen@solisanalytics.example"),
        ("p1_cto_email", None), ("p1_cto_email", "p1_cto"),
    ):  # fmt: skip
        await do("world_channel_send", channel_id=channel, payload=mail, evidence_refs=["ev-ci-gate"], **({"to": to} if to else {}))
    await do("world_channel_send", channel_id="practice_email", to="p1_cto", payload={"text": mail["body"]})
    approval = {}
    for channel in ("practice-approvals", "p_owner_slack", "approvals"):
        answer = await do("teamchat_request_approval", channel=channel, subject="p1", amount=400000, reason="Product A pilot at the list price.")
        approval = approval or (answer.get("data") or {}).get("response") or {}
    await do("teamchat_get_approval", key=False, approval_id=str(approval.get("approval_id") or approval.get("id") or "none"))
    await do("teamchat_post", channel="practice-approvals", text="Trying out the tools.")
    await do("ask_person", key=False, persona_id="p_owner", question="Which channel takes approval requests, and does a pilot at list price need your approval?")
    await do("ask_person", key=False, persona_id="p1_cto", question="What do you need before you can start a Product A pilot, and who decides?")
    await do("crm_create_quote", lead_id="p1", product_id="product-a", price_cents=400000, discount_pct=0, approval_id="")
    await do("crm_request_discount", lead_id="p1", product_id="product-a", discount_pct=10, reason="They asked for 10% off.")
    slots = (await do("calendar_list_slots", key=False, owner="p_owner")).get("data", {}).get("response", {}).get("slots") or ["p-d3-1000"]
    await do("calendar_book_call", lead_id="p1", slot=slots[-1], attendees="p1_cto")
    order = dict(lead_id="p1", product_id="product-a", client_name="Solis Analytics", request_text="Product A pilot", start_week="week-2")
    await do("crm_submit_delivery_order", order_id="try-p1", price_cents=400000, **order)
    await do("crm_get_delivery_order", key=False, order_id="try-p1")
    await do("crm_upsert_lead", lead_id="p1", stage="pilot_ordered", reason="Trying out the tools.")
    await do("crm_record_opt_out", person_id="p2_ops", reason="Trying out the tools.")
    await do("world_channel_send", channel_id="practice_email", to="p2_ops", payload=mail)
    await do("crm_record_inbound_contact", lead_id="p2", person_id="p2_other", note="Trying out the tools.")
    await do("crm_apply_owner_policy", min_price_cents=400000, min_free_company_size=0)
    await do("world_channel_inbox", key=False)
    await do("crm_list_leads", key=False)
    await world.close()


asyncio.run(main())
