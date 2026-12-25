"""A small MCP client over streamable HTTP, used for both the relay and the world.

Adapted from my Week 2 relay client (agent-factory-harness, src/week_2_harness/relay.py).
Plain JSON-RPC posts reconnect cleanly, which the SDK's long-lived session did not.
"""

import json

import httpx

PROTOCOL = "2025-06-18"


class McpError(RuntimeError):
    """The server refused the request, or its answer could not be read."""

    def __init__(self, message: str, http_status: int | None = None):
        super().__init__(message)
        self.http_status = http_status


class McpHttp:
    def __init__(self, url: str, token: str | None, *, timeout_s: float = 30.0, transport: httpx.AsyncBaseTransport | None = None):
        self.url = url
        self.tools: dict[str, dict] = {}  # tool name -> its full entry from tools/list
        self._session: str | None = None
        self._next_id = 0
        headers = {"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": PROTOCOL}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._http = httpx.AsyncClient(timeout=timeout_s, transport=transport, headers=headers)

    async def connect(self) -> None:
        self._session = None
        await self._rpc(
            "initialize",
            {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "operator-agent", "version": "0.2.0"}},
        )
        await self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        tools, cursor = {}, None
        while True:
            page = await self._rpc("tools/list", {"cursor": cursor} if cursor else {})
            tools |= {tool["name"]: tool for tool in page.get("tools", [])}
            cursor = page.get("nextCursor")
            if not cursor:
                break
        self.tools = tools

    async def close(self) -> None:
        await self._http.aclose()

    async def call(self, tool: str, args: dict, timeout_s: float | None = None):
        """Call a tool and return its content as plain data."""
        result = await self._rpc("tools/call", {"name": tool, "arguments": args}, timeout_s)
        text = "".join(part.get("text", "") for part in result.get("content") or [])
        data = result.get("structuredContent")
        if data is None:
            try:
                data = json.loads(text)
            except ValueError:
                data = text
        if result.get("isError") and not isinstance(data, dict):
            raise McpError(f"{tool}: {text[:300]}")
        return data

    async def _rpc(self, method: str, params: dict, timeout_s: float | None = None) -> dict:
        self._next_id += 1
        request_id = self._next_id
        response = await self._post({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}, timeout_s)
        message = _message(response, request_id)
        if "error" in message:
            raise McpError(f"{method}: {str(message['error'])[:300]}")
        return message.get("result") or {}

    async def _post(self, body: dict, timeout_s: float | None = None) -> httpx.Response:
        headers = {"Mcp-Session-Id": self._session} if self._session else {}
        response = await self._http.post(self.url, json=body, headers=headers, timeout=timeout_s or httpx.USE_CLIENT_DEFAULT)
        if response.status_code >= 400:
            raise McpError(f"HTTP {response.status_code} on {body['method']}", response.status_code)
        self._session = response.headers.get("mcp-session-id", self._session)
        return response


def _message(response: httpx.Response, request_id: int) -> dict:
    """Read a JSON body, or find our answer in an event stream."""
    if "text/event-stream" not in response.headers.get("content-type", ""):
        return response.json()
    for line in response.text.splitlines():
        if line.startswith("data:"):
            message = json.loads(line[5:])
            if message.get("id") == request_id:
                return message
    raise McpError("no answer in the event stream")
