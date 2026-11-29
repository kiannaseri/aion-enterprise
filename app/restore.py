"""Restore a SQLite database from a verified backup with an explicit safety snapshot."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.backup import backup_database


def restore_database(
    source_backup: str | Path,
    destination: str | Path,
    *,
    confirm_overwrite: bool = False,
    safety_backup: str | Path | None = None,
) -> dict[str, Any]:
    """Restore a backup atomically after creating a verified copy of the current database."""
    if not confirm_overwrite:
        raise PermissionError("Restore is destructive; pass confirm_overwrite=True explicitly.")

    source_path = Path(source_backup).expanduser().resolve(strict=True)
    destination_path = Path(destination).expanduser().absolute()

    if not source_path.is_file():
        raise ValueError(f"Restore source is not a regular file: {source_path}")
    if destination_path.is_symlink():
        raise ValueError("Refusing to replace a symlink destination.")
    if not destination_path.is_file():
        raise ValueError(f"Destination database must already exist: {destination_path}")
    if source_path == destination_path.resolve(strict=True):
        raise ValueError("Restore source and destination must be different files.")
    if not destination_path.parent.is_dir():
        raise ValueError(f"Destination directory does not exist: {destination_path.parent}")

    for suffix in ("-wal", "-shm"):
        sidecar = Path(f"{destination_path}{suffix}")
        if sidecar.exists():
            raise RuntimeError(
                f"SQLite sidecar still exists: {sidecar}. Stop AION cleanly before restoring."
            )

    with closing(sqlite3.connect(source_path.as_uri() + "?mode=ro", uri=True)) as source_db:
        integrity = source_db.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise sqlite3.DatabaseError(f"Restore source integrity check failed: {integrity}")

    if safety_backup is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        safety_path = destination_path.with_name(
            f"{destination_path.name}.pre-restore-{stamp}.sqlite3"
        )
    else:
        safety_path = Path(safety_backup).expanduser().absolute()

    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{destination_path.name}.restore.", suffix=".tmp",
        dir=destination_path.parent,
    )
    os.close(fd)
    temporary_path = Path(temporary_name)

    try:
        with closing(sqlite3.connect(source_path.as_uri() + "?mode=ro", uri=True)) as source_db:
            with closing(sqlite3.connect(temporary_path)) as restored_db:
                source_db.backup(restored_db)
                restored_integrity = restored_db.execute("PRAGMA integrity_check").fetchone()[0]
                if restored_integrity != "ok":
                    raise sqlite3.DatabaseError(
                        f"Restored temporary database integrity check failed: {restored_integrity}"
                    )

        # Preserve the existing database's permission bits before atomic replacement.
        os.chmod(temporary_path, destination_path.stat().st_mode & 0o777)

        # Keep a verified rollback snapshot before replacing the live database.
        backup_database(destination_path, safety_path)
        os.replace(temporary_path, destination_path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()

    return {
        "source_backup": str(source_path),
        "destination": str(destination_path),
        "safety_backup": str(safety_path),
        "integrity_check": "ok",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Restore a SQLite database from a verified backup.")
    parser.add_argument("--source", required=True, help="Existing verified backup file")
    parser.add_argument("--destination", required=True, help="Existing database to replace")
    parser.add_argument(
        "--confirm-overwrite", action="store_true",
        help="Required explicit confirmation that the destination will be replaced",
    )
    parser.add_argument(
        "--safety-backup", help="Optional path for the pre-restore safety snapshot"
    )
    args = parser.parse_args()

    try:
        result = restore_database(
            args.source, args.destination,
            confirm_overwrite=args.confirm_overwrite,
            safety_backup=args.safety_backup,
        )
    except (OSError, sqlite3.Error, ValueError, PermissionError, RuntimeError) as exc:
        print(f"restore failed: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
