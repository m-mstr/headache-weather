# Headache & Weather Trigger Tracker

A data pipeline and analysis project that pairs headache logs with hourly
weather data to look for environmental triggers (pressure drops, humidity,
temperature swings).

Case study: [mattmister.com/projects/headache-weather](https://mattmister.com/projects/headache-weather)

> Work in progress.

## Stack
**Now:** Python, pandas, DuckDB, dbt, pytest. **Planned:** BigQuery, GitHub Actions, Looker Studio.

## Roadmap
| Phase | Status | Issue |
|---|---|---|
| 1. Foundations: repo, uv project, conventions | ✅ Done | - |
| 2. Extract & load: hourly weather from Open-Meteo into DuckDB | ✅ Done | - |
| 2. Extract & load: synthetic headache log into DuckDB | ✅ Done | - |
| 3. Transform: dbt staging, intermediate, and mart models | ✅ Done | [#1](https://github.com/m-mstr/headache-weather/issues/1) |
| 4. CI: tests, linting, and dbt builds on every PR | Planned | [#2](https://github.com/m-mstr/headache-weather/issues/2) |
| 5. Analysis: do weather conditions predict headaches? | Planned | [#3](https://github.com/m-mstr/headache-weather/issues/3) |
| 6. Dashboard: Looker Studio on BigQuery | Planned | [#4](https://github.com/m-mstr/headache-weather/issues/4) |
| 7. Orchestration: Airflow | Planned | [#5](https://github.com/m-mstr/headache-weather/issues/5) |
| 8. App: Streamlit logging and forecast alerts | Planned | [#6](https://github.com/m-mstr/headache-weather/issues/6) |

The public repo contains only **sample data**: weather for a stand-in city
(Baltimore, MD) and a synthetic headache log. Real health data stays local and
is never committed.

## Prerequisites
- [uv](https://docs.astral.sh/uv/): installs the pinned Python version (3.12) and all dependencies.

## Setup
```bash
git clone https://github.com/m-mstr/headache-weather.git
cd headache-weather
uv sync
```
`uv sync` creates a virtual environment in `.venv` and installs the exact versions recorded in `uv.lock`.

## Run the ingestion
```bash
uv run python -m ingestion
```
Loads three sources into `sample.duckdb`:

| Source | Raw table | Load strategy |
|---|---|---|
| Hourly weather (pressure, temperature, humidity, precipitation) from the [Open-Meteo](https://open-meteo.com/) historical API, for each location in `data/sample/locations.csv` | `raw.weather_hourly` | **Incremental append** |
| The headache log, `data/sample/headaches.csv` | `raw.headaches` | **Full refresh** |
| The locations list, `data/sample/locations.csv` | `raw.locations` | **Full refresh** |

**Weather**
- **First run:** backfills two years of history.
- **Later runs:** load incrementally, starting 7 days before the newest stored
  hour to pick up revised values. Each load is stamped with `_loaded_at`, and
  the dbt staging layer keeps only the newest version of each hour.
- Only completed days (through yesterday, UTC) are loaded.

**Headaches**
- The CSV is the source of truth: every run replaces `raw.headaches` with the
  file's current contents, so edits and deletions are picked up.
- The file is validated before anything is loaded, and the replace runs in a
  transaction: a bad file or a failed load leaves the previous table untouched.

All timestamps are stored in UTC.

To check what was loaded:
```bash
uv run python -c "import duckdb; print(duckdb.connect('sample.duckdb').sql('select variable, count(*) from raw.weather_hourly group by variable'))"
uv run python -c "import duckdb; print(duckdb.connect('sample.duckdb').sql('select count(*) from raw.headaches'))"
```

## Transform with dbt
The dbt project lives in [`headache_weather/`](headache_weather/) and turns the
raw tables into a small star schema. Run dbt from inside that folder, because
the database paths in `profiles.yml` are relative to it:
```bash
cd headache_weather
uv run dbt deps    # first time only: installs dbt_utils
uv run dbt build   # loads the seed, builds every model, runs every test
```

The models are split into three layers:

| Layer | Models | What it does |
|---|---|---|
| Staging | `stg_weather_hourly`, `stg_headaches`, `stg_locations` | One model per raw table. Removes duplicate weather hours (newest load wins) and turns empty notes into nulls. |
| Intermediate | `int_weather_hourly_pivoted`, `int_weather_hourly_pressure_changes` | Pivots weather to one row per location and hour, then adds 3, 12, and 24 hour pressure changes. |
| Marts | `fct_headaches`, `fct_weather_hourly`, `dim_location`, `dim_date`, `dim_variable` | The tables analysis and dashboards read from. |

Both fact tables carry a `local_date`, the day in the location's own timezone,
so a headache at 11 PM is matched with that day's weather and not the next UTC
day. `dim_variable` comes from a seed, [`seeds/variables.csv`](headache_weather/seeds/variables.csv),
which holds each variable's unit and the range of values that could actually occur.

Tests cover the grain of every model (no duplicate keys), required columns,
value ranges such as severity 1 to 10, and that every location, variable, and
date a fact points to exists in its dimension.

To browse the docs, including the lineage graph from raw tables to marts:
```bash
uv run dbt docs generate
uv run dbt docs serve
```

The full run order from a fresh clone is ingestion, then `dbt build`. The
synthetic headache generator reads the staging layer, so if you regenerate the
sample, do it after `dbt build`, then run the ingestion and `dbt build` again to
pick up the new file.

## The headache log
One row per headache:

```csv
started_at,severity,location_id,notes
2025-01-04T06:16:00-05:00,7,baltimore,woke up with it
```

| Column | Rule |
|---|---|
| `started_at` | ISO 8601 local time **with its UTC offset** (`-05:00` in winter, `-04:00` in summer for New York). A timestamp without an offset is rejected rather than guessed. Must not be in the future or be the same moment as an earlier row (compared in UTC, so `06:16-05:00` and `11:16+00:00` count as duplicates). |
| `severity` | Whole number from 1 to 10 |
| `location_id` | Must exist in `locations.csv`; it decides which weather the headache is compared with |
| `notes` | Optional free text; not used in the analysis |

If the file breaks any rule, the run stops before touching the database and
lists every problem with its line number:
```text
headaches.csv has 2 problems:
row 14: started_at '2025-03-09T14:00:00' has no UTC offset
row 22: '11' severity is not a whole number from 1 to 10
```

## Synthetic sample data
`data/sample/headaches.csv` is **generated, not real**. It is produced by
[`scripts/generate_synthetic_headaches.py`](scripts/generate_synthetic_headaches.py)
from the sample weather, with one planted trigger:

> On any local day whose largest 24-hour pressure drop is **at least 8 hPa**, a
> headache occurs with probability **35%**; on all other days, **5%**.

Times (6:00 to 22:59 local) and severities (1 to 10) are random. A fixed seed makes
the output reproducible for a given weather table; the committed CSV is the
canonical sample.

The phase 5 analysis doesn't use this rule. If it finds the effect in the data
anyway, the pipeline and the method work. In the committed sample the actual
rates came out at 30% and 5%, so even a known effect shows up with some noise.

To regenerate it (requires `sample.duckdb` with the dbt models built, so run the
ingestion and `dbt build` first):
```bash
uv run python -m scripts.generate_synthetic_headaches
```

## Using your own data
Put your own `locations.csv` and `headaches.csv` (same formats as the sample)
in `data/private/`, then set `DATASET=private` (see [Configuration](#configuration)).
The pipeline then writes to `private.duckdb`. `data/private/` and all `.duckdb`
files are gitignored, so personal health data never reaches the repo.

dbt builds against `sample.duckdb` by default. To build your own data instead:
```bash
cd headache_weather
uv run dbt build --target private
```

## Run the tests
```bash
uv run pytest
```
These cover the Python ingestion. The data tests live in dbt and run with
`dbt build`.

## Configuration
Settings are read from environment variables or a `.env` file. See
[`.env.example`](.env.example) for the available settings:
```bash
cp .env.example .env
```
`DATASET` (default `sample`) selects which data the pipeline uses. The public
repo ships only the `sample` dataset; `private` data stays local and is never
committed.

## License
[MIT](LICENSE)
