"""generate table with synthetic headache data"""

import duckdb
import pandas as pd
import numpy as np

TRIGGER_DROP_HPA = 8
BASE_PROB = 0.05
TRIGGERED_PROB = 0.35
SEED = 42


def daily_max_drop(con: duckdb.DuckDBPyConnection, location_id: str, timezone: str) -> pd.DataFrame:
    """create daily max drop dataframe to dice roll generate synthetic headache data"""
    # proper dedupe later in dbt

    return con.sql("""--sql
        with dedupe as (
            select
                distinct observed_at, value
            from raw.weather_hourly
            where variable = 'pressure_msl' and location_id = ?
        ),

        drops as (
            select
                observed_at,
                -- 24 rows back = 24 hours back only because raw hourly data has no gaps
                lag(value, 24) over (order by observed_at) - value as drop_24h_hpa,
            from dedupe
        )

        select
            (observed_at at time zone ?)::date as local_date,
            max(drop_24h_hpa) as max_drop_hpa
        from drops
        where drop_24h_hpa is not null
        group by all
        order by local_date
    """, params=[location_id, timezone]).df()


def simulate_headaches(daily: pd.DataFrame, rng: np.random.Generator, location_id: str, timezone: str) -> pd.DataFrame:
    """generate headache log"""

    probabilities = np.where(daily["max_drop_hpa"] >= TRIGGER_DROP_HPA, TRIGGERED_PROB, BASE_PROB)
    rolls = rng.random(len(daily))
    has_headache = rolls < probabilities
    headache_days = daily[has_headache]

    hours = rng.integers(6, 23, size=len(headache_days))
    minutes = rng.integers(0, 60, size=len(headache_days))

    local_naive = pd.to_datetime(headache_days["local_date"]) + pd.to_timedelta(hours, unit="h") + pd.to_timedelta(minutes, unit="min")
    started_at = local_naive.dt.tz_localize(timezone).map(lambda t: t.isoformat())

    severity = rng.integers(1, 11, size=len(headache_days))

    return pd.DataFrame({
        "started_at": started_at,
        "severity": severity,
        "location_id": location_id,
        "notes": ""})


def main() -> None:
    """generate and write simulated headache data"""

    locations = pd.read_csv("data/sample/locations.csv")
    rng = np.random.default_rng(SEED)
    results = []

    with duckdb.connect("sample.duckdb", read_only=True) as con:
        for row in locations.itertuples(index=False):
            daily_drops = daily_max_drop(con, row.location_id, row.timezone)
            headaches = simulate_headaches(daily_drops, rng, row.location_id, row.timezone)
            results.append(headaches)

    combined = pd.concat(results)
    combined.to_csv("data/sample/headaches.csv", index=False)


if __name__ == "__main__":
    main()
