import sqlite3

import pytest

from bridge.audit import AuditLog


def test_audit_log_records_minimal_actor_action_and_outcome(tmp_path):
    path = tmp_path / "audit.sqlite3"
    audit = AuditLog(path)
    audit.record(
        actor="claude",
        action="sales_summary",
        details={"start_date": "2026-01-01", "end_date": "2026-01-30"},
    )
    audit.record(actor="chatgpt", action="submit_review", outcome="failure", resource_id=9)
    with sqlite3.connect(path) as db:
        rows = db.execute(
            "SELECT actor, action, outcome, resource_id, details_json FROM audit_events ORDER BY id"
        ).fetchall()
    assert rows[0][0:3] == ("claude", "sales_summary", "success")
    assert '"start_date":"2026-01-01"' in rows[0][4]
    assert rows[1][0:4] == ("chatgpt", "submit_review", "failure", "9")


def test_audit_log_sanitizes_unknown_actor_and_bounds_metadata(tmp_path):
    path = tmp_path / "audit.sqlite3"
    audit = AuditLog(path)
    audit.record(actor="untrusted", action="x" * 200, details={"large": "y" * 3000})
    with sqlite3.connect(path) as db:
        actor, action, details = db.execute(
            "SELECT actor, action, details_json FROM audit_events"
        ).fetchone()
    assert actor == "unknown"
    assert len(action) == 100
    assert details == '{"truncated": true}'


def test_audit_log_rejects_invalid_outcome(tmp_path):
    audit = AuditLog(tmp_path / "audit.sqlite3")
    with pytest.raises(ValueError):
        audit.record(actor="claude", action="test", outcome="maybe")


def test_audit_log_returns_recent_events_newest_first_and_bounds_limit(tmp_path):
    audit = AuditLog(tmp_path / "audit.sqlite3")
    audit.record(actor="claude", action="first")
    audit.record(actor="chatgpt", action="second")
    audit.record(actor="user", action="third")
    recent = audit.list_recent(2)
    assert [event["action"] for event in recent] == ["third", "second"]
    assert recent[0]["actor"] == "user"
    assert audit.list_recent(500)[0]["action"] == "third"
