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
POLLS = 2  # at the same time, so one hanging connection does not hide the next call (4 are allowed)
POLL_WAIT_S = 20  # how long Sim Hours holds an empty poll open
POLL_TIMEOUT_S = 25
REPLY_TIMEOUTS_S = (3, 5, 10)  # sending the same reply twice is harmless: Sim Hours answers "duplicate"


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
                await self._poll_side_by_side()
            except (httpx.TransportError, McpError, ValueError) as error:
                if isinstance(error, McpError) and error.http_status == 401:
                    raise SystemExit("Sim Hours refused the relay key. Copy it again, or rotate it.") from error
                wait = RECONNECT_S[min(failures, len(RECONNECT_S) - 1)]
                failures += 1
                log.warning("relay connection lost (%s); trying again in %s s", error, wait)
                await asyncio.sleep(wait)

    async def _poll_side_by_side(self) -> None:
        """Run the polls until one of them loses the connection."""
        polls = [asyncio.create_task(self._keep_polling()) for _ in range(POLLS)]
        try:
            await asyncio.gather(*polls)
        finally:
            for poll in polls:
                poll.cancel()
            await asyncio.gather(*polls, return_exceptions=True)

    async def _keep_polling(self) -> None:
        while True:
            try:
                await self.poll_once()
            except httpx.ReadTimeout:
                log.warning("a poll got no answer; asking again")

    async def poll_once(self) -> None:
        for message_id, reply in list(self._unsent.items()):
            await self._client.call("endpoint_reply", reply)
            self._unsent.pop(message_id, None)
        answer = await self._client.call("endpoint_inbox_next", {"wait_s": POLL_WAIT_S}, POLL_TIMEOUT_S)
        item = answer.get("item")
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
        receipt = asyncio.create_task(self._acknowledge(message_id))  # beside the work: a slow receipt must not delay a stop
        try:
            reply["output"] = await self.answer(item)
        except Exception as error:
            log.exception("could not answer %s", item.get("tool") or item.get("kind"))
            log.info("the call had these fields: %s", sorted(item.get("args") or {}))
            reply["error"] = {"code": "bad_request" if isinstance(error, KeyError) else "internal_error"}
        await self._send(item, reply)
        await receipt

    async def _acknowledge(self, message_id: str) -> None:
        try:
            await self._client.call("endpoint_inbox_ack", {"message_id": message_id})
        except (httpx.TransportError, McpError, ValueError) as error:
            log.warning("could not acknowledge %s (%s); answering anyway", message_id, error)

    async def _send(self, item: dict, reply: dict) -> None:
        """Send an answer. When the connection hangs, try a new one soon instead of waiting it out."""
        for timeout_s in REPLY_TIMEOUTS_S:
            try:
                result = await self._client.call("endpoint_reply", reply, timeout_s)
                log.info("%s answered: %s", item.get("tool") or item.get("kind"), result.get("status"))
                return
            except httpx.TimeoutException as error:
                problem = error
            except (httpx.TransportError, McpError, ValueError) as error:
                problem = error
                break
        log.warning("answer to %s kept for later (%s: %s)", reply["message_id"], type(problem).__name__, problem)
        self._unsent[reply["message_id"]] = reply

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
