import sqlite3

import pytest

from app.backup import backup_database


def make_database(path):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        db.execute("INSERT INTO sample(value) VALUES ('consistent snapshot')")


def test_backup_uses_sqlite_online_backup_and_verifies_integrity(tmp_path):
    source = tmp_path / "source.sqlite3"
    destination = tmp_path / "backups" / "snapshot.sqlite3"
    destination.parent.mkdir()
    make_database(source)

    result = backup_database(source, destination)

    assert result["integrity_check"] == "ok"
    assert result["bytes"] > 0
    with sqlite3.connect(destination) as db:
        assert db.execute("SELECT value FROM sample").fetchone()[0] == "consistent snapshot"
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_backup_refuses_to_overwrite_existing_destination(tmp_path):
    source = tmp_path / "source.sqlite3"
    destination = tmp_path / "existing.sqlite3"
    make_database(source)
    destination.write_text("keep this file", encoding="utf-8")

    with pytest.raises(FileExistsError):
        backup_database(source, destination)

    assert destination.read_text(encoding="utf-8") == "keep this file"


def test_backup_requires_existing_source(tmp_path):
    with pytest.raises(FileNotFoundError):
        backup_database(tmp_path / "missing.sqlite3", tmp_path / "backup.sqlite3")


def test_backup_refuses_same_source_and_destination(tmp_path):
    source = tmp_path / "source.sqlite3"
    make_database(source)

    with pytest.raises(ValueError, match="different files"):
        backup_database(source, source)


def test_backup_requires_existing_destination_directory(tmp_path):
    source = tmp_path / "source.sqlite3"
    make_database(source)

    with pytest.raises(ValueError, match="directory does not exist"):
        backup_database(source, tmp_path / "missing" / "backup.sqlite3")
