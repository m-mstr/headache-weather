"""client for the Open-Meteo historical weather API"""

from datetime import date
import requests
import pandas as pd

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

# weather fields
HOURLY_VARIABLES = [
    "pressure_msl",
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation"
]

REQUEST_TIMEOUT_SECONDS = 30


def fetch_hourly_weather(latitude: float, longitude: float, start_date: date, end_date: date) -> dict:
    """fetch hourly weather for one location and date range as parsed JSON"""

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "hourly": ",".join(HOURLY_VARIABLES),
        "timezone": "UTC"
    }

    response = requests.get(ARCHIVE_URL, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def validate_payload(payload_vars: dict) -> None:
    """validate payload variables for expected variables"""

    for variable in HOURLY_VARIABLES:
        if variable not in payload_vars:
            raise ValueError(f"Missing variable: {variable}")


def to_long_format(payload: dict, location_id: str) -> pd.DataFrame:
    """convert payload to long format (one row per variable per hour), and test api variables"""

    validate_payload(payload["hourly"])

    df = pd.DataFrame(payload["hourly"])
    df["location_id"] = location_id
    df = df.rename(columns={"time": "observed_at"})
    df["observed_at"] = pd.to_datetime(df["observed_at"], utc=True)
    df = df.melt(id_vars=["location_id", "observed_at"], var_name="variable")
    df = df.dropna(subset=["value"])
    return df
