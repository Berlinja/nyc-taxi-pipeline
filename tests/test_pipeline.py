"""Pipeline tests — run with: pytest

Covers the extract URL/idempotency logic and an end-to-end build+quality check
against the committed sample. No network access required.
"""

from datetime import date
from pathlib import Path

import config
from pipeline import extract, quality, transform

SAMPLE_TRIPS = str(config.SAMPLE_DIR / "*.parquet")
SAMPLE_ZONES = str(config.SAMPLE_DIR / "taxi_zone_lookup.csv")


def test_month_url():
    assert extract.month_url(2024, 3).endswith("yellow_tripdata_2024-03.parquet")


def test_recent_months_orders_oldest_first():
    assert extract.recent_months(3, date(2024, 3, 1)) == [(2024, 1), (2024, 2), (2024, 3)]


def test_recent_months_crosses_year_boundary():
    assert extract.recent_months(3, date(2024, 1, 1)) == [(2023, 11), (2023, 12), (2024, 1)]


def test_download_is_idempotent(tmp_path, monkeypatch):
    def boom(*a, **k):  # fail loudly if a download is attempted
        raise AssertionError("urlopen should not be called when file exists")

    monkeypatch.setattr(extract.urllib.request, "urlopen", boom)
    dest = tmp_path / "already_here.parquet"
    dest.write_bytes(b"x")
    assert extract._download("http://example/x.parquet", dest) is False


def test_build_filters_dirty_rows(tmp_path):
    db = tmp_path / "t.duckdb"
    built = transform.build(SAMPLE_TRIPS, SAMPLE_ZONES, db_path=db)
    assert set(built) == {
        "stg_trips",
        "stg_zones",
        "dim_zone_performance",
        "fct_daily_trips",
        "fct_trips_by_hour",
    }

    import duckdb

    with duckdb.connect(str(db), read_only=True) as con:
        raw = con.execute(f"select count(*) from read_parquet('{SAMPLE_TRIPS}')").fetchone()[0]
        clean = con.execute("select count(*) from stg_trips").fetchone()[0]
    assert clean < raw          # the 120 injected bad rows were dropped
    assert clean == 6000


def test_quality_all_pass(tmp_path):
    db = tmp_path / "t.duckdb"
    transform.build(SAMPLE_TRIPS, SAMPLE_ZONES, db_path=db)
    results = quality.run(db_path=db)
    failed = [r for r in results if not r.ok]
    assert not failed, f"quality failures: {failed}"
