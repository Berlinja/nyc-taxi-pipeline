# NYC Taxi ELT Pipeline

![ci](https://github.com/Berlinja/nyc-taxi-pipeline/actions/workflows/ci.yml/badge.svg)

A small, self-contained **ELT pipeline** over New York City's public
[TLC yellow-taxi trip data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page):
downloads raw Parquet, loads it into a [DuckDB](https://duckdb.org) warehouse,
transforms it through layered SQL models, runs declarative data-quality tests,
and publishes a Markdown summary.

No API keys, no cloud account, no Docker — `pip install` and run. No LLMs.

## Architecture

```mermaid
flowchart LR
    A[TLC Parquet<br/>+ zone lookup] -->|extract.py<br/>urllib, idempotent| B[data/raw/]
    B -->|read_parquet| C[(DuckDB)]
    C -->|staging models| D[stg_trips<br/>stg_zones]
    D -->|marts models| E[fct_daily_trips<br/>fct_trips_by_hour<br/>dim_zone_performance]
    E --> F[quality.py<br/>data tests]
    E --> G[report.py<br/>reports/summary.md]
```

**Extract → Load → Transform → Test → Report**, orchestrated by `run.py`.

## Quickstart

```bash
pip install -r requirements.txt

# Run the whole pipeline against the committed sample (offline, ~1s):
python run.py all --sample

# ...then read the output:
cat reports/summary.md
```

Run against **real data** (downloads ~50 MB per month to `data/raw/`):

```bash
python run.py all            # extract 3 recent months -> build -> test -> report
```

Individual stages:

```bash
python run.py extract --last 3      # download recent months + zone lookup
python run.py build [--sample]      # (re)build the DuckDB models
python run.py test                  # run data-quality tests
python run.py report                # write reports/summary.md
```

## Project layout

```
run.py                    CLI entry point (extract | build | test | report | all)
config.py                 paths, TLC source URLs, model layer order
pipeline/
  extract.py              download monthly Parquet + zone lookup (stdlib, idempotent)
  transform.py            DuckDB SQL-model runner (staging -> marts)
  quality.py              declarative data-quality tests (schema.yml -> SQL assertions)
  report.py               marts -> reports/summary.md
models/
  schema.yml              test declarations (not_null, unique, accepted_range, relationships)
  staging/                clean, typed source tables
  marts/                  analytics-ready fact/dim tables
scripts/make_sample.py    regenerate the seeded sample fixtures
data/sample/              committed synthetic slice (real TLC schema) for tests + CI
tests/test_pipeline.py    unit + end-to-end tests (no network)
```

## Data model

**Staging** (`models/staging/`) cleans and types the raw feed — one row per valid trip:

- `stg_trips` — filters the malformed rows real TLC data is full of (missing timestamps,
  dropoff-before-pickup, negative money, impossible distances) and renames columns to snake_case.
- `stg_zones` — the LocationID → borough / neighbourhood lookup.

**Marts** (`models/marts/`) are analytics-ready aggregates:

- `fct_daily_trips` — trips, passengers, revenue, avg distance/duration, tip rate per day.
- `fct_trips_by_hour` — demand curve across the 24-hour clock.
- `dim_zone_performance` — pickup-zone leaderboard (trips + revenue by neighbourhood).

## Data quality

Tests are declared per column in [`models/schema.yml`](models/schema.yml), dbt-style, and run
as SQL count-of-violations assertions — any failing rows fail the pipeline (and CI):

| test | checks |
| --- | --- |
| `not_null` | column has no NULLs |
| `unique` | column has no duplicate values |
| `accepted_range` | values within `{min, max}` (either bound optional) |
| `relationships` | every value exists in a referenced table (foreign key) |

The committed sample deliberately includes 120 malformed rows so the staging filters and these
tests demonstrably do something — `stg_trips` drops them, and the tests pass on the clean result.

## How this maps to dbt

The SQL-model + `schema.yml` layout mirrors [dbt](https://www.getdbt.com): `transform.py`
materialises layered models in dependency order and `quality.py` runs generic tests — the core of
what dbt does, in ~80 lines and 3 dependencies. `dbt-duckdb` is a drop-in future swap (the models
and tests translate almost verbatim); it's omitted here only because dbt-core is currently broken
on Python 3.14.

## Development

```bash
pytest -q                        # unit + end-to-end tests (offline)
python scripts/make_sample.py    # regenerate the sample fixtures (seeded, deterministic)
```

CI (`.github/workflows/ci.yml`) runs `build --sample`, `test`, and `pytest` on Python 3.12.

## Data source & attribution

Trip data and the taxi zone lookup are published by the
[NYC Taxi & Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)
as public open data.
