"""Create safe, consistent SQLite backups using SQLite's online backup API."""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from typing import Any


def backup_database(source: str | Path, destination: str | Path) -> dict[str, Any]:
    """Back up an existing SQLite database without overwriting an existing destination."""
    source_path = Path(source).expanduser().resolve(strict=True)
    destination_path = Path(destination).expanduser().absolute()

    if not source_path.is_file():
        raise ValueError(f"Source database is not a regular file: {source_path}")
    if source_path == destination_path.resolve(strict=False):
        raise ValueError("Source and destination must be different files.")
    if not destination_path.parent.is_dir():
        raise ValueError(f"Destination directory does not exist: {destination_path.parent}")
    if destination_path.exists() or destination_path.is_symlink():
        raise FileExistsError(f"Backup destination already exists: {destination_path}")

    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{destination_path.name}.", suffix=".tmp", dir=destination_path.parent
    )
    os.close(fd)
    temporary_path = Path(temporary_name)

    try:
        source_uri = source_path.as_uri() + "?mode=ro"
        with closing(sqlite3.connect(source_uri, uri=True)) as source_db:
            with closing(sqlite3.connect(temporary_path)) as backup_db:
                source_db.backup(backup_db)
                integrity = backup_db.execute("PRAGMA integrity_check").fetchone()[0]
                if integrity != "ok":
                    raise sqlite3.DatabaseError(f"Backup integrity check failed: {integrity}")

        # A hard link publishes the completed file atomically and refuses to replace
        # a destination created concurrently by another backup process.
        os.link(temporary_path, destination_path)
        temporary_path.unlink()
    finally:
        if temporary_path.exists():
            temporary_path.unlink()

    return {
        "source": str(source_path),
        "destination": str(destination_path),
        "bytes": destination_path.stat().st_size,
        "integrity_check": "ok",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a verified SQLite online backup.")
    parser.add_argument("--source", required=True, help="Existing SQLite database path")
    parser.add_argument("--destination", required=True, help="New backup file path (must not exist)")
    args = parser.parse_args()

    try:
        result = backup_database(args.source, args.destination)
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"backup failed: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
