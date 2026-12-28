"""Run on the same packed snapshot and MCP transport that ship to production."""
from io import BytesIO
import json
from api import catalog as gateway
from agent_gateway import STATELESS, CAPABILITIES_KEY, VERSION_KEY
from catalog_http import LazyCatalog


def verify(path):
    previous = gateway.store
    gateway.store = LazyCatalog(path)
    try:
        verify_requests()
    finally:
        gateway.store = previous


def verify_requests():
    def post(method, params=None, rid=1, origin=None, expected=200, modern=False, headers=None):
        payload = {"jsonrpc": "2.0", "method": method, "params": dict(params or {})}
        if modern:
            payload["params"].setdefault("_meta", {VERSION_KEY: STATELESS, CAPABILITIES_KEY: {}})
        if rid is not None:
            payload["id"] = rid
        data = json.dumps(payload).encode()
        env = {"REQUEST_METHOD": "POST", "PATH_INFO": "/api/catalog", "QUERY_STRING": "_route=mcp", "CONTENT_LENGTH": str(len(data)),
               "CONTENT_TYPE": "application/json", "HTTP_ACCEPT": "application/json, text/event-stream",
               "wsgi.input": BytesIO(data)}
        if origin:
            env["HTTP_ORIGIN"] = origin
        if modern:
            env.update(HTTP_MCP_PROTOCOL_VERSION=STATELESS, HTTP_MCP_METHOD=method)
            if method == "tools/call":
                env["HTTP_MCP_NAME"] = payload["params"]["name"]
        env.update(headers or {})
        status: list[int] = []
        raw = b"".join(gateway.app(env, lambda code, headers: status.append(int(code[:3]))))
        assert status == [expected], (status, method)
        return json.loads(raw) if raw else None

    hello = post("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                "clientInfo": {"name": "build-check", "version": "1"}})
    assert hello["result"]["protocolVersion"] == "2025-11-25"
    assert post("notifications/initialized", rid=None, expected=202) is None
    post("ping", origin="https://invalid.example", expected=403)
    tools = post("tools/list")["result"]["tools"]
    assert {row["name"] for row in tools} == {"search_catalog", "get_guidance", "get_api_details", "get_dataset_details"}
    assert all(row["annotations"]["readOnlyHint"] and not row["annotations"]["destructiveHint"] for row in tools)
    discovery = post("server/discover", modern=True)["result"]
    assert STATELESS in discovery["supportedVersions"] and discovery["resultType"] == "complete"
    assert discovery["cacheScope"] == "public" and discovery["ttlMs"] > 0
    assert post("tools/list", modern=True)["result"]["tools"] == tools
    assert post("ping", {"_meta": {}}, modern=True, expected=400)["error"]["code"] == -32602
    assert post("ping", modern=True, headers={"HTTP_MCP_METHOD": "tools/list"}, expected=400)["error"]["code"] == -32020
    assert post("tools/call", {"name": "search_catalog"}, modern=True, headers={"HTTP_MCP_NAME": "get_guidance"},
                expected=400)["error"]["code"] == -32020
    assert post("ping", headers={"HTTP_MCP_PROTOCOL_VERSION": "1900-01-01"}, expected=400)["error"]["code"] == -32022
    assert post("tools/write", modern=True, expected=404)["error"]["code"] == -32601
    assert post("tools/call", {"name": "search_catalog", "arguments": {"q": "test", "limit": 99}})["result"]["isError"]
    assert post("tools/call", {"name": "get_guidance", "arguments": {"id": "../", "kind": "api"}})["result"]["isError"]

    for name, args in (
        ("search_catalog", {"query": "water", "q": "water"}),
        ("search_catalog", {"query": "water", "limit": 26}),
        ("search_catalog", {"query": "water", "limit": True}),
        ("search_catalog", {"query": "water", "type": "unknown"}),
        ("get_dataset_details", {"slug_or_id": "../catalog.pack"}),
        ("get_api_details", {"slug_or_id": "no-such-api-ci"}),
    ):
        assert post("tools/call", {"name": name, "arguments": args})["result"]["isError"]

    def run(name, args, modern=False):
        result = post("tools/call", {"name": name, "arguments": args}, modern=modern)["result"]
        if modern:
            assert result["resultType"] == "complete"
        assert not result["isError"], result["content"][0]["text"][:120]
        return json.loads(result["content"][0]["text"])

    page = run("search_catalog", {"q": "groundwater", "country": "India", "kind": "api", "limit": 5})
    ids = {row["id"] for row in page["items"]}
    assert {"water-001", "water-004"} <= ids
    for identity in ("water-001", "water-004"):
        row = run("get_guidance", {"kind": "api", "id": identity})
        assert row["id"] == identity and row["source"] and row["caution"]
        assert row["canonicalUrl"].startswith("https://commonindices.com/")

    empty = run("search_catalog", {"query": "zzznomatchingcatalogtermzzz"})
    assert not empty["results"] and empty["url"].startswith("https://commonindices.com/#q=")
    for kind in ("api", "dataset", "all"):
        limit = 25 if kind == "all" else 2
        response = run("search_catalog", {"query": "weather", "type": kind, "limit": limit}, modern=True)
        assert len(response["results"]) == response["count"] == limit
        env = {"REQUEST_METHOD": "GET", "PATH_INFO": "/api/catalog",
               "QUERY_STRING": f"_route=compact&q=weather&type={kind}&limit={limit}"}
        replies: list[tuple[int, dict]] = []
        body = b"".join(gateway.app(env, lambda code, headers: replies.append((int(code[:3]), dict(headers)))))
        (status, headers), = replies
        assert status == 200 and json.loads(body) == response
        for key in ("Cache-Control", "CDN-Cache-Control"):
            assert {"public", "s-maxage=300", "stale-while-revalidate=3600"} <= set(headers[key].split(", "))
        for match in response["results"]:
            assert match["url"].startswith("https://commonindices.com/") and match["title"]
            assert kind == "all" or match["type"] == kind
        if kind != "all":
            first = response["results"][0]
            detail = run(f"get_{kind}_details", {"slug_or_id": first["id"]}, modern=True)
            assert detail["url"] == first["url"] and detail["guidance"]["answer"]
            assert detail["source_url"] and detail["id"] == first["id"]
    print("MCP and compact search build checks passed on the release catalog.")
