"""Small, allowlisted GitHub Issues client used as AION Bridge's shared inbox/outbox."""
from __future__ import annotations

from typing import Any

import httpx


class BridgeError(RuntimeError):
    """Raised when a bridge operation cannot be completed safely."""


class GitHubBridge:
    def __init__(
        self,
        token: str,
        repository: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not token or not token.strip():
            raise ValueError("A GitHub token is required")
        if repository.count("/") != 1 or any(not part for part in repository.split("/")):
            raise ValueError("Repository must use owner/name format")
        self.repository = repository
        self._client = httpx.AsyncClient(
            base_url="https://api.github.com",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token.strip()}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "AION-Bridge/0.1",
            },
            timeout=15.0,
            transport=transport,
        )

    async def close(self) -> None:
        await self._client.aclose()

    @property
    def _issues_path(self) -> str:
        return f"/repos/{self.repository}/issues"

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        response = await self._client.request(method, path, **kwargs)
        if response.status_code >= 400:
            # Never include request headers or token values in surfaced errors.
            detail = response.text[:500]
            raise BridgeError(f"GitHub API returned {response.status_code}: {detail}")
        if response.status_code == 204:
            return None
        return response.json()

    async def _ensure_label(self) -> None:
        label_path = f"/repos/{self.repository}/labels/aion-bridge"
        try:
            await self._request("GET", label_path)
        except BridgeError as exc:
            if "returned 404" not in str(exc):
                raise
            await self._request(
                "POST",
                f"/repos/{self.repository}/labels",
                json={
                    "name": "aion-bridge",
                    "color": "1D76DB",
                    "description": "AION Bridge coordination issue",
                },
            )

    @staticmethod
    def _is_bridge_issue(issue: dict[str, Any]) -> bool:
        if "pull_request" in issue:
            return False
        return any(label.get("name") == "aion-bridge" for label in issue.get("labels", []))

    async def create_task(
        self,
        title: str,
        description: str,
        assigned_to: str = "claude",
        priority: str = "normal",
    ) -> dict[str, Any]:
        title = title.strip()
        description = description.strip()
        if not title or len(title) > 160:
            raise ValueError("Title must contain 1-160 characters")
        if not description or len(description) > 12000:
            raise ValueError("Description must contain 1-12000 characters")
        if assigned_to not in {"chatgpt", "claude", "user"}:
            raise ValueError("assigned_to must be chatgpt, claude, or user")
        if priority not in {"low", "normal", "high", "urgent"}:
            raise ValueError("priority must be low, normal, high, or urgent")

        await self._ensure_label()
        body = (
            "<!-- AION-BRIDGE:TASK -->\n"
            "## AION Bridge task\n\n"
            f"- **Assigned to:** {assigned_to}\n"
            f"- **Priority:** {priority}\n"
            "- **Status:** queued\n\n"
            "## Description\n\n"
            f"{description}\n\n"
            "---\n"
            "Use AION Bridge tools to submit results or reviews. Do not add secrets or real company data."
        )
        issue = await self._request(
            "POST",
            self._issues_path,
            json={"title": f"[AION] {title}", "body": body, "labels": ["aion-bridge"]},
        )
        return self._task_summary(issue)

    @staticmethod
    def _task_summary(issue: dict[str, Any]) -> dict[str, Any]:
        return {
            "number": issue.get("number"),
            "title": issue.get("title"),
            "state": issue.get("state"),
            "url": issue.get("html_url"),
            "updated_at": issue.get("updated_at"),
            "body": issue.get("body"),
        }

    async def list_tasks(self, state: str = "open", limit: int = 20) -> list[dict[str, Any]]:
        if state not in {"open", "closed", "all"}:
            raise ValueError("state must be open, closed, or all")
        if not 1 <= limit <= 50:
            raise ValueError("limit must be between 1 and 50")
        items = await self._request(
            "GET",
            self._issues_path,
            params={"state": state, "labels": "aion-bridge", "per_page": limit, "sort": "updated", "direction": "desc"},
        )
        return [self._task_summary(item) for item in items if self._is_bridge_issue(item)]

    async def get_task(self, issue_number: int) -> dict[str, Any]:
        self._validate_issue_number(issue_number)
        issue = await self._request("GET", f"{self._issues_path}/{issue_number}")
        if not self._is_bridge_issue(issue):
            raise BridgeError("Issue is not an AION Bridge task")
        comments = await self._request(
            "GET",
            f"{self._issues_path}/{issue_number}/comments",
            params={"per_page": 100, "sort": "created", "direction": "asc"},
        )
        summary = self._task_summary(issue)
        summary["comments"] = [
            {
                "url": comment.get("html_url"),
                "author": (comment.get("user") or {}).get("login"),
                "created_at": comment.get("created_at"),
                "body": comment.get("body"),
            }
            for comment in comments
            if any(
                marker in (comment.get("body") or "")
                for marker in (
                    "AION-BRIDGE:RESULT",
                    "AION-BRIDGE:REVIEW",
                    "AION-BRIDGE:STATUS",
                )
            )
        ]
        return summary

    @staticmethod
    def _validate_issue_number(issue_number: int) -> None:
        if isinstance(issue_number, bool) or not isinstance(issue_number, int) or issue_number < 1:
            raise ValueError("issue_number must be a positive integer")

    async def _add_comment(self, issue_number: int, marker: str, body: str) -> dict[str, Any]:
        self._validate_issue_number(issue_number)
        if not body.strip() or len(body) > 12000:
            raise ValueError("Comment must contain 1-12000 characters")
        await self.get_task(issue_number)
        comment = await self._request(
            "POST",
            f"{self._issues_path}/{issue_number}/comments",
            json={"body": f"<!-- AION-BRIDGE:{marker} -->\n{body.strip()}"},
        )
        return {"issue_number": issue_number, "comment_url": comment.get("html_url")}

    async def submit_result(self, issue_number: int, summary: str, files_changed: str = "None", tests_run: str = "Not run") -> dict[str, Any]:
        content = (
            "## Implementation result\n\n"
            f"**Summary**\n{summary.strip()}\n\n"
            f"**Files changed**\n{files_changed.strip()}\n\n"
            f"**Tests actually run**\n{tests_run.strip()}\n\n"
            "Do not interpret unexecuted tests as passing."
        )
        return await self._add_comment(issue_number, "RESULT", content)

    async def submit_review(self, issue_number: int, verdict: str, findings: str) -> dict[str, Any]:
        if verdict not in {"approved", "changes_requested", "comment"}:
            raise ValueError("verdict must be approved, changes_requested, or comment")
        content = f"## Review: {verdict}\n\n{findings.strip()}"
        return await self._add_comment(issue_number, "REVIEW", content)

    async def update_status(self, issue_number: int, status: str, note: str = "") -> dict[str, Any]:
        allowed = {"queued", "in_progress", "blocked", "in_review", "completed"}
        if status not in allowed:
            raise ValueError(f"status must be one of: {', '.join(sorted(allowed))}")
        content = f"## Status update\n\n**Status:** {status}\n\n{note.strip()}".strip()
        return await self._add_comment(issue_number, "STATUS", content)
