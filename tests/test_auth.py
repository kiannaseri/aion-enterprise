from __future__ import annotations

import asyncio

from bridge.server import BearerAuthASGI, CURRENT_ACTOR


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

    app = BearerAuthASGI(downstream, {"claude": "x" * 40})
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
    app = BearerAuthASGI(downstream, {"chatgpt": token})
    messages = run_asgi(app, [(b"authorization", f"Bearer {token}".encode())])
    assert called == [True]
    assert messages[0]["status"] == 200


def test_bearer_token_sets_trusted_actor_and_resets_context():
    observed = []

    async def downstream(scope, receive, send):
        observed.append(CURRENT_ACTOR.get())
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    claude_token = "c" * 40
    chatgpt_token = "g" * 40
    app = BearerAuthASGI(downstream, {"claude": claude_token, "chatgpt": chatgpt_token})
    assert run_asgi(app, [(b"authorization", f"Bearer {claude_token}".encode())])[0]["status"] == 200
    assert run_asgi(app, [(b"authorization", f"Bearer {chatgpt_token}".encode())])[0]["status"] == 200
    assert observed == ["claude", "chatgpt"]
    assert CURRENT_ACTOR.get() == "unknown"


def test_actor_identities_cannot_share_the_same_bearer_token():
    import pytest

    async def downstream(scope, receive, send):
        return None

    token = "shared-secret-" + "x" * 40
    with pytest.raises(ValueError, match="distinct bearer token"):
        BearerAuthASGI(downstream, {"claude": token, "chatgpt": token})
