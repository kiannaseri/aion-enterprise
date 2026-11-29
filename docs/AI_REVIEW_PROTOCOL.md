# AI Collaboration and Review Protocol

## Roles
### ChatGPT
May own assigned implementation tasks, architecture, tests, documentation, and independent review tasks.

### Claude Web
May independently review ChatGPT-authored changes and may own implementation tasks when explicitly assigned. Claude Web has no assumed access to the user's local terminal or repository write permissions.

### Repository owner
The user owns product decisions, credentials, data authorization, and final merge approval.

## One task, one implementation owner
Each GitHub issue must identify one implementation owner, a different reviewer, scope, expected behavior, acceptance criteria, and test commands.

The reviewer reviews the proposed diff and reports findings. The reviewer must not silently make competing edits to the same task.

## Review handoff
1. ChatGPT prepares an implementation on a feature branch and opens or prepares a pull request.
2. The user shares the PR diff or relevant files with Claude Web.
3. Claude Web reports findings with file paths, line references, severity, and rationale.
4. The user brings the review back to ChatGPT.
5. ChatGPT addresses valid findings and records rejected findings with reasons.
6. The user performs final review and merges.

Reverse the roles for Claude Web-authored changes.

## Honest execution reports
A participant may claim a test passed only if that participant actually ran it and observed the result. A reviewer who did not execute the project must say 'static review only'.

## Safety gates
No real company data, production integrations, secrets, paid services, external deployment, or write-capable business actions without the repository owner's explicit approval.