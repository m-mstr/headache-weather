"""entry: run ingestion pipeline"""

import os
from dotenv import load_dotenv
from pathlib import Path
import pandas as pd
import duckdb
from datetime import datetime, timezone, timedelta

from ingestion.load import create_raw_weather_table, load_from, load_into_db
from ingestion.open_meteo import fetch_hourly_weather, to_long_format

ALLOWED_DATASETS = ["sample", "private"]


def main() -> None:
    """figure out which dataset to read, and load new data into database using chosen dataset"""
    load_dotenv()
    dataset = os.getenv("DATASET", default="sample")
    if dataset not in ALLOWED_DATASETS:
        raise ValueError(f"{dataset} is not an allowed dataset, the allowed datasets are {ALLOWED_DATASETS}")

    path = Path("data") / dataset / "locations.csv"
    locations = pd.read_csv(path)

    with duckdb.connect(f"{dataset}.duckdb") as con:
        create_raw_weather_table(con)

        end_date = datetime.now(timezone.utc).date() - timedelta(days=1)

        for row in locations.itertuples(index=False):
            start_date = load_from(con, row.location_id, end_date)
            payload = fetch_hourly_weather(row.latitude, row.longitude, start_date, end_date)
            reshaped = to_long_format(payload, row.location_id)
            load_into_db(con, reshaped)


if __name__ == "__main__":
    main()
