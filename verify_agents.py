"""Run on the same packed snapshot and MCP transport that ship to production."""
from io import BytesIO
import json
from api import catalog as gateway
from catalog_http import LazyCatalog


def verify(path):
    gateway.store = LazyCatalog(path)

    def post(method, params=None, rid=1, origin=None, expected=200):
        payload = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if rid is not None:
            payload["id"] = rid
        data = json.dumps(payload).encode()
        env = {"REQUEST_METHOD": "POST", "PATH_INFO": "/api/catalog", "QUERY_STRING": "_route=mcp", "CONTENT_LENGTH": str(len(data)),
               "CONTENT_TYPE": "application/json", "wsgi.input": BytesIO(data)}
        if origin:
            env["HTTP_ORIGIN"] = origin
        status = []
        raw = b"".join(gateway.app(env, lambda code, headers: status.append(int(code[:3]))))
        assert status == [expected], (status, method)
        return json.loads(raw) if raw else None

    hello = post("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                "clientInfo": {"name": "build-check", "version": "1"}})
    assert hello["result"]["protocolVersion"] == "2025-11-25"
    assert post("notifications/initialized", rid=None, expected=202) is None
    post("ping", origin="https://invalid.example", expected=403)
    assert {row["name"] for row in post("tools/list")["result"]["tools"]} == {"search_catalog", "get_guidance"}
    assert post("tools/call", {"name": "search_catalog", "arguments": {"q": "test", "limit": 99}})["result"]["isError"]
    assert post("tools/call", {"name": "get_guidance", "arguments": {"id": "../", "kind": "api"}})["result"]["isError"]

    def run(name, args):
        result = post("tools/call", {"name": name, "arguments": args})["result"]
        assert not result["isError"], result["content"][0]["text"][:120]
        return json.loads(result["content"][0]["text"])

    page = run("search_catalog", {"q": "groundwater", "country": "India", "kind": "api", "limit": 5})
    ids = {row["id"] for row in page["items"]}
    assert {"water-001", "water-004"} <= ids
    for identity in ("water-001", "water-004"):
        row = run("get_guidance", {"kind": "api", "id": identity})
        assert row["id"] == identity and row["source"] and row["caution"]
    print("MCP build checks passed on the release catalog.")
