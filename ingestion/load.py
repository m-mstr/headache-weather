"""load data from Open-Meteo into DuckDB"""

from datetime import datetime, date, timedelta, timezone
import duckdb
import pandas as pd

OVERLAP_DAYS = 7
BACKFILL_DAYS = 730


def create_raw_weather_table(con: duckdb.DuckDBPyConnection) -> None:
    """create schema and table if not exists"""

    con.sql("create schema if not exists raw")
    con.sql("""
        create table if not exists raw.weather_hourly (
            location_id varchar,
            observed_at timestamptz,
            variable varchar,
            value double,
            _loaded_at timestamptz
        )
    """)


def load_into_db(con: duckdb.DuckDBPyConnection, df: pd.DataFrame) -> None:
    """insert loaded at timestamp and load into db"""

    insert_stamped = df.assign(_loaded_at=pd.Timestamp.now(tz="UTC"))
    con.sql("insert into raw.weather_hourly by name select * from insert_stamped")


def last_observed(con: duckdb.DuckDBPyConnection, location_id: str) -> datetime | None:
    """return last observed date at the specified location id"""

    last_datetime = con.sql("""
        select
            max(observed_at)
        from raw.weather_hourly
        where location_id = ?
    """, params=[location_id]
    ).fetchall()

    return last_datetime[0][0]


def load_from(con: duckdb.DuckDBPyConnection, location_id: str, today: date) -> date:
    """if no data stored, load last ~2 years, otherwise 7 days prior to newest stored observation"""

    last_observed_date = last_observed(con, location_id)

    if last_observed_date is None:
        return today - timedelta(days=BACKFILL_DAYS)
    else:
        return last_observed_date.astimezone(timezone.utc).date() - timedelta(days=OVERLAP_DAYS)


def load_headaches(con: duckdb.DuckDBPyConnection, df: pd.DataFrame) -> None:
    """load headache data into duckdb"""

    con.sql("create schema if not exists raw")
    con.begin()
    try:
        con.sql("""--sql
            create or replace table raw.headaches (
                started_at timestamptz,
                severity integer,
                location_id varchar,
                notes varchar,
                _loaded_at timestamptz
            )
        """)
        insert_stamped = df.assign(_loaded_at=pd.Timestamp.now(tz="UTC"))
        con.sql("insert into raw.headaches by name select * from insert_stamped")
        con.commit()
    except Exception:
        con.rollback()
        raise


def load_locations(con: duckdb.DuckDBPyConnection, df: pd.DataFrame) -> None:
    """load location data into duckdb"""

    con.sql("create schema if not exists raw")
    con.begin()
    try:
        con.sql("""--sql
            create or replace table raw.locations (
                location_id varchar,
                name varchar,
                latitude double,
                longitude double,
                timezone varchar,
                _loaded_at timestamptz
            )
        """)
        insert_stamped = df.assign(_loaded_at=pd.Timestamp.now(tz="UTC"))
        con.sql("insert into raw.locations by name select * from insert_stamped")
        con.commit()
    except Exception:
        con.rollback()
        raise
