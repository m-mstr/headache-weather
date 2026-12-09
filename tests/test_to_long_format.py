"""tests for reshaping the Open-Meteo response into long format."""

import pytest
from ingestion.open_meteo import to_long_format

# 2 hours x 4 variables = 8 values, one of them missing (None).
COMPLETE_PAYLOAD = {
    "hourly": {
        "time": ["2026-11-01T00:00", "2026-11-01T01:00"],
        "pressure_msl": [1032.0, 1032.2],
        "temperature_2m": [11.9, None],
        "relative_humidity_2m": [65.0, 70.0],
        "precipitation": [0.0, 0.1],
    }
}

# Same shape, but precipitation is missing entirely.
INCOMPLETE_PAYLOAD = {
    "hourly": {
        "time": ["2026-11-01T00:00", "2026-11-01T01:00"],
        "pressure_msl": [1032.0, 1032.2],
        "temperature_2m": [11.9, 11.1],
        "relative_humidity_2m": [65.0, 70.0],
    }
}


def test_to_long_format_makes_one_row_per_hour_and_variable():
    result = to_long_format(COMPLETE_PAYLOAD, "baltimore")

    assert len(result) == 7  # 2 hours x 4 variables, minus 1 missing value
    assert list(result.columns) == ["location_id", "observed_at", "variable", "value"]
    assert str(result["observed_at"].dt.tz) == "UTC"

    pressure_at_1am = result[
        (result["variable"] == "pressure_msl")
        & (result["observed_at"] == "2026-11-01T01:00Z")
    ]
    assert pressure_at_1am["value"].tolist() == [1032.2]


def test_to_long_format_drops_missing_values():
    result = to_long_format(COMPLETE_PAYLOAD, "baltimore")

    assert not result["value"].isna().any()


def test_to_long_format_raises_when_variable_missing():
    with pytest.raises(ValueError, match="precipitation"):
        to_long_format(INCOMPLETE_PAYLOAD, "baltimore")
