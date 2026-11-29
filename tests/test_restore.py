import sqlite3

import pytest

from app.backup import backup_database
from app.restore import restore_database


def make_database(path, value):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        db.execute("INSERT INTO sample(value) VALUES (?)", (value,))


def read_value(path):
    with sqlite3.connect(path) as db:
        return db.execute("SELECT value FROM sample").fetchone()[0]


def test_restore_replaces_database_and_keeps_verified_safety_copy(tmp_path):
    live = tmp_path / "live.sqlite3"
    source = tmp_path / "restore-point.sqlite3"
    make_database(live, "before")
    make_database(source, "after")

    result = restore_database(source, live, confirm_overwrite=True)

    assert read_value(live) == "after"
    assert read_value(result["safety_backup"]) == "before"
    assert result["integrity_check"] == "ok"


def test_restore_requires_explicit_overwrite_confirmation(tmp_path):
    live = tmp_path / "live.sqlite3"
    source = tmp_path / "restore-point.sqlite3"
    make_database(live, "before")
    make_database(source, "after")

    with pytest.raises(PermissionError, match="destructive"):
        restore_database(source, live)

    assert read_value(live) == "before"


def test_restore_refuses_live_wal_sidecar(tmp_path):
    live = tmp_path / "live.sqlite3"
    source = tmp_path / "restore-point.sqlite3"
    make_database(live, "before")
    make_database(source, "after")
    (tmp_path / "live.sqlite3-wal").write_bytes(b"")

    with pytest.raises(RuntimeError, match="Stop AION cleanly"):
        restore_database(source, live, confirm_overwrite=True)


def test_restore_refuses_same_source_and_destination(tmp_path):
    live = tmp_path / "live.sqlite3"
    make_database(live, "before")

    with pytest.raises(ValueError, match="different files"):
        restore_database(live, live, confirm_overwrite=True)


def test_restore_refuses_missing_destination(tmp_path):
    source = tmp_path / "restore-point.sqlite3"
    make_database(source, "after")

    with pytest.raises(ValueError, match="must already exist"):
        restore_database(source, tmp_path / "missing.sqlite3", confirm_overwrite=True)


def test_restore_refuses_existing_safety_backup(tmp_path):
    live = tmp_path / "live.sqlite3"
    source = tmp_path / "restore-point.sqlite3"
    safety = tmp_path / "safety.sqlite3"
    make_database(live, "before")
    make_database(source, "after")
    safety.write_text("do not overwrite", encoding="utf-8")

    with pytest.raises(FileExistsError):
        restore_database(source, live, confirm_overwrite=True, safety_backup=safety)

    assert read_value(live) == "before"
    assert safety.read_text(encoding="utf-8") == "do not overwrite"
