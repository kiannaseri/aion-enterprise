# Architecture Decision Log

Short records of decisions that materially affect AION's architecture or delivery.

## ADR-0001: Synthetic, read-only MVP
- **Status:** Accepted
- **Date:** 2026-11-29
- **Decision:** The first demonstrable MVP uses fictional synthetic data and exposes no write operations.
- **Context:** A safe, reproducible prototype is required before any company-system integration.
- **Consequences:** Demo data is labelled synthetic; calculations are deterministic and traceable; real-data integration requires separate authorization and security review.

## ADR-0002: One implementation owner per task
- **Status:** Accepted
- **Date:** 2026-11-29
- **Decision:** Every issue has exactly one implementation owner. The other assistant may review but must not independently rewrite the same task.
- **Context:** ChatGPT and Claude Web do not share a live workspace; parallel edits can conflict.
- **Consequences:** Implementation, review, test evidence, and approval are recorded separately in the issue or pull request.

## ADR-0003: Short-lived branches and pull requests
- **Status:** Accepted
- **Date:** 2026-11-29
- **Decision:** Use short-lived feature/fix branches and pull requests into main; do not introduce a permanent develop branch for the initial project.
- **Context:** A single repository owner coordinates two assistants.
- **Consequences:** Main remains the approved baseline; the owner reviews and merges pull requests.