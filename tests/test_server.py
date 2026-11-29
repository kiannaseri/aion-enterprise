from __future__ import annotations
import inspect
from starlette.testclient import TestClient
from mcp.server.fastmcp import FastMCP
from bridge.server import create_app
from app.db import initialize_database

class FakeBridge:
    def __init__(self): self.closed = False
    async def close(self): self.closed = True
    async def list_tasks(self, state="open", limit=20): return []
    async def get_task(self, issue_number): return {"number": issue_number, "comments": []}
    async def create_task(self, *args): return {"number": 1}
    async def submit_result(self, *args): return {"issue_number": args[0]}
    async def submit_review(self, *args): return {"issue_number": args[0]}
    async def update_status(self, *args): return {"issue_number": args[0]}

def test_installed_mcp_sdk_supports_transport_security_argument():
    constructor = inspect.signature(FastMCP)
    app_factory = inspect.signature(FastMCP.streamable_http_app)
    assert "transport_security" in constructor.parameters
    assert "transport_security" not in app_factory.parameters

def test_create_app_lifespan_auth_and_real_mcp_initialize(monkeypatch, tmp_path):
    token = "bridge-test-token-" + "x" * 40
    monkeypatch.setenv("AION_BRIDGE_TOKEN", token)
    monkeypatch.setenv("AION_BRIDGE_ALLOWED_HOSTS", "localhost")
    bridge = FakeBridge()
    db_path = tmp_path / "unified.sqlite3"
    initialize_database(db_path)
    app = create_app(bridge=bridge, db_path=db_path)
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
                     "scrap_by_product","inventory_snapshot","daily_trend"}

        sales = client.post("/mcp", headers=headers, json={
            "jsonrpc":"2.0","id":3,"method":"tools/call",
            "params":{"name":"sales_summary","arguments":{}}
        })
        assert sales.status_code == 200, sales.text
        assert "97020435000" in sales.text
    assert bridge.closed is True

def test_create_app_rejects_short_token(monkeypatch):
    monkeypatch.setenv("AION_BRIDGE_TOKEN", "short")
    try:
        create_app(bridge=FakeBridge())
    except RuntimeError as exc:
        assert "at least 32 characters" in str(exc)
    else:
        raise AssertionError("short token was accepted")
