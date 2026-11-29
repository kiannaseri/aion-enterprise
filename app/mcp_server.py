"""Authenticated MCP server exposing only AION's approved read-only analytics tools."""
from __future__ import annotations

import hmac
import json
import os
from contextlib import asynccontextmanager, closing
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import uvicorn
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.routing import Mount

from app.db import connect, initialize_database
from app.tools.registry import execute_tool, list_tools

load_dotenv()

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "aion_demo.sqlite3"


class BearerTokenASGI:
    """Require a dedicated bearer token for every route except health."""

    def __init__(self, app: Any, token: str) -> None:
        if len(token) < 32:
            raise ValueError("AION_MCP_TOKEN must be at least 32 characters")
        self.app = app
        self.token = token.encode("utf-8")

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if scope.get("path") == "/health":
            body = b'{"status":"ok"}'
            await send({
                "type": "http.response.start", "status": 200,
                "headers": [(b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode())],
            })
            await send({"type": "http.response.body", "body": body})
            return
        headers = dict(scope.get("headers", []))
        supplied = headers.get(b"authorization", b"").decode("latin-1")
        expected = b"Bearer " + self.token
        if not hmac.compare_digest(supplied.encode("utf-8"), expected):
            body = json.dumps({"error": "unauthorized"}).encode("utf-8")
            await send({
                "type": "http.response.start", "status": 401,
                "headers": [(b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode())],
            })
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(scope, receive, send)


def _resolve_period(db, start_date: str | None, end_date: str | None):
    latest = db.execute("SELECT MAX(operation_date) FROM daily_operations").fetchone()[0]
    if latest is None:
        return None, None
    latest_date = date.fromisoformat(latest)
    try:
        end = date.fromisoformat(end_date) if end_date else latest_date
        start = date.fromisoformat(start_date) if start_date else end - timedelta(days=29)
    except ValueError as exc:
        raise ValueError("Dates must use ISO YYYY-MM-DD format.") from exc
    if start > end:
        raise ValueError("start_date must be on or before end_date.")
    return start.isoformat(), end.isoformat()


def create_app(
    db_path: str | Path = DEFAULT_DB,
    *,
    token: str | None = None,
    allowed_hosts: list[str] | None = None,
) -> Any:
    """Create the authenticated analytics MCP ASGI application."""
    secret = token if token is not None else os.environ.get("AION_MCP_TOKEN", "")
    if len(secret) < 32:
        raise RuntimeError("Set AION_MCP_TOKEN to a random secret of at least 32 characters")
    path = Path(db_path)

    server = FastMCP(
        "AION Analytics",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=allowed_hosts or ["localhost", "127.0.0.1"],
        ),
    )

    def run_tool(name: str, start_date: str | None, end_date: str | None):
        with closing(connect(path, readonly=True)) as db:
            start, end = _resolve_period(db, start_date, end_date)
            if start is None:
                return {"tool": name, "supported": False, "data": None,
                        "evidence": [], "data_mode": "synthetic"}
            try:
                return execute_tool(name, db, start, end)
            except KeyError:
                raise ValueError("Unknown analytics tool.")

    @server.tool()
    async def list_analytics_tools() -> list[dict[str, Any]]:
        """List the fixed AION analytics tools and their input parameters."""
        return list_tools()

    @server.tool()
    async def sales_summary(start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
        """Get revenue, sales volume, production, scrap, and scrap rate for a date range."""
        return run_tool("sales_summary", start_date, end_date)

    @server.tool()
    async def top_product(start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
        """Find the best-selling product by units sold for a date range."""
        return run_tool("top_product", start_date, end_date)

    @server.tool()
    async def region_performance(start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
        """Compare revenue and units sold by region for a date range."""
        return run_tool("region_performance", start_date, end_date)

    @server.tool()
    async def scrap_by_product(start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
        """Compare production, scrap units, and scrap rate by product."""
        return run_tool("scrap_by_product", start_date, end_date)

    @server.tool()
    async def inventory_snapshot(start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
        """Get the product and region inventory snapshot on the end date."""
        return run_tool("inventory_snapshot", start_date, end_date)

    @server.tool()
    async def daily_trend(start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
        """Get daily revenue, sales, production, and scrap totals for a date range."""
        return run_tool("daily_trend", start_date, end_date)

    mcp_app = server.streamable_http_app()

    @asynccontextmanager
    async def lifespan(app: Starlette):
        async with server.session_manager.run():
            yield

    inner = Starlette(routes=[Mount("/", app=mcp_app)], lifespan=lifespan)

    return BearerTokenASGI(inner, secret)


def main() -> None:
    configured_db_path = bool(os.environ.get("AION_DATABASE_PATH"))
    path = Path(os.environ.get("AION_DATABASE_PATH", str(DEFAULT_DB)))
    if not path.exists():
        if configured_db_path:
            raise FileNotFoundError("Configured AION database path does not exist; refusing to seed synthetic data there.")
        initialize_database(path)
    app = create_app(
        path,
        allowed_hosts=[host.strip() for host in os.environ.get(
            "AION_MCP_ALLOWED_HOSTS", "localhost,127.0.0.1"
        ).split(",") if host.strip()],
    )
    uvicorn.run(
        app,
        host=os.environ.get("AION_MCP_HOST", "127.0.0.1"),
        port=int(os.environ.get("AION_MCP_PORT", "8001")),
        log_level="info",
    )


if __name__ == "__main__":
    main()
