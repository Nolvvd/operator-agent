"""The relay: we connect out to Sim Hours and pull its calls, so a laptop needs no public address.

Adapted from my Week 2 relay (agent-factory-harness, src/week_2_harness/relay.py).
Nothing is signed here: the relay key is what proves who we are.
"""

import asyncio
import logging

import httpx

from .front_door import FrontDoor
from .mcp_http import McpError, McpHttp

log = logging.getLogger(__name__)

RELAY_URL = "https://simhours.10academy.org/api/mcp/relay"
RECONNECT_S = (1, 2, 4, 8, 10)


class Relay:
    def __init__(self, door: FrontDoor, client: McpHttp):
        self._door = door
        self._client = client
        self._seen: set[str] = set()
        self._unsent: dict[str, dict] = {}
        self._tasks: set[asyncio.Task] = set()

    async def serve(self) -> None:
        """Poll for ever, reconnecting after any network problem."""
        self._door.finish_open_work()
        failures = 0
        while True:
            try:
                await self._client.connect()
                log.info("connected to the relay; waiting for Sim Hours")
                failures = 0
                while True:
                    await self.poll_once()
            except (httpx.TransportError, McpError, ValueError) as error:
                if isinstance(error, McpError) and error.http_status == 401:
                    raise SystemExit("Sim Hours refused the relay key. Copy it again, or rotate it.") from error
                wait = RECONNECT_S[min(failures, len(RECONNECT_S) - 1)]
                failures += 1
                log.warning("relay connection lost (%s); trying again in %s s", error, wait)
                await asyncio.sleep(wait)

    async def poll_once(self) -> None:
        for message_id, reply in list(self._unsent.items()):
            await self._client.call("endpoint_reply", reply)
            del self._unsent[message_id]
        item = (await self._client.call("endpoint_inbox_next", {"wait_s": 20})).get("item")
        if item and item["message_id"] not in self._seen:
            self._seen.add(item["message_id"])
            task = asyncio.create_task(self._process(item))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    async def settle(self) -> None:
        while self._tasks:
            await asyncio.gather(*self._tasks)

    async def _process(self, item: dict) -> None:
        message_id = item["message_id"]
        reply = {"message_id": message_id}
        try:
            await self._client.call("endpoint_inbox_ack", {"message_id": message_id})
        except (httpx.TransportError, McpError) as error:
            log.warning("could not acknowledge %s (%s); answering anyway", message_id, error)
        try:
            reply["output"] = await self.answer(item)
        except Exception as error:
            log.exception("could not answer %s", item.get("tool") or item.get("kind"))
            log.info("the call had these fields: %s", sorted(item.get("args") or {}))
            reply["error"] = {"code": "bad_request" if isinstance(error, KeyError) else "internal_error"}
        try:
            result = await self._client.call("endpoint_reply", reply)
            log.info("%s answered: %s", item.get("tool") or item.get("kind"), result.get("status"))
        except (httpx.TransportError, McpError, ValueError) as error:
            log.warning("answer to %s kept for later (%s)", message_id, error)
            self._unsent[message_id] = reply

    async def answer(self, item: dict) -> dict:
        kind, door = item.get("kind"), self._door
        if kind == "health":
            return await door.describe()
        if kind == "probe":
            return {"status": 200, "body": await door.describe()}
        if kind == "webhook":
            return {}
        args, run_id = item.get("args") or {}, item.get("run_id")
        match item.get("tool"):
            case "describe":
                return await door.describe()
            case "start_session":
                return await door.start_session(args)
            case "deliver":
                return await door.deliver(args, run_id)
            case "status":
                return await door.status(run_id)
            case "stop":
                return await door.stop(args, run_id)
        raise KeyError(f"unknown tool {item.get('tool')}")
