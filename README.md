# Headache & Weather Trigger Tracker

A data pipeline and analysis project that pairs headache logs with hourly
weather data to look for environmental triggers (pressure drops, humidity,
temperature swings).

> Work in progress.

## Stack
Python · DuckDB · BigQuery · dbt · GitHub Actions · Looker Studio

## Roadmap
| Phase | Status | Issue |
|---|---|---|
| 1. Foundations: repo, uv project, conventions | ✅ Done | - |
| 2. Extract & load: hourly weather from Open-Meteo into DuckDB | ✅ Done | [#1](https://github.com/m-mstr/headache-weather/issues/1) |
| 2. Extract & load: synthetic headache log into DuckDB | ✅ Done | [#3](https://github.com/m-mstr/headache-weather/issues/3) |
| 3. Transform: dbt staging, intermediate, and mart models | Planned | [#4](https://github.com/m-mstr/headache-weather/issues/4) |
| 4. CI: tests, linting, and dbt builds on every PR | Planned | [#5](https://github.com/m-mstr/headache-weather/issues/5) |
| 5. Analysis: do weather conditions predict headaches? | Planned | [#6](https://github.com/m-mstr/headache-weather/issues/6) |
| 6. Dashboard: Looker Studio on BigQuery | Planned | [#7](https://github.com/m-mstr/headache-weather/issues/7) |
| 7. Orchestration: Airflow | Planned | [#8](https://github.com/m-mstr/headache-weather/issues/8) |
| 8. App: Streamlit logging and forecast alerts | Planned | [#9](https://github.com/m-mstr/headache-weather/issues/9) |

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
Loads both sources into `sample.duckdb`:

| Source | Raw table | Load strategy |
|---|---|---|
| Hourly weather (pressure, temperature, humidity, precipitation) from the [Open-Meteo](https://open-meteo.com/) historical API, for each location in `data/sample/locations.csv` | `raw.weather_hourly` | **Incremental append** |
| The headache log, `data/sample/headaches.csv` | `raw.headaches` | **Full refresh** |

**Weather**
- **First run:** backfills two years of history.
- **Later runs:** load incrementally, starting 7 days before the newest stored
  hour to pick up revised values. Each load is stamped with `_loaded_at`;
  duplicates are resolved downstream.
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

Times (6:00–22:59 local) and severities (1–10) are random. A fixed seed makes
the output reproducible for a given weather table; the committed CSV is the
canonical sample.

The phase 5 analysis doesn't use this rule. If it finds the effect in the data
anyway, the pipeline and the method work. In the committed sample the actual
rates came out at 30% and 5%, so even a known effect shows up with some noise.

To regenerate it (requires `sample.duckdb`, so run the ingestion first):
```bash
uv run python -m scripts.generate_synthetic_headaches
```

## Using your own data
Put your own `locations.csv` and `headaches.csv` (same formats as the sample)
in `data/private/`, then set `DATASET=private` (see [Configuration](#configuration)).
The pipeline then writes to `private.duckdb`. `data/private/` and all `.duckdb`
files are gitignored, so personal health data never reaches the repo.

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