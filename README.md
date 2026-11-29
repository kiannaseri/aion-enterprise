# AION Enterprise

**Explainable enterprise intelligence, built with evidence-first AI.**

AION is an early-stage project exploring how organizations can turn operational data into reliable insights, decision support, and carefully controlled workflows.

> **Current stage:** Local synthetic-data MVP. The dashboard, date-scoped KPIs, deterministic analyst, allowlisted tool registry, optional local Ollama agent, and unified collaboration/analytics MCP server are implemented. No production integrations are present.

## MVP direction
- A compact operational dashboard.
- Clearly labelled synthetic operational data.
- One AI analyst that uses deterministic, explicitly permitted tools.
- Evidence-backed answers: code calculates, AI explains.
- Local-first development and automated tests.

## Safety principles
- No real company data or production connections without explicit authorization.
- No autonomous ERP writes, payments, or consequential actions.
- No secrets or credentials committed to the repository.
- Human approval is required before any external or consequential action.

## Project documentation
- [Architecture](docs/ARCHITECTURE.md)
- [Architecture decisions](docs/DECISIONS.md)
- [Synthetic data dictionary](docs/DATA_DICTIONARY.md)
- [AI provider and local agent](docs/AI_PROVIDER.md)
- [Read-only tool registry](docs/TOOL_REGISTRY.md)
- [Unified MCP collaboration protocol](docs/BRIDGE_PROTOCOL.md)
- [Claude Web connector setup](docs/CLAUDE_WEB_SETUP.md)
- [Container deployment](docs/DEPLOYMENT.md)
- [Operations, backups, restore, and incident runbook](docs/OPERATIONS_RUNBOOK.md)
- [Read-only CSV import preview](docs/CSV_IMPORT.md)
- [MVP implementation notes](docs/MVP_DAY1.md)
- [Changelog](CHANGELOG.md)
- [Security policy](SECURITY.md)
- [AI collaboration and review protocol](docs/AI_REVIEW_PROTOCOL.md)

## Project status
The current prototype uses FastAPI and SQLite with fictional, deterministic data. SQL remains the source of every numeric fact. An optional local Ollama model can select only from the fixed tool allowlist and explain SQL results; it is disabled by default and no paid cloud model API is used. The unified MCP server exposes collaboration and read-only analytics tools behind actor-specific bearer tokens. All changes remain in feature branches and require review before merge.

## Collaboration
Every task should have one implementation owner and a separate reviewer. Changes are proposed through short-lived branches and pull requests. The repository owner approves merges into main.

## License
See [LICENSE](LICENSE).

## Run locally (Windows)

1. Install Python 3.11 and make sure the `py` launcher is available.
2. Open PowerShell in the repository folder.
3. Run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\run_aion.ps1
```

4. Open http://127.0.0.1:8000.

The script creates a local virtual environment and installs the pinned project dependency ranges. It uses only fictional synthetic data. Stop the server with Ctrl+C.
