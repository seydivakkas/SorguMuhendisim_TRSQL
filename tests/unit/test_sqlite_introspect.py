from __future__ import annotations

import sqlite3
from pathlib import Path

from backend.database_adapters import SQLiteAdapter


def test_sqlite_introspect_resolves_implicit_pk_foreign_key(tmp_path: Path) -> None:
    db_file = tmp_path / "implicit_fk.sqlite"
    conn = sqlite3.connect(db_file)
    conn.executescript(
        """
        CREATE TABLE parents (
            parent_id INTEGER PRIMARY KEY,
            label TEXT NOT NULL
        );
        CREATE TABLE children (
            child_id INTEGER PRIMARY KEY,
            parent_id INTEGER REFERENCES parents
        );
        """
    )
    conn.commit()
    conn.close()

    schema = SQLiteAdapter(db_file).introspect()
    children = schema.table("children")
    assert children is not None
    assert len(children.foreign_keys) == 1
    assert children.foreign_keys[0].column == "parent_id"
    assert children.foreign_keys[0].ref_table == "parents"
    assert children.foreign_keys[0].ref_column == "parent_id"
