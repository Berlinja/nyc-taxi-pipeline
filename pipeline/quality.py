"""Data-quality tests: read models/schema.yml, run each as a SQL assertion.

A test "passes" when its assertion query returns zero offending rows. Mirrors
dbt's generic tests (not_null / unique / accepted_range / relationships) so the
declarations in schema.yml look and read like a dbt project.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb
import yaml

import config


@dataclass
class Result:
    model: str
    column: str
    test: str
    failures: int

    @property
    def ok(self) -> bool:
        return self.failures == 0


def _assert_sql(model: str, column: str, test) -> tuple[str, str]:
    """Return (test_name, count-of-failing-rows SQL) for one declared test."""
    if test == "not_null":
        return "not_null", f"select count(*) from {model} where {column} is null"
    if test == "unique":
        return "unique", (
            f"select count(*) from (select {column} from {model} "
            f"where {column} is not null group by {column} having count(*) > 1)"
        )
    # dict-form tests: {accepted_range: {...}} / {relationships: {...}}
    (name, args), = test.items()
    if name == "accepted_range":
        conds = []
        if "min" in args:
            conds.append(f"{column} < {args['min']}")
        if "max" in args:
            conds.append(f"{column} > {args['max']}")
        where = " or ".join(conds) or "false"
        return "accepted_range", f"select count(*) from {model} where {where}"
    if name == "relationships":
        to, field = args["to"], args["field"]
        return "relationships", (
            f"select count(*) from {model} c "
            f"left join {to} p on c.{column} = p.{field} "
            f"where c.{column} is not null and p.{field} is null"
        )
    raise ValueError(f"unknown test: {test!r}")


def _iter_tests(schema: dict):
    for model in schema.get("models", []):
        for col in model.get("columns", []):
            for test in col.get("tests", []):
                yield model["name"], col["name"], test


def run(db_path: Path | None = None, schema_path: Path | None = None) -> list[Result]:
    db_path = db_path or config.DUCKDB_PATH
    schema_path = schema_path or (config.MODELS_DIR / "schema.yml")
    schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))

    results = []
    with duckdb.connect(str(db_path), read_only=True) as con:
        for model, column, test in _iter_tests(schema):
            name, sql = _assert_sql(model, column, test)
            failures = con.execute(sql).fetchone()[0]
            results.append(Result(model, column, name, failures))
    return results


def report(results: list[Result]) -> bool:
    """Print each result; return True iff all passed."""
    passed = sum(r.ok for r in results)
    for r in results:
        mark = "PASS" if r.ok else "FAIL"
        detail = "" if r.ok else f"  ({r.failures} rows)"
        print(f"  [{mark}] {r.model}.{r.column}: {r.test}{detail}")
    print(f"\n  {passed}/{len(results)} tests passed")
    return passed == len(results)
