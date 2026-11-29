"""Append-only audit records for AION MCP tool invocations."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class AuditLog:
    """Persist minimal metadata; never store prompts, secrets, or result payloads."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    outcome TEXT NOT NULL CHECK(outcome IN ('success', 'failure')),
                    resource_id TEXT,
                    details_json TEXT NOT NULL
                )"""
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_audit_occurred_at ON audit_events(occurred_at)"
            )

    def record(
        self,
        *,
        actor: str,
        action: str,
        outcome: str = "success",
        resource_id: str | int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        if actor not in {"claude", "chatgpt", "user"}:
            actor = "unknown"
        if outcome not in {"success", "failure"}:
            raise ValueError("outcome must be success or failure")
        safe_details = details or {}
        # Keep audit metadata deliberately small and non-sensitive.
        encoded = json.dumps(safe_details, ensure_ascii=False, separators=(",", ":"))
        if len(encoded) > 2000:
            encoded = json.dumps({"truncated": True})
        with sqlite3.connect(self.path, timeout=5) as db:
            db.execute(
                """INSERT INTO audit_events
                   (occurred_at, actor, action, outcome, resource_id, details_json)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    datetime.now(timezone.utc).isoformat(),
                    actor,
                    action[:100],
                    outcome,
                    str(resource_id)[:100] if resource_id is not None else None,
                    encoded,
                ),
            )
