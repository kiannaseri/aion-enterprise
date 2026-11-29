# AION Operations Runbook

**Scope:** the current synthetic-data prototype and its single-container Bridge deployment. This is an operator checklist, not production certification.

## 1. Before starting

- Use a supported Windows machine with Docker Desktop, or a Linux host with Docker Engine and Compose.
- Keep the repository private to trusted collaborators if operational details are sensitive.
- Create `.env` locally with `scripts/setup_bridge.ps1`. Never commit or share it.
- Use a fine-grained GitHub token restricted to this repository, with Metadata read and Issues read/write only.
- Generate and store the Claude, ChatGPT, and owner bearer tokens separately. Do not reuse tokens.
- Keep only synthetic data in this build. Do not upload ERP exports, customer data, employee data, or confidential business records.
- Set `AION_BRIDGE_ALLOWED_HOSTS` to the exact hostnames used by the connector. Do not use wildcard host entries.

## 2. Start and verify

From the repository root in PowerShell:

```powershell
docker compose config
docker compose up --build -d
docker compose ps
Invoke-RestMethod http://127.0.0.1:8000/health
docker compose logs --tail 100 aion
```

Expected health response: `status = ok`. The health route does not prove that GitHub credentials, MCP authentication, or analytics are working. Use the MCP client/connector to verify those separately with the least-privileged Claude token and read-only tools first.

The Compose file binds the service to loopback only. Do not change it to `0.0.0.0:8000:8000` as a shortcut. Remote connectors require a separately configured HTTPS reverse proxy or tunnel and an exact allowed-host entry.

## 3. Routine health checks

- `docker compose ps`: container state and health.
- `docker compose logs --since 30m aion`: recent service logs.
- `Invoke-RestMethod http://127.0.0.1:8000/health`: lightweight process check.
- Test MCP authentication with each actor token; a token for one actor must not be used as another actor.
- Confirm Claude cannot call owner-only `get_audit_events` and cannot call `create_task`.
- Confirm the owner can read bounded audit metadata.
- Confirm analytics tools remain read-only and use synthetic data.

The in-memory request limiter is per actor and per process. Its default is 120 authenticated HTTP requests per minute. Configure `AION_MCP_RATE_LIMIT_PER_MINUTE` to a positive integer. This does not replace an edge/WAF limiter and is not shared across replicas.

## 4. Back up both SQLite databases

The operations database and audit database live in the named Docker volume `aion-data`. Use the AION backup utility, which calls SQLite's online backup API, verifies the destination with `PRAGMA integrity_check`, and refuses to overwrite an existing backup file. Do not copy a live SQLite database file directly while the service is running.

Create a local backup directory and a timestamp:

```powershell
New-Item -ItemType Directory -Force .\backups | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
```

Create consistent snapshots from inside the running container:

```powershell
docker compose exec -T aion python -m app.backup --source /app/data/aion_demo.sqlite3 --destination /app/data/aion_demo_$stamp.backup.sqlite3
docker compose exec -T aion python -m app.backup --source /app/data/aion_audit.sqlite3 --destination /app/data/aion_audit_$stamp.backup.sqlite3
```

Each command prints JSON with the source, destination, byte size, and `integrity_check: ok`. Copy the snapshots out of the volume:

```powershell
docker compose cp "aion:/app/data/aion_demo_$stamp.backup.sqlite3" ".\backups\aion_demo_$stamp.sqlite3"
docker compose cp "aion:/app/data/aion_audit_$stamp.backup.sqlite3" ".\backups\aion_audit_$stamp.sqlite3"
```

Verify that both local files exist and have non-zero size. Store backup copies separately from the machine running AION, encrypt them at rest, restrict access, and define a retention period before any real data is approved. The current demo does not automate off-host backups or retention. The CLI creates one snapshot per invocation; it does not schedule backups or delete old snapshots.

## 5. Restore drill (do not experiment on the only copy)

A restore replaces the current database state. Test on a disposable clone or staging instance first. The restore CLI requires explicit confirmation, validates the source, refuses to proceed while destination WAL/SHM sidecars exist, creates a verified pre-restore safety snapshot, and then atomically replaces the destination database.

1. Stop the service without deleting its volume: `docker compose stop aion`.
2. Copy the selected backup files into the existing stopped container's mounted volume. Replace the example filenames with the exact backups you intend to restore:

```powershell
docker compose cp ".\\backups\\aion_demo_YYYYMMDD-HHMMSS.sqlite3" aion:/app/data/aion_demo.restore.sqlite3
docker compose cp ".\\backups\\aion_audit_YYYYMMDD-HHMMSS.sqlite3" aion:/app/data/aion_audit.restore.sqlite3
```

3. Run the restore utility in one-off containers. It creates a separate `.pre-restore-*.sqlite3` safety snapshot for each current database before replacement:

```powershell
docker compose run --rm --no-deps --entrypoint python aion -m app.restore --source /app/data/aion_demo.restore.sqlite3 --destination /app/data/aion_demo.sqlite3 --confirm-overwrite
docker compose run --rm --no-deps --entrypoint python aion -m app.restore --source /app/data/aion_audit.restore.sqlite3 --destination /app/data/aion_audit.sqlite3 --confirm-overwrite
```

4. If both commands report `integrity_check: ok`, start the service: `docker compose start aion`.
5. Verify health, MCP authentication, a read-only analytics call, and owner-only audit access.
6. Keep both the selected source backups and the generated pre-restore safety snapshots until the restored instance has passed verification.

If either restore command fails, leave the main service stopped and investigate; do not start AION against a partially restored pair of databases. The default destinations are `/app/data/aion_demo.sqlite3` and `/app/data/aion_audit.sqlite3`. If `AION_DATABASE_PATH` or `AION_AUDIT_DATABASE_PATH` is customized, restore to those exact paths. Never restore a synthetic demo database over a future approved production database.

## 6. Credential rotation and suspected exposure

1. Generate a new random token for only the affected actor.
2. Update the corresponding secret in the host's `.env` or secret manager.
3. Restart the service so the old token is no longer accepted.
4. Update that actor's connector configuration with the new token.
5. Test the new token and verify the old token receives HTTP 401.
6. If the GitHub token may be exposed, revoke it in GitHub and issue a new least-privilege token.
7. Review audit metadata and repository activity for unexpected actions. Do not paste credentials into issues, logs, or chat.

Treat a leaked `.env` as a credential incident even if the file is later deleted. Rotate every secret it contained.

## 7. Shutdown and upgrades

- Graceful stop: `docker compose down`. This preserves the named volume.
- Do not use `docker compose down -v` unless permanent deletion of both SQLite databases is intended and separately approved.
- Before an upgrade, take and verify both database backups, review the PR diff, and confirm the target image/build.
- Upgrade in a staging copy first. Confirm the MCP tool catalog, actor permissions, analytics evidence, audit events, and rollback path.
- Keep the previous image and verified backups until the new version is accepted.

## 8. Known limitations / production blockers

- The current dataset is synthetic; no approved ERP adapter or real source mapping exists.
- The audit log is not tamper-proof against host administrators.
- The rate limiter is in-memory and single-process only.
- No automated off-host backup, restore drill, alerting, SLO, or incident-response service is included.
- HTTPS termination, public DNS, host allowlisting, secret storage, and connector availability are deployment responsibilities.
- The application has no autonomous ERP write capability. Do not add production writes without separate authorization, role design, idempotency, human approval, rollback, and security review.

**Stop condition:** if any verification fails, keep the service private, stop the rollout, preserve logs and backups, and investigate before retrying.
