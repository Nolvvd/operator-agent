"""The world: the mail, approvals, calendar, pipeline and delivery tools Sim Hours gives a run.

Its tool names are only known once a run starts, so this file holds none. It
records the tool list and every call, so the real shapes can be read afterwards.
"""

import asyncio
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from .mcp_http import McpError, McpHttp

WAITS_S = (0.5, 1, 2, 4)
BUSY = {429, 500, 502, 503, 504}


class NotYet(RuntimeError):
    """Something is missing for the moment. The event stays open and the next tick tries it again."""


class WorldRefused(RuntimeError):
    """The world said no. Trying again would not help."""


class WorldUnavailable(NotYet):
    """No usable answer came back. The action may or may not have happened."""


class World:
    def __init__(self, url: str, token: str | None, log_folder: Path, *, waits=WAITS_S, transport=None):
        self._client = McpHttp(url, token, transport=transport)
        self._log_folder = log_folder
        self.waits = waits
        self._connecting = asyncio.Lock()

    async def tools(self) -> dict[str, dict]:
        async with self._connecting:
            if not self._client.tools:
                try:
                    await self._client.connect()
                except httpx.TransportError as error:
                    raise WorldUnavailable(f"{type(error).__name__}: {error}") from error
                except McpError as error:
                    kind = WorldUnavailable if error.http_status in BUSY else WorldRefused
                    raise kind(str(error)) from error
                self._log_folder.mkdir(parents=True, exist_ok=True)
                listing = json.dumps(list(self._client.tools.values()), indent=2)
                (self._log_folder / "tools.json").write_text(listing, encoding="utf-8")
            return self._client.tools

    async def takes_key(self, tool: str) -> bool:
        """Whether the world can recognise a repeat of this call."""
        entry = (await self.tools()).get(tool)
        if entry is None:
            raise WorldRefused(f"the world has no tool named '{tool}'")
        return "idempotency_key" in (entry.get("inputSchema") or {}).get("properties", {})

    async def read(self, tool: str, args: dict) -> Any:
        """Call a tool that changes nothing. Repeats are harmless, so it retries."""
        return await self.call(tool, args, retry=True)

    async def ask(self, tool: str, args: dict, timeout_s: float) -> Any:
        """Ask a person. Never sent twice: a question that gives no answer in time is still waiting in their queue."""
        return await self.call(tool, args, retry=False, timeout_s=timeout_s)

    async def call(self, tool: str, args: dict, *, retry: bool, timeout_s: float | None = None) -> Any:
        waits = (*self.waits, None) if retry else (None,)
        for wait in waits:
            began = time.monotonic()
            try:
                await self.tools()
                answer = unwrap(await self._client.call(tool, args, timeout_s))
                self._log(tool, args, answer, began)
                return answer
            except (WorldUnavailable, httpx.TransportError) as error:
                problem = f"{type(error).__name__}: {error}"
            except McpError as error:
                if error.http_status not in BUSY:
                    self._log(tool, args, {"refused": str(error)}, began)
                    raise WorldRefused(str(error)) from error
                problem = str(error)
            except WorldRefused as error:
                self._log(tool, args, {"refused": str(error)}, began)
                raise
            self._log(tool, args, {"unavailable": problem}, began)
            if wait is not None:
                await asyncio.sleep(wait)
        raise WorldUnavailable(problem)

    async def close(self) -> None:
        await self._client.close()

    def _log(self, tool: str, args: dict, answer: Any, began: float) -> None:
        self._log_folder.mkdir(parents=True, exist_ok=True)
        at, took = datetime.now(UTC).isoformat(timespec="seconds"), round(time.monotonic() - began, 1)
        with open(self._log_folder / "calls.jsonl", "a", encoding="utf-8") as file:
            file.write(json.dumps({"at": at, "took_s": took, "tool": tool, "args": args, "answer": answer}, default=str) + "\n")


def unwrap(answer: Any) -> Any:
    """Take the wrappers off an answer, and turn its errors into exceptions.

    Week 2 showed two wrappers, sometimes one inside the other:
    {"ok", "data", "error"} and {"status", "response", ...}.
    """
    if not isinstance(answer, dict):
        return answer
    status, error = answer.get("status"), answer.get("error")
    failed = answer.get("ok") is False or bool(error) or status in ("unavailable", "error", *BUSY)
    if failed:
        text = json.dumps(error or answer, default=str)[:300]
        busy = status in ("unavailable", *BUSY) or any(
            word in text.lower() for word in ("unavailable", "internal_error", "timeout", "rate_limit")
        )
        raise WorldUnavailable(text) if busy else WorldRefused(text)
    if "ok" in answer and "data" in answer:
        return unwrap(answer["data"])
    if "status" in answer and "response" in answer:
        return unwrap(answer["response"])
    return answer
