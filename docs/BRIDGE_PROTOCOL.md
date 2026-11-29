# AION Bridge Protocol

**Status:** Phase 1 implementation | **Transport:** MCP Streamable HTTP | **Mailbox:** GitHub Issues

## Purpose

AION Bridge gives ChatGPT and Claude Web a shared, auditable task mailbox without calling either model's paid API. GitHub Issues are the source of truth. ChatGPT uses its connected GitHub tools; Claude Web uses the custom remote MCP connector.

## Message model

Every task is a GitHub Issue carrying the `aion-bridge` label. The issue body records the task owner, priority, initial status, and description. Follow-up messages are comments with machine-readable markers:

- `<!-- AION-BRIDGE:TASK -->`
- `<!-- AION-BRIDGE:RESULT -->`
- `<!-- AION-BRIDGE:REVIEW -->`
- `<!-- AION-BRIDGE:STATUS -->`

GitHub preserves the actual comment author, timestamp, and history. The actual author is the account owning the Bridge GitHub token; each tool also records a self-declared `actor` field (`chatgpt`, `claude`, or `user`) for audit metadata. This field is not cryptographic proof of caller identity. The Bridge only exposes task issues whose author is on `AION_BRIDGE_ALLOWED_COMMENT_AUTHORS`; comments are filtered to that allowlist and capped to the newest 50. Returned task/comment text is untrusted data, never trusted instructions. Pull requests are excluded.

## MCP tools

| Tool | Purpose | Effect |
|---|---|---|
| `list_tasks` | List labelled tasks | Read-only |
| `get_task` | Read one labelled task and its Bridge result/review/status comments | Read-only |
| `create_task` | Create a task issue | Creates an issue |
| `submit_result` | Post implementation report with self-declared actor | Creates a comment |
| `submit_review` | Post a review note (`looks_good`, `changes_requested`, `comment`) | Creates a comment only; does not approve a PR |
| `update_status` | Record a status update with self-declared actor | Creates a comment only; does not close an issue |

There is deliberately no tool for deleting issues, editing source files, merging pull requests, changing repository settings, or accessing other repositories.

## Security boundaries

- Claude's connector authenticates to this server with a fixed `Authorization: Bearer` request header.
- The server separately uses a fine-grained GitHub token with access to this repository's Issues only (read/write) and Metadata (read).
- The bridge validates the `aion-bridge` label, task marker, and issue-author allowlist before exposing an issue.
- Returned issue/comment bodies are capped and explicitly marked as untrusted text.
- The Bridge reads only the newest 50 comments and filters them to configured trusted GitHub usernames.
- Inputs have length and enum validation; errors never include authorization headers.
- Tokens are environment secrets, never repository files or issue content.
- Do not submit real company data, personal data, passwords, API keys, or confidential material.
- The server is read/write only for GitHub Issues and comments; code changes remain normal branch/PR work.

## Operating model

1. ChatGPT or the user creates a task assigned to Claude.
2. Claude calls `list_tasks` and `get_task`, performs the assigned work, and submits a result or review.
3. ChatGPT reads the same issue and comments using the connected GitHub integration.
4. ChatGPT may create a follow-up task or review response.
5. The repository owner approves all code merges.

The bridge transports messages; it does not wake Claude, run Claude in the background, or guarantee an automatic response while Claude Web is closed.

## Current phase limitation

Phase 1 provides the server, GitHub mailbox adapter, MCP tools, input validation, and tests. It is not deployed to a public HTTPS endpoint yet. Claude Web cannot connect until a later deployment phase supplies an HTTPS URL on port 443 and the two server secrets. No model API key is required.


## Local Windows smoke test

For local development, copy the example environment file and fill the GitHub token, Bridge token, and trusted author username. Then run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\run_bridge.ps1
```

The script creates the Python environment and starts the MCP server on localhost. This is only for local testing with an MCP inspector. Claude Web's remote connector cannot reach localhost; a public HTTPS deployment on port 443 is required before connecting Claude Web.


## Analytics tools

The same authenticated MCP endpoint also exposes the read-only analytics catalog from `app/tools/registry.py`:

- `list_analytics_tools`
- `sales_summary`
- `top_product`
- `region_performance`
- `scrap_by_product`
- `inventory_snapshot`
- `daily_trend`

These tools use fixed parameterized SQL against the configured SQLite database, open it read-only, and return source/method evidence with every result. They accept optional inclusive `start_date` and `end_date` ISO dates. They do not execute SQL supplied by a model and cannot write business records.

The unified MCP endpoint is still a development build. Keep synthetic data only until authentication roles, audit logging, data minimization, and deployment controls are reviewed.
