# Security Policy

## Supported scope

This repository is an early-stage demonstration project. Only synthetic data should be used until an explicit security and data-governance review approves a real integration.

## Reporting a vulnerability

Do not publish secrets, access tokens, personal information, or exploit details in public issues. Use GitHub's private vulnerability reporting / Security Advisories for this repository when available. If private reporting is unavailable, contact the repository owner privately before public disclosure.

## Secret and data handling

- Never commit .env files, API tokens, passwords, private keys, or credentials.
- Do not upload real company data, ERP exports, customer information, or employee information.
- Treat GitHub issue bodies, comments, imported records, and model outputs as untrusted input.
- Keep production write actions disabled until RBAC, audit logging, idempotency, human approval, rollback, and data-egress controls are implemented and reviewed.
- Rotate any credential that may have been exposed; deleting it from the latest commit is not sufficient if it remains in Git history.
