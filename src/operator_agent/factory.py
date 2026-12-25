"""The Week 2 harness, reached through its own front door: Factory contract v1, submit_order and order_status.

It runs on this computer as its own program (`operator-agent harness`), with its own code and nothing of ours in it.
A customer of our practice market has no Sim Hours world, so the harness is told about none. It then builds,
checks and releases the product without calling a world, a model or GitHub.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import subprocess
import time
from pathlib import Path
from typing import Any

import httpx

from .world import WorldRefused, WorldUnavailable

URL = "http://127.0.0.1:8000/mcp"
CHANNEL = "factory-contract-v1"  # `delivery_channel` in the product's record
FINISHED = {"live", "failed", "not found", "too slow"}
BUILD_WITHIN_S = 600  # a build takes seconds; one that was cut off never goes on by itself
NO_WORLD = {"mcp_url": "none://practice-market", "factory_token": "none", "app_token": "none"}


def signed(secret: str, message_id: str, body: bytes, now: int | None = None) -> dict[str, str]:
    """Standard Webhooks headers, the same check that Sim Hours passes there."""
    at = str(now or int(time.time()))
    key = base64.b64decode(secret.removeprefix("whsec_"))
    digest = hmac.new(key, f"{message_id}.{at}.".encode() + body, hashlib.sha256).digest()
    return {"webhook-id": message_id, "webhook-timestamp": at, "webhook-signature": "v1," + base64.b64encode(digest).decode()}


class Factory:
    """Looks like a world to the outbox, so an order gets the same care as a mail: written down first, sent once."""

    waits = (0.5, 1, 2)

    def __init__(self, secret: str, url: str = URL, transport: httpx.AsyncBaseTransport | None = None):
        self._secret, self._url = secret, url
        headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
        self._http = httpx.AsyncClient(timeout=15, headers=headers, transport=transport)

    async def takes_key(self, tool: str) -> bool:
        return True

    async def call(self, tool: str, args: dict, *, retry: bool = False) -> Any:
        """`idempotency_key` travels as the message id: the harness answers a repeated id with its first answer."""
        args = dict(args)
        message_id = f"msg_{args.pop('idempotency_key', None) or secrets.token_hex(12)}"
        call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args}}
        body = json.dumps(call).encode()
        try:
            response = await self._http.post(self._url, content=body, headers=signed(self._secret, message_id, body))
        except httpx.TransportError as error:
            raise WorldUnavailable(f"the harness does not answer ({type(error).__name__}). Is `operator-agent harness` running?") from error
        if response.status_code >= 500:
            raise WorldUnavailable(f"the harness answered HTTP {response.status_code}")
        if response.status_code >= 400:
            raise WorldRefused(f"the harness answered HTTP {response.status_code}")
        message = response.json()
        result = message.get("result") or {}
        if "error" in message or result.get("isError") or "structuredContent" not in result:
            raise WorldRefused(f"the harness refused {tool}: {str(message)[:300]}")
        return result["structuredContent"]

    async def state_of(self, order_id: str) -> tuple[str, str | None]:
        """The order's state and release. The harness says "failed" for an order it does not know; that is "not found"."""
        answer = await self.call("order_status", {"order_id": order_id})
        if answer["state"] == "failed" and answer.get("note") == "unknown order_id":
            return "not found", None
        return answer["state"], answer.get("release")

    async def close(self) -> None:
        await self._http.aclose()


def new_order(run_id: str, order_id: str, client_name: str, request_text: str, now: str) -> dict:
    return {
        "order_id": order_id, "run_id": run_id, "kind": "new_product", "client_name": client_name,
        "request_text": request_text, "world": NO_WORLD, "virtual_now": now,
    }  # fmt: skip


def shared_secret(folder: Path) -> str:
    """Made here once for the two programs on this computer. It is not the Sim Hours key and never leaves `data/`."""
    file = folder / "harness.secret"
    if not file.exists():
        folder.mkdir(parents=True, exist_ok=True)
        file.write_text("whsec_" + base64.b64encode(secrets.token_bytes(24)).decode(), encoding="utf-8")
    return file.read_text(encoding="utf-8").strip()


def run_harness(code: Path, data: Path) -> int:
    """Start the harness's own server. All it writes goes to our `data/harness`, so its Week 2 records stay as they are."""
    if not (code / "src" / "week_2_harness" / "server.py").exists():
        raise SystemExit(f"The Week 2 harness is not in {code}. Put its folder in .env as HARNESS_FOLDER=...")
    home = (data / "harness").resolve()
    home.mkdir(parents=True, exist_ok=True)
    # An empty value beats the harness's own .env file, so it has no GitHub account and no model key here.
    nothing = dict.fromkeys(("BOT_GITHUB_TOKEN", "PRODUCT_GIT_BASE", "GEMINI_API_KEY", "GEMINI_KEY", "OPENROUTER_API_KEY", "PUBLIC_URL", "SIMHOURS_SECRET"), "")
    ours = {
        "SIMHOURS_SIGNING_SECRET": shared_secret(data), "HARNESS_DB": str(home / "harness.db"), "HARNESS_LOG_DIR": str(home),
        "HARNESS_LEDGER_DIR": str(home / "ledger"), "PRODUCTS_DIR": str(home / "products"),
    }  # fmt: skip
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"} | nothing | ours
    return subprocess.run(["uv", "run", "python", "-m", "week_2_harness.server"], cwd=code, env=env, check=False).returncode
