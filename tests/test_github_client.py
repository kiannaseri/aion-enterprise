from __future__ import annotations

import asyncio

import httpx
import pytest

from bridge.github_client import BridgeError, GitHubBridge


def run(coro):
    return asyncio.run(coro)


def make_bridge(handler):
    transport = httpx.MockTransport(handler)
    return GitHubBridge("test-token", "owner/repo", transport=transport)


def test_create_task_ensures_label_and_creates_issue():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.method == "GET" and request.url.path.endswith("/labels/aion-bridge"):
            return httpx.Response(404, json={"message": "Not Found"})
        if request.method == "POST" and request.url.path.endswith("/labels"):
            return httpx.Response(201, json={"name": "aion-bridge"})
        if request.method == "POST" and request.url.path.endswith("/issues"):
            payload = __import__("json").loads(request.content)
            assert payload["labels"] == ["aion-bridge"]
            assert "AION-BRIDGE:TASK" in payload["body"]
            return httpx.Response(201, json={"number": 7, "title": payload["title"], "state": "open", "html_url": "https://github.com/owner/repo/issues/7", "body": payload["body"]})
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    bridge = make_bridge(handler)
    result = run(bridge.create_task("Review design", "Check the protocol"))
    run(bridge.close())
    assert result["number"] == 7
    assert calls == [
        ("GET", "/repos/owner/repo/labels/aion-bridge"),
        ("POST", "/repos/owner/repo/labels"),
        ("POST", "/repos/owner/repo/issues"),
    ]


def test_list_tasks_filters_pull_requests():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["labels"] == "aion-bridge"
        return httpx.Response(200, json=[
            {"number": 1, "title": "Task", "state": "open", "html_url": "u1", "labels": [{"name": "aion-bridge"}]},
            {"number": 2, "title": "PR", "state": "open", "html_url": "u2", "labels": [{"name": "aion-bridge"}], "pull_request": {"url": "api"}},
            {"number": 3, "title": "Other", "state": "open", "labels": [{"name": "other"}]},
        ])

    bridge = make_bridge(handler)
    result = run(bridge.list_tasks())
    run(bridge.close())
    assert [item["number"] for item in result] == [1]


def test_get_task_rejects_non_bridge_issue():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"number": 9, "labels": [{"name": "other"}]})

    bridge = make_bridge(handler)
    with pytest.raises(BridgeError, match="not an AION Bridge task"):
        run(bridge.get_task(9))
    run(bridge.close())


def test_create_task_validates_inputs_before_network_call():
    bridge = make_bridge(lambda request: (_ for _ in ()).throw(AssertionError("network should not be called")))
    with pytest.raises(ValueError):
        run(bridge.create_task("", "description"))
    with pytest.raises(ValueError):
        run(bridge.create_task("Title", "description", assigned_to="unknown"))
    run(bridge.close())


def test_update_status_rejects_unknown_status():
    bridge = make_bridge(lambda request: (_ for _ in ()).throw(AssertionError("network should not be called")))
    with pytest.raises(ValueError):
        run(bridge.update_status(1, "delete_everything"))
    run(bridge.close())


def test_get_task_includes_bridge_comments_in_chronological_order():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path.endswith("/comments"):
            return httpx.Response(200, json=[
                {"html_url": "c1", "user": {"login": "claude"}, "created_at": "2026-01-01T00:00:00Z", "body": "<!-- AION-BRIDGE:RESULT -->\\nDone"},
                {"html_url": "c2", "user": {"login": "other"}, "created_at": "2026-01-02T00:00:00Z", "body": "ordinary comment"},
                {"html_url": "c3", "user": {"login": "chatgpt"}, "created_at": "2026-01-03T00:00:00Z", "body": "<!-- AION-BRIDGE:REVIEW -->\\nLooks good"},
            ])
        return httpx.Response(200, json={"number": 10, "title": "Task", "state": "open", "html_url": "issue", "labels": [{"name": "aion-bridge"}]})

    bridge = make_bridge(handler)
    result = run(bridge.get_task(10))
    run(bridge.close())
    assert [comment["url"] for comment in result["comments"]] == ["c1", "c3"]
    assert calls == ["/repos/owner/repo/issues/10", "/repos/owner/repo/issues/10/comments"]
