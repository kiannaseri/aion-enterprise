# AION Enterprise — Architecture

**Status:** Initial draft | **Date:** 2026-11-29

## Product direction
AION is an enterprise intelligence prototype for explainable, evidence-backed operational analysis and decision support. The first milestone is a local, read-only demonstration using clearly fictional synthetic data.

## MVP scope
- A compact operational dashboard with a documented set of KPIs.
- A synthetic dataset with documented fields and generation rules.
- One AI analyst workflow using explicitly permitted deterministic tools.
- Evidence and calculation details attached to analytical answers.
- Automated tests and reproducible local setup instructions.

## Explicitly out of scope until separately approved
- Real company data or production-system connections.
- ERP write access or autonomous business actions.
- Payments, employee decisions, or other high-impact automated decisions.
- Multi-agent orchestration, complex forecasting, and digital-twin simulation.
- Paid infrastructure or external deployment.

## Design principles
1. Deterministic code and queries calculate metrics; the language model explains results.
2. Every numeric claim must be traceable to a query, calculation, and source records.
3. Read-only by default; enforce this in code and permissions, not only prompts.
4. Synthetic data must be clearly labelled as synthetic.
5. Apply least privilege to every tool and data connection.
6. Require human approval for future external or consequential actions.
7. Document and verify setup, test, and run commands.

## Proposed technology direction (not yet approved)
- Backend: Python with FastAPI.
- Data store: SQLite for the local synthetic-data MVP.
- Validation and tests: Pydantic and pytest.
- Frontend: select the smallest maintainable option after repository inspection.
- LLM: provider adapter configured through environment variables; tests must run without a live model API.

These are proposals, not permission to add dependencies before the implementation plan is reviewed.

## Trust boundaries
- Never commit environment files, API keys, credentials, personal data, or company data.
- Do not use real company data or connect to company systems without explicit authorization.
- Treat model output as untrusted input and validate all tool arguments.
- Do not log secrets or sensitive records.

## Quality gates
- Tests pass and the exact command and observed result are recorded.
- Documentation matches actual behavior.
- No secrets or real business data are present in the diff.
- A reviewer inspects the diff and records findings.
- Repository owner approves any merge into main.

## Open decisions
Record material unresolved choices in DECISIONS.md. Do not silently turn a proposal into an implementation commitment.