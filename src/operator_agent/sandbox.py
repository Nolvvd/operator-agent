"""A pretend MCP server that lives in memory. Tests use it as the relay, and the practice market is built on it."""

import json

import httpx


class FakeServer:
    def __init__(self, tools: dict):
        self.tools = tools  # name -> function(args) returning the answer
        self.schemas = {name: {} for name in tools}
        self.calls = []

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._answer)

    def _answer(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        method = body["method"]
        if "id" not in body:
            return httpx.Response(202)
        if method == "initialize":
            result = {"protocolVersion": "2025-06-18"}
        elif method == "tools/list":
            result = {"tools": [{"name": n, "inputSchema": {"properties": self.schemas[n]}} for n in self.tools]}
        else:
            name, args = body["params"]["name"], body["params"]["arguments"]
            self.calls.append((name, args))
            result = {"structuredContent": self.tools[name](args)}
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": result})
