# Changelog

## Unreleased — Operations and recovery

- Added an operator runbook for startup checks, routine health verification, SQLite online backups, restore-drill precautions, credential rotation, shutdown, and upgrade gates.
- Added a reusable SQLite online-backup CLI with integrity verification, atomic publication, and no-overwrite protection, plus focused tests.
- Added a guarded SQLite restore CLI that requires explicit overwrite confirmation, checks source integrity, refuses live WAL/SHM sidecars, creates a verified pre-restore snapshot, and atomically replaces the target.
- Documented that backups require off-host storage, encryption, retention, and restore testing; no automated backup service is claimed.
- Exposed the existing per-actor MCP request limit in the environment example and Windows Bridge setup script.
- Linked the runbook from the README and deployment guide.

## Unreleased

- Added shared date-range filtering for KPI summary, daily trends, recent operations, insights, and analyst requests.
- Added deterministic operational insights for highest product scrap rate and leading region revenue.
- Added production volume KPI to the dashboard.
- Fixed Persian top-product intent routing.
- Anchored synthetic seed data to a fixed date and reporting windows to the latest stored date.
- Enforced read-only SQLite connections for reporting endpoints and closed connections explicitly.
- Replaced unsafe HTML interpolation for data values with DOM text rendering.
- Added deterministic expected-value, date-filter, and read-only tests.

## Unreleased — Read-only tool registry

- Added a discoverable allowlist of six fixed SQL analytics tools for sales, products, regions, scrap, inventory, and daily trends.
- Added API discovery and invocation endpoints with inclusive date-range validation.
- Added tests for tool outputs, evidence metadata, unknown tool rejection, and read-only behavior.
- Documented security boundaries and the remaining RBAC/authentication requirements.

## Unreleased — Analytics MCP

- Exposed the six approved read-only analytics tools through an authenticated Streamable HTTP MCP server.
- Added bearer-token authentication, DNS-rebinding protection, and a non-sensitive health endpoint.
- Added MCP handshake, tool discovery, evidence, date-range, and read-only tests.
- Added Windows setup/launcher scripts and connector documentation; no public deployment or live Claude connection is claimed.

## Unreleased — Unified MCP

- Combined the GitHub Issues collaboration mailbox and six read-only analytics tools behind one authenticated MCP endpoint.
- Added shared Bearer authentication, transport host validation, and lifecycle cleanup.
- Added integration coverage for the full MCP tool catalog and an end-to-end sales-summary tool call.
- Reused the same fixed SQL analytics registry for REST and MCP; no arbitrary SQL or business writes are exposed.

## Unreleased — Agent identity and audit

- Added separate Claude, ChatGPT, and owner bearer tokens; MCP actors are derived from the validated token, not caller-supplied arguments.
- Restricted task creation to ChatGPT and owner identities while allowing Claude to read tasks and submit work results/reviews/status.
- Added a separate SQLite audit log for tool actions, outcomes, actor identity, and minimal non-sensitive metadata.
- Added tests for identity mapping, permission denial, audit recording, and prevention of actor spoofing.

## Unreleased — Container deployment

- Added a non-root Python 3.11 Docker image and loopback-only Docker Compose service.
- Added persistent volume for operations and audit databases, container health checks, and Docker build verification in CI.
- Excluded local secrets and data from the Docker build context.
- Documented network, secret, and production readiness gates.

## Unreleased — Local tool-using agent

- Added a constrained Ollama tool-selection step that can choose only from the six approved analytics tools.
- Added `POST /api/agent/ask` with deterministic SQL execution, evidence output, optional local Persian explanation, and deterministic fallback.
- Reject unlisted model tool names; model output never supplies SQL, numeric facts, or write operations.
- Added tests for tool selection, date-range handling, invalid tool rejection, and unsupported questions.

- Added explicit no-data handling for selected periods with no source rows, preventing empty ranges from being presented as zero-valued business results.

## Unreleased — Audit review

- Added a read-only audit history query exposed through MCP to the owner identity only.
- Added bounded, newest-first audit retrieval and tests for role denial and owner access.

## Unreleased — CSV import preview

- Added a strict UTF-8 CSV validation endpoint with a 5 MB and 10,000-row limit.
- Validates the documented AION operations schema, dates, numeric fields, duplicate keys, and formula-like cells.
- Returns summary totals and at most 10 preview rows; uploads are never persisted.

## Unreleased — MCP request guard

- Added per-actor in-memory request limiting to the unified MCP bearer-auth layer.
- Return HTTP 429 with Retry-After when the configured minute window is exceeded; keep the lightweight health endpoint exempt.
- Documented the single-process limitation and configuration.
