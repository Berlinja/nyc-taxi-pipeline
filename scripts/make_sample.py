"""Generate the committed sample fixtures (seeded, reproducible, offline).

Real TLC monthly files are ~50MB with millions of rows. CI and the test suite
run against this small synthetic slice instead, using the *real* column schema
so a real download is a drop-in replacement.

Run: python scripts/make_sample.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_TRIPS = 6000
OUT = Path(__file__).resolve().parents[1] / "data" / "sample"

# A real subset of the TLC taxi zone lookup (LocationID, Borough, Zone, service_zone).
ZONES = [
    (4, "Manhattan", "Alphabet City", "Yellow Zone"),
    (43, "Manhattan", "Central Park", "Yellow Zone"),
    (45, "Manhattan", "Chinatown", "Yellow Zone"),
    (48, "Manhattan", "Clinton East", "Yellow Zone"),
    (50, "Manhattan", "Clinton West", "Yellow Zone"),
    (68, "Manhattan", "East Chelsea", "Yellow Zone"),
    (79, "Manhattan", "East Village", "Yellow Zone"),
    (87, "Manhattan", "Financial District North", "Yellow Zone"),
    (88, "Manhattan", "Financial District South", "Yellow Zone"),
    (90, "Manhattan", "Flatiron", "Yellow Zone"),
    (100, "Manhattan", "Garment District", "Yellow Zone"),
    (107, "Manhattan", "Gramercy", "Yellow Zone"),
    (113, "Manhattan", "Greenwich Village North", "Yellow Zone"),
    (114, "Manhattan", "Greenwich Village South", "Yellow Zone"),
    (125, "Manhattan", "Hudson Sq", "Yellow Zone"),
    (132, "Queens", "JFK Airport", "Airports"),
    (137, "Manhattan", "Kips Bay", "Yellow Zone"),
    (138, "Queens", "LaGuardia Airport", "Airports"),
    (142, "Manhattan", "Lincoln Square East", "Yellow Zone"),
    (143, "Manhattan", "Lincoln Square West", "Yellow Zone"),
    (148, "Manhattan", "Lower East Side", "Yellow Zone"),
    (158, "Manhattan", "Meatpacking/West Village West", "Yellow Zone"),
    (161, "Manhattan", "Midtown Center", "Yellow Zone"),
    (162, "Manhattan", "Midtown East", "Yellow Zone"),
    (163, "Manhattan", "Midtown North", "Yellow Zone"),
    (164, "Manhattan", "Midtown South", "Yellow Zone"),
    (170, "Manhattan", "Murray Hill", "Yellow Zone"),
    (186, "Manhattan", "Penn Station/Madison Sq West", "Yellow Zone"),
    (209, "Manhattan", "Seaport", "Yellow Zone"),
    (230, "Manhattan", "Times Sq/Theatre District", "Yellow Zone"),
    (231, "Manhattan", "TriBeCa/Civic Center", "Yellow Zone"),
    (234, "Manhattan", "Union Sq", "Yellow Zone"),
    (236, "Manhattan", "Upper East Side North", "Yellow Zone"),
    (237, "Manhattan", "Upper East Side South", "Yellow Zone"),
    (238, "Manhattan", "Upper West Side North", "Yellow Zone"),
    (239, "Manhattan", "Upper West Side South", "Yellow Zone"),
    (246, "Manhattan", "West Chelsea/Hudson Yards", "Yellow Zone"),
    (249, "Manhattan", "West Village", "Yellow Zone"),
    (262, "Manhattan", "Yorkville East", "Yellow Zone"),
    (263, "Manhattan", "Yorkville West", "Yellow Zone"),
]


def make_trips(rng: np.random.Generator) -> pd.DataFrame:
    ids = np.array([z[0] for z in ZONES])
    # Trips spread across 3 days in Jan 2024, weighted toward daytime/evening.
    day0 = np.datetime64("2024-01-15T00:00:00")
    minute_offsets = rng.integers(0, 3 * 24 * 60, size=N_TRIPS)
    # Bias pickups toward hours 7-22 by resampling early-morning trips.
    pickup = day0 + minute_offsets.astype("timedelta64[m]")

    distance = np.round(rng.gamma(shape=2.0, scale=1.6, size=N_TRIPS), 2)
    duration_min = np.maximum(1, np.round(distance * rng.uniform(2.5, 5.0, N_TRIPS))).astype(int)
    dropoff = pickup + duration_min.astype("timedelta64[m]")

    fare = np.round(3.0 + distance * 2.75 + rng.normal(0, 1.5, N_TRIPS), 2)
    fare = np.clip(fare, 3.0, None)
    tolls = np.where(rng.random(N_TRIPS) < 0.08, np.round(rng.uniform(2, 12, N_TRIPS), 2), 0.0)
    payment = rng.choice([1, 2], size=N_TRIPS, p=[0.7, 0.3])  # 1=card, 2=cash
    # Tips only on card payments.
    tip = np.where(payment == 1, np.round(fare * rng.uniform(0.1, 0.3, N_TRIPS), 2), 0.0)
    congestion = np.full(N_TRIPS, 2.5)
    total = np.round(fare + tolls + tip + congestion, 2)

    df = pd.DataFrame(
        {
            "VendorID": rng.choice([1, 2], size=N_TRIPS),
            "tpep_pickup_datetime": pickup,
            "tpep_dropoff_datetime": dropoff,
            "passenger_count": rng.choice([1, 1, 1, 2, 2, 3, 4], size=N_TRIPS),
            "trip_distance": distance,
            "PULocationID": rng.choice(ids, size=N_TRIPS),
            "DOLocationID": rng.choice(ids, size=N_TRIPS),
            "payment_type": payment,
            "fare_amount": fare,
            "tip_amount": tip,
            "tolls_amount": tolls,
            "congestion_surcharge": congestion,
            "total_amount": total,
        }
    )
    return df


def inject_dirty(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Add ~120 malformed rows so the staging filters and quality tests have teeth."""
    dirty = df.sample(120, random_state=SEED).copy()
    dirty.loc[dirty.index[:30], "fare_amount"] = -5.0                       # negative fare
    dirty.loc[dirty.index[30:60], "trip_distance"] = 99999.0                # impossible distance
    dirty.loc[dirty.index[60:90], "tpep_dropoff_datetime"] = (             # dropoff before pickup
        dirty.loc[dirty.index[60:90], "tpep_pickup_datetime"] - pd.Timedelta(minutes=5)
    )
    dirty.loc[dirty.index[90:120], "tpep_pickup_datetime"] = pd.NaT         # missing pickup
    return pd.concat([df, dirty], ignore_index=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    trips = inject_dirty(make_trips(rng), rng)
    trips.to_parquet(OUT / "yellow_tripdata_sample.parquet", index=False)

    zones = pd.DataFrame(ZONES, columns=["LocationID", "Borough", "Zone", "service_zone"])
    zones.to_csv(OUT / "taxi_zone_lookup.csv", index=False)

    print(f"wrote {len(trips)} trip rows -> {OUT / 'yellow_tripdata_sample.parquet'}")
    print(f"wrote {len(zones)} zones    -> {OUT / 'taxi_zone_lookup.csv'}")


if __name__ == "__main__":
    main()
