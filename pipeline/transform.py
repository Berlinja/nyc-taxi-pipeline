"""Transform: run the SQL models against DuckDB, staging -> marts.

Each .sql file is a plain SELECT; the runner materialises it as a table named
after the file. Raw sources (Parquet trips + CSV zones) are registered as views
first so staging models can `select ... from raw_trips`. This is the core of
what dbt does — layered models materialised in dependency order — in ~40 lines.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

import config


def _lit(path: str) -> str:
    """SQL string literal for a filesystem path (escape single quotes)."""
    return "'" + path.replace("'", "''") + "'"


def _register_sources(con: duckdb.DuckDBPyConnection, trips_glob: str, zones_csv: str) -> None:
    # read_parquet's argument can't be a bound parameter inside a view, so inline
    # the (internal, config-derived) paths as escaped literals.
    con.execute(
        f"create or replace view raw_trips as "
        f"select * from read_parquet({_lit(trips_glob)}, union_by_name=true)"
    )
    con.execute(
        f"create or replace view raw_zones as select * from read_csv_auto({_lit(zones_csv)})"
    )


def _model_files() -> list[Path]:
    files = []
    for layer in config.LAYERS:
        files.extend(sorted((config.MODELS_DIR / layer).glob("*.sql")))
    return files


def build(trips_glob: str, zones_csv: str, db_path: Path | None = None) -> list[str]:
    """Build every model. Returns the list of model names created, in run order."""
    db_path = db_path or config.DUCKDB_PATH
    built = []
    with duckdb.connect(str(db_path)) as con:
        _register_sources(con, trips_glob, zones_csv)
        for path in _model_files():
            name = path.stem
            sql = path.read_text(encoding="utf-8")
            con.execute(f"create or replace table {name} as\n{sql}")
            rows = con.execute(f"select count(*) from {name}").fetchone()[0]
            print(f"  built {name:<22} {rows:>10,} rows")
            built.append(name)
    return built
