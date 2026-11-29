from __future__ import annotations

import json
from contextlib import closing

from starlette.testclient import TestClient

from app.db import connect, initialize_database
from app.mcp_server import create_app


TOKEN = "aion-mcp-test-token-" + "x" * 40


def mcp_headers(token=TOKEN):
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }


def initialize(client):
    response = client.post("/mcp", headers=mcp_headers(), json={
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "aion-analytics-test", "version": "0.1"},
        },
    })
    assert response.status_code == 200, response.text
    return response.json()


def test_mcp_requires_bearer_token_and_keeps_health_public(tmp_path):
    path = tmp_path / "mcp.sqlite3"
    initialize_database(path)
    app = create_app(path, token=TOKEN, allowed_hosts=["localhost"])
    with TestClient(app, base_url="http://localhost") as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.post("/mcp", json={"jsonrpc": "2.0"}).status_code == 401
        assert client.post("/mcp", headers=mcp_headers("wrong-" + "x" * 40),
                           json={"jsonrpc": "2.0"}).status_code == 401


def test_mcp_lists_only_allowlisted_analytics_tools(tmp_path):
    path = tmp_path / "mcp.sqlite3"
    initialize_database(path)
    app = create_app(path, token=TOKEN, allowed_hosts=["localhost"])
    with TestClient(app, base_url="http://localhost") as client:
        initialize(client)
        response = client.post("/mcp", headers=mcp_headers(), json={
            "jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {},
        })
        assert response.status_code == 200, response.text
        names = {item["name"] for item in response.json()["result"]["tools"]}
        assert names == {
            "list_analytics_tools", "sales_summary", "top_product",
            "region_performance", "scrap_by_product", "inventory_snapshot",
            "daily_trend",
        }


def test_mcp_tool_call_returns_deterministic_sql_evidence(tmp_path):
    path = tmp_path / "mcp.sqlite3"
    initialize_database(path)
    app = create_app(path, token=TOKEN, allowed_hosts=["localhost"])
    with TestClient(app, base_url="http://localhost") as client:
        initialize(client)
        response = client.post("/mcp", headers=mcp_headers(), json={
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "sales_summary", "arguments": {}},
        })
        assert response.status_code == 200, response.text
        payload = json.dumps(response.json(), ensure_ascii=False)
        assert "97020435000" in payload
        assert "daily_operations" in payload
        assert "fixed parameterized SQL aggregation" in payload


def test_mcp_tool_call_honors_date_range(tmp_path):
    path = tmp_path / "mcp.sqlite3"
    initialize_database(path)
    app = create_app(path, token=TOKEN, allowed_hosts=["localhost"])
    with TestClient(app, base_url="http://localhost") as client:
        initialize(client)
        response = client.post("/mcp", headers=mcp_headers(), json={
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {"name": "daily_trend", "arguments": {
                "start_date": "2026-01-10", "end_date": "2026-01-19",
            }},
        })
        assert response.status_code == 200, response.text
        payload = json.dumps(response.json(), ensure_ascii=False)
        assert "2026-01-10" in payload and "2026-01-19" in payload
        assert payload.count("operation_date") >= 10


def test_mcp_tools_cannot_mutate_database(tmp_path):
    path = tmp_path / "mcp.sqlite3"
    initialize_database(path)
    app = create_app(path, token=TOKEN, allowed_hosts=["localhost"])
    with TestClient(app, base_url="http://localhost") as client:
        initialize(client)
        client.post("/mcp", headers=mcp_headers(), json={
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {"name": "top_product", "arguments": {}},
        })
    with closing(connect(path, readonly=True)) as db:
        assert db.execute("SELECT COUNT(*) FROM daily_operations").fetchone()[0] == 1080


def test_mcp_rejects_short_bearer_secret(tmp_path):
    path = tmp_path / "mcp.sqlite3"
    initialize_database(path)
    try:
        create_app(path, token="too-short", allowed_hosts=["localhost"])
    except RuntimeError as exc:
        assert "at least 32 characters" in str(exc)
    else:
        raise AssertionError("short MCP secret was accepted")
