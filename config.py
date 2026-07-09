"""Central paths and source URLs. No secrets, no API keys needed."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent

DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
SAMPLE_DIR = DATA_DIR / "sample"
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"
DUCKDB_PATH = ROOT / "nyc_taxi.duckdb"

# Public NYC TLC trip-data host — Parquet files, no auth, no key.
TLC_BASE = "https://d37ci6vzurychx.cloudfront.net/trip-data"
ZONE_LOOKUP_URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"

# Model layers run in this order; files within a layer run alphabetically.
# ponytail: two-layer ordering, not a real DAG resolver. Add topological sort
# if models ever gain intra-layer dependencies.
LAYERS = ["staging", "marts"]
