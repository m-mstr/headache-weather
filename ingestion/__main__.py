"""entry: run ingestion pipeline"""

import os
from dotenv import load_dotenv
from pathlib import Path
import pandas as pd
import duckdb
from datetime import datetime, timezone, timedelta

from ingestion.load import create_raw_weather_table, load_from, load_into_db, load_headaches, load_locations
from ingestion.open_meteo import fetch_hourly_weather, to_long_format
from ingestion.headaches import read_headaches, validate_headaches, to_utc

ALLOWED_DATASETS = ["sample", "private"]


def main() -> None:
    """figure out which dataset to read, and load new data into database using chosen dataset"""

    load_dotenv()
    dataset = os.getenv("DATASET", default="sample")
    if dataset not in ALLOWED_DATASETS:
        raise ValueError(f"{dataset} is not an allowed dataset, the allowed datasets are {ALLOWED_DATASETS}")

    locations_path = Path("data") / dataset / "locations.csv"
    locations = pd.read_csv(locations_path, dtype={"location_id": str})

    headaches_path = Path("data") / dataset / "headaches.csv"
    headaches = read_headaches(headaches_path)
    validate_headaches(headaches, set(locations["location_id"]), datetime.now(timezone.utc))
    headaches_utc = to_utc(headaches)

    with duckdb.connect(f"{dataset}.duckdb") as con:
        create_raw_weather_table(con)

        end_date = datetime.now(timezone.utc).date() - timedelta(days=1)

        load_locations(con, locations)

        for row in locations.itertuples(index=False):
            start_date = load_from(con, row.location_id, end_date)
            payload = fetch_hourly_weather(row.latitude, row.longitude, start_date, end_date)
            reshaped = to_long_format(payload, row.location_id)
            load_into_db(con, reshaped)

        load_headaches(con, headaches_utc)


if __name__ == "__main__":
    main()
