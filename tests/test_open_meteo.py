"""tests for open meteo client"""

from datetime import date
from ingestion import open_meteo

class FakeResponse:

    def __init__(self, payload: dict):
        self.payload = payload

    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict:
        return self.payload

def test_fetch_hourly_weather_sends_expected_result(monkeypatch):
    captured = {}

    def fake_get(url, params, timeout):
        captured["url"] = url
        captured["params"] = params
        captured["timeout"] = timeout
        return FakeResponse({"hourly": {"time": []}})

    monkeypatch.setattr(open_meteo.requests, "get", fake_get)

    result = open_meteo.fetch_hourly_weather(
        39.29, -76.61, date(2026, 11, 1), date(2026, 11, 2)
    )

    assert captured["url"] == open_meteo.ARCHIVE_URL
    assert captured["params"]["start_date"] == "2026-11-01"
    assert captured["params"]["end_date"] == "2026-11-02"
    assert captured["params"]["hourly"].split(",") == open_meteo.HOURLY_VARIABLES
    assert captured["params"]["timezone"] == "UTC"
    assert captured["timeout"] == open_meteo.REQUEST_TIMEOUT_SECONDS
    assert result == {"hourly": {"time": []}}