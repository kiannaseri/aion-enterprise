from __future__ import annotations
import inspect
import sqlite3
from starlette.testclient import TestClient
from mcp.server.fastmcp import FastMCP
from bridge.server import create_app, CURRENT_ACTOR
from app.db import initialize_database

class FakeBridge:
    def __init__(self):
        self.closed = False
        self.calls = []
    async def close(self): self.closed = True
    async def list_tasks(self, state="open", limit=20): return []
    async def get_task(self, issue_number): return {"number": issue_number, "comments": []}
    async def create_task(self, title, description, assigned_to="claude", priority="normal"):
        self.calls.append({"actor": CURRENT_ACTOR.get(), "action": "create_task"})
        return {"number": 1}
    async def submit_result(self, issue_number, actor, summary, files_changed="None", tests_run="Not run"):
        self.calls.append({"issue_number": issue_number, "actor": actor, "summary": summary})
        return {"issue_number": issue_number, "actor": actor}
    async def submit_review(self, *args): return {"issue_number": args[0]}
    async def update_status(self, *args): return {"issue_number": args[0]}

def test_installed_mcp_sdk_supports_transport_security_argument():
    constructor = inspect.signature(FastMCP)
    app_factory = inspect.signature(FastMCP.streamable_http_app)
    assert "transport_security" in constructor.parameters
    assert "transport_security" not in app_factory.parameters

def test_create_app_lifespan_auth_and_real_mcp_initialize(monkeypatch, tmp_path):
    token = "bridge-test-token-" + "x" * 40
    chatgpt_token = "chatgpt-test-token-" + "y" * 40
    owner_token = "owner-test-token-" + "z" * 40
    monkeypatch.setenv("AION_BRIDGE_CLAUDE_TOKEN", token)
    monkeypatch.setenv("AION_BRIDGE_CHATGPT_TOKEN", chatgpt_token)
    monkeypatch.setenv("AION_BRIDGE_USER_TOKEN", owner_token)
    monkeypatch.delenv("AION_BRIDGE_TOKEN", raising=False)
    monkeypatch.setenv("AION_BRIDGE_ALLOWED_HOSTS", "localhost")
    bridge = FakeBridge()
    db_path = tmp_path / "unified.sqlite3"
    initialize_database(db_path)
    audit_path = tmp_path / "audit.sqlite3"
    app = create_app(bridge=bridge, db_path=db_path, audit_db_path=audit_path)
    with TestClient(app, base_url="http://localhost") as client:
        assert client.get("/health").status_code == 200
        assert client.get("/mcp").status_code == 401
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                   "Accept": "application/json, text/event-stream"}
        init = {"jsonrpc":"2.0","id":1,"method":"initialize","params":{
            "protocolVersion":"2025-03-26","capabilities":{},
            "clientInfo":{"name":"aion-bridge-test","version":"0.1"}}}
        response = client.post("/mcp", headers=headers, json=init)
        assert response.status_code == 200, response.text
        assert response.json()["result"]["serverInfo"]["name"] == "AION Enterprise"
        tools = client.post("/mcp", headers=headers,
            json={"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}})
        assert tools.status_code == 200, tools.text
        names = {tool["name"] for tool in tools.json()["result"]["tools"]}
        assert names == {"list_tasks","get_task","create_task","submit_result","submit_review","update_status",
                     "list_analytics_tools","sales_summary","top_product","region_performance",
                     "scrap_by_product","inventory_snapshot","daily_trend","get_audit_events"}
        submit_schema = next(tool for tool in tools.json()["result"]["tools"]
                             if tool["name"] == "submit_result")["inputSchema"]
        assert "actor" not in submit_schema.get("properties", {})

        sales = client.post("/mcp", headers=headers, json={
            "jsonrpc":"2.0","id":3,"method":"tools/call",
            "params":{"name":"sales_summary","arguments":{}}
        })
        assert sales.status_code == 200, sales.text
        assert "97020435000" in sales.text
        result = client.post("/mcp", headers=headers, json={
            "jsonrpc":"2.0","id":4,"method":"tools/call",
            "params":{"name":"submit_result","arguments":{
                "issue_number":42,"summary":"Claude test result","files_changed":"none","tests_run":"39 passed"
            }}
        })
        assert result.status_code == 200, result.text

        denied = client.post("/mcp", headers=headers, json={
            "jsonrpc":"2.0","id":5,"method":"tools/call",
            "params":{"name":"create_task","arguments":{
                "title":"Forbidden","description":"Claude cannot create tasks directly"
            }}
        })
        assert denied.status_code == 200
        assert denied.json()["result"]["isError"] is True

        chatgpt_headers = dict(headers)
        chatgpt_headers["Authorization"] = f"Bearer {chatgpt_token}"
        allowed = client.post("/mcp", headers=chatgpt_headers, json={
            "jsonrpc":"2.0","id":6,"method":"tools/call",
            "params":{"name":"create_task","arguments":{
                "title":"Allowed","description":"Created by ChatGPT"
            }}
        })
        assert allowed.status_code == 200
        assert allowed.json()["result"]["isError"] is False

        denied_audit = client.post("/mcp", headers=headers, json={
            "jsonrpc":"2.0","id":7,"method":"tools/call",
            "params":{"name":"get_audit_events","arguments":{"limit":20}}
        })
        assert denied_audit.json()["result"]["isError"] is True

        owner_headers = dict(headers)
        owner_headers["Authorization"] = f"Bearer {owner_token}"
        audit_response = client.post("/mcp", headers=owner_headers, json={
            "jsonrpc":"2.0","id":8,"method":"tools/call",
            "params":{"name":"get_audit_events","arguments":{"limit":20}}
        })
        assert audit_response.status_code == 200
        assert audit_response.json()["result"]["isError"] is False
        assert "sales_summary" in audit_response.text
    assert bridge.closed is True
    assert bridge.calls[0]["actor"] == "claude"
    assert bridge.calls[1]["actor"] == "chatgpt"
    with sqlite3.connect(audit_path) as db:
        events = db.execute("SELECT actor, action, outcome FROM audit_events ORDER BY id").fetchall()
    assert ("claude", "sales_summary", "success") in events
    assert ("claude", "submit_result", "success") in events
    assert ("claude", "create_task", "failure") in events
    assert ("chatgpt", "create_task", "success") in events

def test_create_app_rejects_short_token(monkeypatch):
    monkeypatch.delenv("AION_BRIDGE_CLAUDE_TOKEN", raising=False)
    monkeypatch.delenv("AION_BRIDGE_CHATGPT_TOKEN", raising=False)
    monkeypatch.delenv("AION_BRIDGE_USER_TOKEN", raising=False)
    monkeypatch.setenv("AION_BRIDGE_TOKEN", "short")
    try:
        create_app(bridge=FakeBridge())
    except RuntimeError as exc:
        assert "at least 32 characters" in str(exc)
    else:
        raise AssertionError("short token was accepted")


def test_missing_explicit_database_path_is_not_seeded(monkeypatch, tmp_path):
    token = "owner-test-token-" + "x" * 40
    monkeypatch.setenv("AION_BRIDGE_USER_TOKEN", token)
    missing = tmp_path / "does-not-exist.sqlite3"
    try:
        create_app(bridge=FakeBridge(), db_path=missing)
    except FileNotFoundError as exc:
        assert "refusing to seed synthetic data" in str(exc)
    else:
        raise AssertionError("missing configured database path was silently seeded")
    assert not missing.exists()


def test_bearer_auth_rate_limits_each_actor_and_exempts_health(monkeypatch, tmp_path):
    token = "owner-rate-limit-token-" + "x" * 40
    monkeypatch.setenv("AION_BRIDGE_USER_TOKEN", token)
    monkeypatch.delenv("AION_BRIDGE_CLAUDE_TOKEN", raising=False)
    monkeypatch.delenv("AION_BRIDGE_CHATGPT_TOKEN", raising=False)
    monkeypatch.delenv("AION_BRIDGE_TOKEN", raising=False)
    monkeypatch.setenv("AION_BRIDGE_ALLOWED_HOSTS", "localhost")
    monkeypatch.setenv("AION_MCP_RATE_LIMIT_PER_MINUTE", "1")
    bridge = FakeBridge()
    db_path = tmp_path / "rate-limit.sqlite3"
    initialize_database(db_path)
    app = create_app(bridge=bridge, db_path=db_path, audit_db_path=tmp_path / "audit.sqlite3")
    headers = {"Authorization": f"Bearer {token}"}
    with TestClient(app, base_url="http://localhost") as client:
        assert client.get("/health").status_code == 200
        first = client.get("/not-a-route", headers=headers)
        second = client.get("/not-a-route", headers=headers)
        assert first.status_code == 404
        assert second.status_code == 429
        assert second.json() == {"error": "rate_limited"}
        assert int(second.headers["retry-after"]) >= 1


def test_bearer_auth_rejects_invalid_rate_limit_configuration():
    from bridge.server import BearerAuthASGI
    async def app(scope, receive, send):
        return None
    try:
        BearerAuthASGI(app, {"user": "u" * 40}, requests_per_minute=0)
    except ValueError as exc:
        assert "at least one request per minute" in str(exc)
    else:
        raise AssertionError("zero rate limit was accepted")
