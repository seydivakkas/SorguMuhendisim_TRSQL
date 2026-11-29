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


def test_sqlite_sample_values_skips_pii_and_numeric_ids(tmp_path: Path) -> None:
    db_file = tmp_path / "samples.sqlite"
    conn = sqlite3.connect(db_file)
    conn.executescript(
        """
        CREATE TABLE bayiler (
            bayi_id INTEGER PRIMARY KEY,
            sehir TEXT NOT NULL,
            vergi_no TEXT NOT NULL,
            tckn TEXT NOT NULL,
            aktif INTEGER NOT NULL,
            kod_alani TEXT NOT NULL
        );
        INSERT INTO bayiler VALUES (1, 'İstanbul', '1234567890', '11111111111', 1, 'k0');
        INSERT INTO bayiler VALUES (2, 'Trabzon', '9876543210', '22222222222', 0, 'k1');
        """
    )
    for i in range(2, 30):
        conn.execute(
            "INSERT INTO bayiler VALUES (?, 'Trabzon', '0', '0', 1, ?)",
            (i + 1, f"k{i}"),
        )
    conn.commit()
    conn.close()

    samples = SQLiteAdapter(db_file).sample_values()
    assert samples["bayiler.sehir"] == ("İstanbul", "Trabzon")
    assert set(samples["bayiler.aktif"]) == {1, 0}
    assert "bayiler.kod_alani" not in samples
    assert "bayiler.vergi_no" not in samples
    assert "bayiler.tckn" not in samples
    assert "bayiler.bayi_id" not in samples
