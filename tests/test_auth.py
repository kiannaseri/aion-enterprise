from __future__ import annotations

import asyncio

from bridge.server import BearerAuthASGI


def run_asgi(app, headers):
    messages = []
    scope = {"type": "http", "method": "GET", "path": "/mcp", "headers": headers}

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        messages.append(message)

    asyncio.run(app(scope, receive, send))
    return messages


def test_missing_or_wrong_token_is_rejected():
    async def downstream(scope, receive, send):
        raise AssertionError("downstream must not be called")

    app = BearerAuthASGI(downstream, "x" * 40)
    messages = run_asgi(app, [])
    assert messages[0]["status"] == 401
    wrong = run_asgi(app, [(b"authorization", b"Bearer " + b"y" * 40)])
    assert wrong[0]["status"] == 401


def test_correct_token_reaches_downstream():
    called = []

    async def downstream(scope, receive, send):
        called.append(True)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    token = "t" * 40
    app = BearerAuthASGI(downstream, token)
    messages = run_asgi(app, [(b"authorization", f"Bearer {token}".encode())])
    assert called == [True]
    assert messages[0]["status"] == 200
