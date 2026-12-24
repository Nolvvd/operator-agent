"""A pretend MCP server that lives in memory: used as the world and as the relay."""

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


class FakeWorld(FakeServer):
    """One mail tool. `faults` lists what goes wrong on the next calls, in order."""

    def __init__(self, takes_key: bool = True):
        super().__init__({"mail_send": self._send})
        if takes_key:
            self.schemas["mail_send"] = {"idempotency_key": {"type": "string"}}
        self.delivered = []
        self.faults = []
        self._by_key = {}

    def _send(self, args):
        fault = self.faults.pop(0) if self.faults else None
        if fault == "busy":  # nothing happened
            return {"error": "service_unavailable", "status": 503}
        key = args.get("idempotency_key")
        if key is None or key not in self._by_key:
            self.delivered.append(args["body"])
            self._by_key[key] = {"message_id": f"m-{len(self.delivered)}"}
        if fault == "lost answer":  # it happened, but we are told it did not
            return {"error": "service_unavailable", "status": 503}
        if fault == "crash":
            raise KeyboardInterrupt
        return {"ok": True, "data": {"status": "ok", "response": self._by_key[key]}}
