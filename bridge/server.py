"""AION Bridge MCP server. Uses GitHub Issues as the shared, auditable mailbox."""
from __future__ import annotations

import hmac
import json
import os
from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.routing import Mount

from bridge.github_client import GitHubBridge


mcp = FastMCP("AION Bridge", stateless_http=True, json_response=True)
_bridge: GitHubBridge | None = None


def _get_bridge() -> GitHubBridge:
    if _bridge is None:
        raise RuntimeError("AION Bridge is not configured")
    return _bridge


@mcp.tool()
async def list_tasks(state: str = "open", limit: int = 20) -> list[dict[str, Any]]:
    """List AION Bridge tasks from the configured GitHub repository."""
    return await _get_bridge().list_tasks(state=state, limit=limit)


@mcp.tool()
async def get_task(issue_number: int) -> dict[str, Any]:
    """Read one AION Bridge issue. Non-Bridge issues are not exposed."""
    return await _get_bridge().get_task(issue_number)


@mcp.tool()
async def create_task(title: str, description: str, assigned_to: str = "claude", priority: str = "normal") -> dict[str, Any]:
    """Create a queued AION task. No code is changed by this operation."""
    return await _get_bridge().create_task(title, description, assigned_to, priority)


@mcp.tool()
async def submit_result(issue_number: int, summary: str, files_changed: str = "None", tests_run: str = "Not run") -> dict[str, Any]:
    """Post implementation results and truthful test evidence to a Bridge task."""
    return await _get_bridge().submit_result(issue_number, summary, files_changed, tests_run)


@mcp.tool()
async def submit_review(issue_number: int, verdict: str, findings: str) -> dict[str, Any]:
    """Post a structured review; this never approves or merges a GitHub pull request."""
    return await _get_bridge().submit_review(issue_number, verdict, findings)


@mcp.tool()
async def update_status(issue_number: int, status: str, note: str = "") -> dict[str, Any]:
    """Record task status as an auditable issue comment; it does not close the issue."""
    return await _get_bridge().update_status(issue_number, status, note)


class BearerAuthASGI:
    """Minimal ASGI bearer-token guard; compares secrets in constant time."""

    def __init__(self, app: Any, token: str) -> None:
        if len(token) < 32:
            raise ValueError("AION_BRIDGE_TOKEN must be at least 32 characters")
        self.app = app
        self.token = token.encode("utf-8")

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        supplied = headers.get(b"authorization", b"").decode("latin-1")
        expected = b"Bearer " + self.token
        if not hmac.compare_digest(supplied.encode("utf-8"), expected):
            body = json.dumps({"error": "unauthorized"}).encode("utf-8")
            await send({"type": "http.response.start", "status": 401, "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(scope, receive, send)


def create_app() -> Any:
    global _bridge
    token = os.environ.get("AION_BRIDGE_TOKEN", "")
    github_token = os.environ.get("GITHUB_TOKEN", "")
    repository = os.environ.get("AION_GITHUB_REPOSITORY", "")
    allowed_hosts = [host.strip() for host in os.environ.get("AION_BRIDGE_ALLOWED_HOSTS", "").split(",") if host.strip()]
    if len(token) < 32:
        raise RuntimeError("Set AION_BRIDGE_TOKEN to a random secret of at least 32 characters")
    if not github_token or not repository:
        raise RuntimeError("Set GITHUB_TOKEN and AION_GITHUB_REPOSITORY")
    if not allowed_hosts:
        raise RuntimeError("Set AION_BRIDGE_ALLOWED_HOSTS to the public hostname(s), without scheme or path")
    _bridge = GitHubBridge(github_token, repository)

    # The MCP SDK blocks non-local Host headers unless explicitly allowlisted.
    transport_security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed_hosts,
    )

    @asynccontextmanager
    async def lifespan(app: Starlette):
        async with mcp.session_manager.run():
            yield
        await _bridge.close()

    mcp_app = mcp.streamable_http_app(transport_security=transport_security)
    inner = Starlette(
        routes=[Mount("/", app=mcp_app)],
        lifespan=lifespan,
    )
    return BearerAuthASGI(inner, token)


def main() -> None:
    app = create_app()
    host = os.environ.get("AION_BRIDGE_HOST", "127.0.0.1")
    port = int(os.environ.get("AION_BRIDGE_PORT", "8000"))
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
