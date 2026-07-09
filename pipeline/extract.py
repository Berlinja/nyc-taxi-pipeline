"""Extract: download monthly NYC TLC yellow-taxi Parquet files + the zone lookup.

Idempotent — a month already on disk is skipped, so re-running is cheap and safe.
Stdlib only (urllib); no `requests` dependency.
"""

from __future__ import annotations

import urllib.request
from datetime import date
from pathlib import Path

import config


def month_url(year: int, month: int) -> str:
    return f"{config.TLC_BASE}/yellow_tripdata_{year:04d}-{month:02d}.parquet"


def month_filename(year: int, month: int) -> str:
    return f"yellow_tripdata_{year:04d}-{month:02d}.parquet"


def recent_months(n: int, anchor: date) -> list[tuple[int, int]]:
    """The n most recent (year, month) pairs ending at `anchor`, oldest first.

    TLC publishes with a ~2-month lag, so callers should anchor a couple of
    months back from today rather than at the current month.
    """
    months = []
    y, m = anchor.year, anchor.month
    for _ in range(n):
        months.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return list(reversed(months))


def _download(url: str, dest: Path) -> bool:
    """Fetch url -> dest unless dest already exists. Returns True if downloaded."""
    if dest.exists():
        print(f"  skip (exists): {dest.name}")
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"  downloading:   {url}")
    with urllib.request.urlopen(url) as resp, open(tmp, "wb") as fh:  # noqa: S310 (trusted host)
        while chunk := resp.read(1 << 20):
            fh.write(chunk)
    tmp.replace(dest)  # atomic: no half-written parquet left behind on failure
    return True


def extract(months: list[tuple[int, int]], out_dir: Path | None = None) -> list[Path]:
    """Download the given months plus the zone lookup. Returns local file paths."""
    out_dir = out_dir or config.RAW_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for year, month in months:
        dest = out_dir / month_filename(year, month)
        _download(month_url(year, month), dest)
        paths.append(dest)
    zones = out_dir / "taxi_zone_lookup.csv"
    _download(config.ZONE_LOOKUP_URL, zones)
    paths.append(zones)
    return paths
