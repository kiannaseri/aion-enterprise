# AION Enterprise — Implementation Handoff

## Current gate: repository foundation and inspection
Do not start application implementation until the repository owner approves the inspection report and the first implementation issue.

## Gate 1 — inspect only
Report the following, based on the actual repository and environment:
- Current branch, working tree status, and recent commits.
- Full tracked file tree and existing project stack.
- Existing setup, run, and test commands, if any.
- Reusable components and existing conventions.
- Risks, conflicts, missing configuration, and security concerns.
- The smallest implementation plan for the synthetic, read-only MVP.
- Exact files proposed for the first implementation issue.

Do not modify files, install dependencies, create secrets, connect to company systems, or use real business data during Gate 1.

## MVP constraints
- Synthetic data only, visibly labelled.
- Read-only data access; no mutation tools or write-capable credentials.
- Deterministic code calculates metrics; the model explains them.
- Answers containing numeric claims must expose supporting evidence.
- The app and tests must work without a live LLM API key.
- No real company data, production integrations, paid infrastructure, or public deployment without explicit owner approval.

## Collaboration contract
- One implementation owner per issue; the other assistant is reviewer.
- Record the exact files changed and the commands actually run.
- Never claim a test passed unless it was run and observed.
- Reviewers who did not execute the code must label their work static review.
- Record findings with severity, file path, line reference, and rationale.
- The repository owner makes product decisions and approves merges into main.

## First response expected from an implementer
Return the Gate 1 inspection report only. Stop and wait for approval. Do not begin implementation.