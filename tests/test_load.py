"""unit tests for loading weather data into DuckDB"""

from datetime import date

import duckdb
import pandas as pd

from ingestion.load import create_raw_weather_table, last_observed, load_from, load_into_db

TODAY = date(2026, 12, 8)


def make_long_df() -> pd.DataFrame:
    """build a small long-format DataFrame like to_long_format() returns"""
    return pd.DataFrame({
        "location_id": ["baltimore", "baltimore"],
        "observed_at": pd.to_datetime(["2026-11-01T00:00Z", "2026-11-01T01:00Z"], utc=True),
        "variable": ["pressure_msl", "pressure_msl"],
        "value": [1032.0, 1032.2],
    })


def make_db() -> duckdb.DuckDBPyConnection:
    """open a throwaway in-memory database with the raw table created"""
    con = duckdb.connect(":memory:")
    create_raw_weather_table(con)
    return con


def test_create_raw_weather_table_is_idempotent():
    con = make_db()

    create_raw_weather_table(con)  # second call must not fail

    columns = con.sql("describe raw.weather_hourly").fetchall()
    assert [(row[0], row[1]) for row in columns] == [
        ("location_id", "VARCHAR"),
        ("observed_at", "TIMESTAMP WITH TIME ZONE"),
        ("variable", "VARCHAR"),
        ("value", "DOUBLE"),
        ("_loaded_at", "TIMESTAMP WITH TIME ZONE"),
    ]


def test_load_into_db_inserts_rows_with_one_loaded_at():
    con = make_db()

    load_into_db(con, make_long_df())

    row_count, distinct_loads, missing_loads = con.sql("""
        select
            count(*),
            count(distinct _loaded_at),
            count(*) filter (where _loaded_at is null)
        from raw.weather_hourly
    """).fetchall()[0]
    assert row_count == 2
    assert distinct_loads == 1
    assert missing_loads == 0


def test_load_into_db_appends_on_repeat_load():
    con = make_db()
    df = make_long_df()

    load_into_db(con, df)
    load_into_db(con, df)

    assert con.sql("select count(*) from raw.weather_hourly").fetchall() == [(4,)]


def test_load_into_db_does_not_modify_input():
    con = make_db()
    df = make_long_df()

    load_into_db(con, df)

    assert list(df.columns) == ["location_id", "observed_at", "variable", "value"]


def test_last_observed_returns_none_when_table_empty():
    con = make_db()

    assert last_observed(con, "baltimore") is None


def test_load_from_backfills_when_table_empty():
    con = make_db()

    assert load_from(con, "baltimore", TODAY) == date(2024, 12, 8)


def test_load_from_overlaps_from_newest_observation_in_utc():
    con = make_db()
    # force a non-UTC session so the test catches a missing UTC conversion on any machine:
    # the newest row, 2026-11-01 01:00 UTC, is still Oct 31 in New York
    con.sql("set timezone = 'America/New_York'")
    load_into_db(con, make_long_df())

    assert load_from(con, "baltimore", TODAY) == date(2026, 10, 25)


def test_load_from_ignores_other_locations():
    con = make_db()
    load_into_db(con, make_long_df())

    assert load_from(con, "denver", TODAY) == date(2024, 12, 8)
