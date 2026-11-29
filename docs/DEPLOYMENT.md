# AION Deployment Package

## Included

- A non-root Python 3.11 Docker image.
- A Docker Compose service for the unified MCP endpoint.
- Persistent Docker volume for the synthetic operations database and audit database.
- Container health check using the non-sensitive `/health` route.
- The service binds to host loopback only; TLS must be terminated by a separate HTTPS reverse proxy or tunnel.

## Build and start (Windows PowerShell)

1. Run `scripts/setup_bridge.ps1` once to create `.env` with the GitHub token and three actor-specific bearer tokens.
2. Install Docker Desktop and start its engine.
3. From the repository root, run:

```powershell
docker compose up --build -d
docker compose ps
docker compose logs -f aion
```

The local MCP endpoint is `http://127.0.0.1:8000/mcp`. The health route is `http://127.0.0.1:8000/health`.

To stop the service without deleting persistent data:

```powershell
docker compose down
```

To remove the persistent data volume as well, use `docker compose down -v`; this permanently deletes the local SQLite databases.

## Network and secrets

- The container runs as an unprivileged `aion` user.
- `.env` is excluded from the Docker build context and is not copied into the image.
- The operations and audit databases are stored in the named `aion-data` volume.
- Host port 8000 is bound to `127.0.0.1`, not all network interfaces.
- Do not expose port 8000 directly to the public internet. Use a properly configured HTTPS reverse proxy or tunnel and allow only the exact public hostname in `AION_BRIDGE_ALLOWED_HOSTS`.
- Use separate Claude, ChatGPT, and owner tokens. Rotate them if exposure is suspected.
- The MCP server limits authenticated requests to 120 per minute per actor by default. Set `AION_MCP_RATE_LIMIT_PER_MINUTE` to a positive integer to change this single-process guard; use a shared edge limiter before scaling to multiple workers or replicas.
- The GitHub fine-grained token remains server-side and should have access only to this repository's Issues and Metadata.

## Operations and recovery

See [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) for health checks, SQLite online backups, restore-drill precautions, credential rotation, shutdown, upgrades, and production blockers. Do not treat the presence of a backup command as an automated backup service; off-host storage, encryption, retention, and restore drills still require an operator.

## Production gate

This package is a deployment artifact, not approval to use real organizational data. Before production:

1. Replace the synthetic SQLite source with an approved read-only data adapter.
2. Review per-tool authorization and the identity-to-role policy.
3. Add rate limiting, backup/restore drills, audit retention, monitoring, and incident response.
4. Configure HTTPS, domain validation, secret management, and token rotation.
5. Review data minimization, privacy, and model/data-egress policy.
6. Run an external MCP connector smoke test and verify the host allowlist.

The current application seeds synthetic data only when the default demo database is absent. If an explicitly configured database path is missing, startup fails instead of silently creating a synthetic database at that path.
