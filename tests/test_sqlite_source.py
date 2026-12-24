"""Read-only native SQLite snapshots, without SQLAlchemy or DataFrame extras."""

import ntpath
import os
import sqlite3
import subprocess
import sys

import duckdb
import pytest

import pipeverify
from pipeverify.sources import Source, SourceError, load, parse_source


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "snapshot's data.sqlite"
    with sqlite3.connect(path) as con:
        con.execute("CREATE TABLE orders (id INTEGER, amount REAL, note TEXT)")
        con.executemany("INSERT INTO orders VALUES (?, ?, ?)", [(1, 2.5, "one"), (2, 4.0, "two"), (3, None, None)])
        con.execute("CREATE TABLE empty (id INTEGER)")
    return path


@pytest.mark.parametrize("mapping", [False, True])
@pytest.mark.parametrize(
    "query",
    [
        None,
        "SELECT id, amount FROM orders WHERE id = 1",
        "WITH chosen AS (SELECT * FROM orders) SELECT id, amount FROM chosen WHERE id = 1",
    ],
)
def test_sqlite_table_and_query(database, mapping, query):
    target = query or "orders"
    if mapping:
        spec = {"sqlite": database.name, "query" if query else "table": target}
    else:
        spec = f"sqlite:{database}:{target}"
    source = parse_source(spec, base_dir=str(database.parent))
    assert source.kind == "sqlite"
    assert source.path == str(database)
    assert source.describe() == f"sqlite:{database}:{'query' if query else 'orders'}"
    original = database.read_bytes()
    with duckdb.connect() as con:
        load(con, source, "snapshot")
        rows = con.execute("SELECT * FROM snapshot ORDER BY id").fetchall()
    assert rows == ([(1, 2.5)] if query else [(1, 2.5, "one"), (2, 4.0, "two"), (3, None, None)])
    assert database.read_bytes() == original


def test_sqlite_missing_file_is_not_created(tmp_path):
    path = tmp_path / "missing.sqlite"
    with duckdb.connect() as con, pytest.raises(SourceError, match="SQLite file not found"):
        load(con, Source(kind="sqlite", path=str(path), table="orders"), "snapshot")
    assert not path.exists()


def test_sqlite_missing_table_reports_target_and_detaches(database):
    with duckdb.connect() as con:
        with pytest.raises(SourceError, match="missing_table"):
            load(con, Source(kind="sqlite", path=str(database), table="missing_table"), "snapshot")
        load(con, Source(kind="sqlite", path=str(database), table="orders"), "snapshot")
        assert con.execute("SELECT count(*) FROM snapshot").fetchone() == (3,)


def test_sqlite_empty_table_retains_columns(database):
    with duckdb.connect() as con:
        load(con, parse_source(f"sqlite:{database}:empty"), "snapshot")
        result = con.execute("SELECT * FROM snapshot")
        assert result.fetchall() == []
        assert [column[0] for column in result.description] == ["id"]


def test_sqlite_attachment_rejects_writes(database):
    original = database.read_bytes()
    source = Source(kind="sqlite", path=str(database), query="SELECT * FROM orders; UPDATE orders SET amount = 0")
    with duckdb.connect() as con, pytest.raises(SourceError, match="(?i)read.only"):
        load(con, source, "snapshot")
    assert database.read_bytes() == original


def test_sqlite_source_needs_a_target(database):
    with duckdb.connect() as con, pytest.raises(SourceError, match="table or a query"):
        load(con, Source(kind="sqlite", path=str(database)), "snapshot")


def test_sqlite_spec_needs_file_and_target():
    with pytest.raises(SourceError, match="sqlite:<file.db>:<table or query>"):
        parse_source("sqlite:missing.sqlite")


def test_verify_accepts_sqlite_sources(database):
    source = f"sqlite:{database}:orders"
    result = pipeverify.verify(source, source, key="id")
    assert result.verdict == "pass"


def test_sqlite_does_not_need_pandas_or_sqlalchemy(database):
    code = """
import sys
sys.modules['pandas'] = None
sys.modules['sqlalchemy'] = None
import duckdb
from pipeverify.sources import load, parse_source
with duckdb.connect() as con:
    load(con, parse_source(sys.argv[1]), 'snapshot')
    assert con.execute('SELECT count(*) FROM snapshot').fetchone() == (3,)
"""
    result = subprocess.run(
        [sys.executable, "-c", code, f"sqlite:{database}:orders"], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("kind", ["duckdb", "sqlite"])
@pytest.mark.parametrize(
    "path,target",
    [
        ("a", "orders"),
        (r"C:\warehouse.db", "orders"),
        ("C:/warehouse.db", "SELECT ':' AS token"),
    ],
)
def test_database_source_windows_drive_parsing(monkeypatch, kind, path, target):
    monkeypatch.setattr("pipeverify.sources.os.path.splitdrive", ntpath.splitdrive)
    source = parse_source(f"{kind}:{path}:{target}")
    assert source.path == os.path.normpath(os.path.join(".", path))
    if target.startswith("SELECT"):
        assert source.query == target
        assert source.table is None
    else:
        assert source.table == target
        assert source.query is None
