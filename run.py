#!/usr/bin/env python
"""NYC Taxi ELT pipeline — command-line entry point.

    python run.py all                 # download recent months, build, test, report
    python run.py all --sample        # same, but run against the committed sample
    python run.py extract --last 3    # just download the 3 most recent months
    python run.py build [--sample]    # (re)build the DuckDB models
    python run.py test                # run data-quality tests
    python run.py report              # write reports/summary.md
"""

from __future__ import annotations

import argparse
import sys
from datetime import date

import config
from pipeline import extract, quality, report, transform


def _anchor_two_months_back() -> date:
    today = date.today()
    y, m = today.year, today.month - 2
    while m <= 0:
        y, m = y - 1, m + 12
    return date(y, m, 1)


def _sources(use_sample: bool) -> tuple[str, str]:
    base = config.SAMPLE_DIR if use_sample else config.RAW_DIR
    return str(base / "*.parquet"), str(base / "taxi_zone_lookup.csv")


def cmd_extract(args) -> None:
    anchor = date.fromisoformat(args.anchor + "-01") if args.anchor else _anchor_two_months_back()
    months = extract.recent_months(args.last, anchor)
    print(f"Extracting {len(months)} month(s) ending {months[-1][0]}-{months[-1][1]:02d}:")
    extract.extract(months)


def cmd_build(args) -> None:
    trips_glob, zones_csv = _sources(args.sample)
    print(f"Building models from {trips_glob}:")
    transform.build(trips_glob, zones_csv)


def cmd_test(args) -> bool:
    print("Running data-quality tests:")
    ok = quality.report(quality.run())
    return ok


def cmd_report(args) -> None:
    print("Generating report:")
    report.generate()


def cmd_all(args) -> bool:
    if not args.sample:
        cmd_extract(args)
    cmd_build(args)
    print()
    ok = cmd_test(args)
    print()
    cmd_report(args)
    return ok


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)

    def add_extract_args(sp):
        sp.add_argument("--last", type=int, default=3, help="number of recent months (default 3)")
        sp.add_argument("--anchor", help="end month YYYY-MM (default: 2 months before today)")

    sp = sub.add_parser("extract", help="download recent TLC months + zone lookup")
    add_extract_args(sp)

    sp = sub.add_parser("build", help="build DuckDB models")
    sp.add_argument("--sample", action="store_true", help="use committed sample data")

    sub.add_parser("test", help="run data-quality tests")
    sub.add_parser("report", help="write reports/summary.md")

    sp = sub.add_parser("all", help="extract -> build -> test -> report")
    sp.add_argument("--sample", action="store_true", help="use committed sample (skips download)")
    add_extract_args(sp)

    args = p.parse_args()
    # Defaults for handlers that read shared attrs.
    for attr, default in (("sample", False), ("last", 3), ("anchor", None)):
        if not hasattr(args, attr):
            setattr(args, attr, default)

    handler = {
        "extract": cmd_extract,
        "build": cmd_build,
        "test": cmd_test,
        "report": cmd_report,
        "all": cmd_all,
    }[args.command]
    ok = handler(args)
    return 0 if ok is not False else 1


if __name__ == "__main__":
    sys.exit(main())
