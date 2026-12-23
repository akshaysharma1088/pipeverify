"""Load a table snapshot from a file, a DuckDB or SQLite database, Snowflake, a dbt model, any SQL database or a DataFrame.

Every source ends up as a table inside one DuckDB connection, where the checks run.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Mapping

import duckdb

FILE_READERS = {
    ".csv": "read_csv_auto",
    ".tsv": "read_csv_auto",
    ".parquet": "read_parquet",
    ".pq": "read_parquet",
    ".json": "read_json_auto",
    ".jsonl": "read_json_auto",
    ".ndjson": "read_json_auto",
    ".xlsx": "read_xlsx",
}


class SourceError(ValueError):
    """Raised when a source spec cannot be understood or loaded."""


@dataclass
class Source:
    """A normalized description of where a table snapshot lives."""

    kind: str  # file | duckdb | sqlite | sql | snowflake | dataframe
    path: str | None = None
    table: str | None = None
    query: str | None = None
    url: str | None = None
    frame: Any = None
    params: Any = None          # Snowflake connector arguments
    label: str | None = None    # how a dbt source is shown in reports

    def describe(self) -> str:
        if self.label:
            return self.label
        if self.kind == "file":
            return self.path or ""
        if self.kind in {"duckdb", "sqlite"}:
            return f"{self.kind}:{self.path}:{self.table or 'query'}"
        if self.kind == "snowflake":
            return f"snowflake:{self.table or 'query'}"
        if self.kind == "sql":
            return f"sql:{_redact(self.url or '')}:{self.table or 'query'}"
        return "dataframe"


def _redact(url: str) -> str:
    # hide passwords in connection strings that end up in reports
    if "@" in url and "://" in url:
        scheme, rest = url.split("://", 1)
        creds, host = rest.split("@", 1)
        user = creds.split(":", 1)[0]
        return f"{scheme}://{user}:***@{host}"
    return url


def parse_source(spec: Any, base_dir: str = ".") -> Source:
    """Turn a CLI string, a config mapping or a DataFrame into a Source.

    String forms:
      data/orders.parquet               a file (csv, parquet, json)
      duckdb:warehouse.db:gold.orders   a table in a DuckDB file
      duckdb:warehouse.db:SELECT ...    a query against a DuckDB file
      sqlite:app.db:orders             a table or query in a SQLite file
      snowflake:ANALYTICS.GOLD.ORDERS   a Snowflake table (or snowflake:SELECT ...)
      dbt:fct_orders                    the table behind a dbt model in the current folder's project
    Mapping forms (config file):
      {path: ...} | {duckdb: ..., table|query: ...} | {sqlite: ..., table|query: ...}
      {url: ..., table|query: ...}
      {snowflake: <table or query>, connection: <name>, where: <filter>}
      {dbt: <model>, target: <name>, manifest: <path>, project_dir: <path>, profiles_dir: <path>, where: <filter>}
    """
    if hasattr(spec, "columns") and hasattr(spec, "dtypes"):
        return Source(kind="dataframe", frame=spec)
    if isinstance(spec, str):
        if spec.startswith(("duckdb:", "sqlite:")):
            kind, rest = spec.split(":", 1)
            drive, path_and_target = os.path.splitdrive(rest)
            if drive and path_and_target.startswith(("\\", "/")):
                rest = path_and_target
            else:
                drive = ""
            parts = rest.split(":", 1)
            if len(parts) != 2:
                label = "SQLite" if kind == "sqlite" else "DuckDB"
                raise SourceError(f"{label} sources look like {kind}:<file.db>:<table or query>")
            path, target = parts
            path = _resolve(drive + path, base_dir)
            if target.strip().lower().startswith(("select", "with")):
                return Source(kind=kind, path=path, query=target)
            return Source(kind=kind, path=path, table=target)
        if spec.startswith("snowflake:"):
            return _snowflake_source({"snowflake": spec.split(":", 1)[1]})
        if spec.startswith("dbt:"):
            return _dbt_source({"dbt": spec.split(":", 1)[1]}, base_dir)
        return Source(kind="file", path=_resolve(spec, base_dir))
    if isinstance(spec, Mapping):
        if "path" in spec:
            return Source(kind="file", path=_resolve(str(spec["path"]), base_dir))
        for kind in ("duckdb", "sqlite"):
            if kind in spec:
                return Source(kind=kind, path=_resolve(str(spec[kind]), base_dir),
                              table=spec.get("table"), query=spec.get("query"))
        if "url" in spec:
            url = os.path.expandvars(str(spec["url"]))
            return Source(kind="sql", url=url, table=spec.get("table"), query=spec.get("query"))
        if "snowflake" in spec:
            return _snowflake_source(spec)
        if "dbt" in spec:
            return _dbt_source(spec, base_dir)
    raise SourceError(f"Unrecognized source: {spec!r}")


def _snowflake_source(spec: Mapping) -> Source:
    from . import warehouse

    target = str(spec["snowflake"]).strip()
    try:
        query = warehouse.select(target, spec.get("where"))
        params = warehouse.snowflake_params(spec.get("connection"))
    except warehouse.WarehouseError as exc:
        raise SourceError(str(exc)) from None
    return Source(kind="snowflake", table=None if warehouse.is_query(target) else target, query=query, params=params)


def _dbt_source(spec: Mapping, base_dir: str) -> Source:
    from . import warehouse

    model = str(spec["dbt"]).strip()
    project_dir = _resolve(str(spec.get("project_dir") or "."), base_dir)
    manifest = _resolve(str(spec["manifest"]), base_dir) if spec.get("manifest") else None
    profiles_dir = _resolve(str(spec["profiles_dir"]), base_dir) if spec.get("profiles_dir") else None
    try:
        found = warehouse.resolve_dbt(model, project_dir, spec.get("target"), manifest, profiles_dir)
        label = f"dbt:{model} ({found['target']})"
        if found["kind"] == "duckdb":
            where = f" WHERE {spec['where']}" if spec.get("where") else ""
            return Source(kind="duckdb", path=found["path"], label=label,
                          query=f"SELECT * FROM {found['table']}{where}")
        return Source(kind="snowflake", table=found["table"], params=found["params"], label=label,
                      query=warehouse.select(found["table"], spec.get("where")))
    except warehouse.WarehouseError as exc:
        raise SourceError(str(exc)) from None


def _resolve(path: str, base_dir: str) -> str:
    path = os.path.expanduser(os.path.expandvars(path))
    return path if os.path.isabs(path) else os.path.normpath(os.path.join(base_dir, path))


COMPRESSION_SUFFIXES = (".gz", ".zst")


def _split_extension(path: str) -> tuple[str, str]:
    """Return (file extension, compression suffix), e.g. 'orders.csv.gz' -> ('.csv', '.gz')."""
    base, ext = os.path.splitext(path.lower())
    if ext in COMPRESSION_SUFFIXES:
        return os.path.splitext(base)[1], ext
    return ext, ""


def load(con: duckdb.DuckDBPyConnection, source: Source, name: str) -> None:
    """Materialize a source as table `name` in the DuckDB connection."""
    if source.kind == "dataframe":
        con.register(f"{name}_df", source.frame)
        con.execute(f'CREATE OR REPLACE TABLE "{name}" AS SELECT * FROM "{name}_df"')
        con.unregister(f"{name}_df")
        return
    if source.kind == "file":
        path = source.path or ""
        if not os.path.exists(path):
            raise SourceError(f"File not found: {path}")
        ext, compression = _split_extension(path)
        reader = FILE_READERS.get(ext)
        if reader is None:
            raise SourceError(
                f"Unsupported file type '{ext}{compression}'. "
                "Use csv, parquet, json or xlsx (csv and json can be compressed with .gz or .zst).")
        if compression and reader == "read_parquet":
            raise SourceError(
                f"Compressed Parquet ('{ext}{compression}') is not supported. Parquet is already "
                f"compressed internally, so use the plain {ext} file.")
        if ext == ".xlsx":
            try:
                con.execute("INSTALL excel")
                con.execute("LOAD excel")
            except duckdb.Error as e:
                raise SourceError(
                    f"Excel extension could not be installed or loaded: {e} "
                ) from e
        con.execute(f'CREATE OR REPLACE TABLE "{name}" AS SELECT * FROM {reader}(?)', [path])
        return
    if source.kind in {"duckdb", "sqlite"}:
        label = "SQLite" if source.kind == "sqlite" else "DuckDB"
        if not source.path or not os.path.exists(source.path):
            raise SourceError(f"{label} file not found: {source.path}")
        alias = f"src_{name}"
        lit = source.path.replace("'", "''")
        options = "TYPE SQLITE, READ_ONLY" if source.kind == "sqlite" else "READ_ONLY"
        attached = False
        try:
            con.execute(f"ATTACH '{lit}' AS {alias} ({options})")
            attached = True
            if source.query:
                con.execute(f"USE {alias}")
                try:
                    con.execute(f'CREATE OR REPLACE TABLE memory.main."{name}" AS {source.query}')
                finally:
                    con.execute("USE memory")
            elif source.table:
                con.execute(f'CREATE OR REPLACE TABLE "{name}" AS SELECT * FROM {alias}.{source.table}')
            else:
                raise SourceError(f"A {label} source needs a table or a query")
        except duckdb.Error as exc:
            if source.kind == "sqlite":
                raise SourceError(f"Could not read SQLite source {source.describe()}: {exc}") from exc
            raise
        finally:
            if attached:
                con.execute(f"DETACH {alias}")
        return
    if source.kind == "sql":
        try:
            import pandas as pd
            import sqlalchemy
        except ImportError as exc:  # pragma: no cover - depends on extras
            raise SourceError("SQL sources need the sql extra: pip install 'pipeverify[sql]'") from exc
        engine = sqlalchemy.create_engine(source.url)
        query = source.query or f"SELECT * FROM {source.table}"
        with engine.connect() as conn:
            frame = pd.read_sql(sqlalchemy.text(query), conn)
        load(con, Source(kind="dataframe", frame=frame), name)
        return
    if source.kind == "snowflake":
        from . import warehouse

        try:
            frame = warehouse.read_snowflake(source.query or "", source.params or {})
        except warehouse.WarehouseError as exc:
            raise SourceError(str(exc)) from None
        load(con, Source(kind="dataframe", frame=frame), name)
        return
    raise SourceError(f"Unknown source kind {source.kind}")
