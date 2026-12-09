# Headache & Weather Trigger Tracker

A data pipeline and analysis project that pairs headache logs with hourly
weather data to look for environmental triggers (pressure drops, humidity,
temperature swings).

> Work in progress.

## Stack
Python · DuckDB · BigQuery · dbt · GitHub Actions · Looker Studio

## Prerequisites
- [uv](https://docs.astral.sh/uv/): installs the pinned Python version (3.12) and all dependencies.

## Setup
```bash
git clone https://github.com/m-mstr/headache-weather.git
cd headache-weather
uv sync
```
`uv sync` creates a virtual environment in `.venv` and installs the exact versions recorded in `uv.lock`.

## Run the weather ingestion
```bash
uv run python -m ingestion
```
Pulls hourly weather (pressure, temperature, humidity, precipitation) from the
[Open-Meteo](https://open-meteo.com/) historical API for each location in
`data/sample/locations.csv` and appends it to the `raw.weather_hourly` table in
`sample.duckdb`.

- **First run:** backfills two years of history.
- **Later runs:** load incrementally, starting 7 days before the newest stored
  hour to pick up revised values. Each load is stamped with `_loaded_at`;
  duplicates are resolved downstream.
- All timestamps are stored in UTC, and only completed days (through yesterday, UTC) are loaded.

To check what was loaded:
```bash
uv run python -c "import duckdb; print(duckdb.connect('sample.duckdb').sql('select variable, count(*) from raw.weather_hourly group by variable'))"
```

## Run the tests
```bash
uv run pytest
```

## Configuration
Settings are read from environment variables or a `.env` file. See
[`.env.example`](.env.example) for the available settings:
```bash
cp .env.example .env
```
`DATASET` (default `sample`) selects which data the pipeline uses. The public
repo ships only the `sample` dataset; `private` data stays local and is never
committed.