"""Report: turn the marts into a Markdown summary (headline stats + top tables).

Writes reports/summary.md so the pipeline's output is browsable on GitHub.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

import config


def _md_table(con: duckdb.DuckDBPyConnection, sql: str) -> str:
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    lines = ["| " + " | ".join(cols) + " |", "| " + " | ".join("---" for _ in cols) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(f"{v:,}" if isinstance(v, (int, float)) else str(v) for v in row) + " |")
    return "\n".join(lines)


def generate(db_path: Path | None = None, out_path: Path | None = None) -> Path:
    db_path = db_path or config.DUCKDB_PATH
    out_path = out_path or (config.REPORTS_DIR / "summary.md")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with duckdb.connect(str(db_path), read_only=True) as con:
        trips, revenue = con.execute(
            "select count(*), round(sum(total_amount), 2) from stg_trips"
        ).fetchone()
        days = con.execute("select count(*) from fct_daily_trips").fetchone()[0]
        busiest = con.execute(
            "select pickup_hour, trips from fct_trips_by_hour order by trips desc limit 1"
        ).fetchone()

        md = [
            "# NYC Taxi — Pipeline Summary",
            "",
            f"- **Trips (clean):** {trips:,}",
            f"- **Total revenue:** ${revenue:,.2f}",
            f"- **Days covered:** {days}",
            f"- **Busiest hour:** {busiest[0]:02d}:00 ({busiest[1]:,} trips)",
            "",
            "## Daily trips",
            _md_table(con, "select * from fct_daily_trips"),
            "",
            "## Top 10 pickup zones",
            _md_table(con, "select * from dim_zone_performance limit 10"),
            "",
            "## Trips by hour",
            _md_table(con, "select * from fct_trips_by_hour"),
            "",
        ]

    out_path.write_text("\n".join(md), encoding="utf-8")
    print(f"  wrote {out_path}")
    return out_path
