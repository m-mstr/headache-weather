"""unit tests for reading, validating, and converting the headache CSV"""

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

from ingestion.headaches import read_headaches, to_utc, validate_headaches

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)
KNOWN_LOCATIONS = {"baltimore"}
SAMPLE_CSV = Path(__file__).parent.parent / "data" / "sample" / "headaches.csv"


def make_headaches(**overrides: list[str]) -> pd.DataFrame:
    """build a valid 2-row headache DataFrame (all text, like read_headaches returns);
    pass a column name to replace that column's values"""
    columns = {
        "started_at": ["2025-01-04T06:16:00-05:00", "2025-07-22T07:19:00-04:00"],
        "severity": ["6", "7"],
        "location_id": ["baltimore", "baltimore"],
        "notes": ["", "after a long drive"],
    }
    return pd.DataFrame({**columns, **overrides})


def test_read_headaches_keeps_every_value_as_text(tmp_path):
    path = tmp_path / "headaches.csv"
    path.write_text(
        "started_at,severity,location_id,notes\n"
        "2025-01-04T06:16:00-05:00,07,baltimore,\n"
    )

    df = read_headaches(path)

    assert df.loc[0, "severity"] == "07"
    assert df.loc[0, "notes"] == ""


HEADER = "started_at,severity,location_id,notes\n"


@pytest.mark.parametrize(
    "rows",
    [
        "2025-01-04T06:16:00-05:00,6,baltimore,woke up, bad\n",
        "2025-01-03T06:16:00-05:00,6,baltimore,\n2025-01-04T06:16:00-05:00,7,baltimore,a, b\n",
    ],
)
def test_read_headaches_reports_unquoted_comma_in_notes(tmp_path, rows):
    path = tmp_path / "headaches.csv"
    path.write_text(HEADER + rows)

    with pytest.raises(ValueError, match="has 5 fields, expected 4"):
        read_headaches(path)


def test_read_headaches_accepts_quoted_comma_in_notes(tmp_path):
    path = tmp_path / "headaches.csv"
    path.write_text(HEADER + '2025-01-04T06:16:00-05:00,6,baltimore,"woke up, bad"\n')

    assert read_headaches(path).loc[0, "notes"] == "woke up, bad"


def test_error_row_numbers_match_file_lines_despite_blank_lines(tmp_path):
    path = tmp_path / "headaches.csv"
    path.write_text(
        HEADER + "2025-01-04T06:16:00-05:00,6,baltimore,\n\n2025-01-05T06:16:00-05:00,11,baltimore,\n"
    )
    df = read_headaches(path)

    with pytest.raises(ValueError, match="row 4: '11'"):
        validate_headaches(df, KNOWN_LOCATIONS, NOW)


def test_validate_headaches_accepts_a_valid_file():
    validate_headaches(make_headaches(), KNOWN_LOCATIONS, NOW)


def test_validate_headaches_accepts_the_committed_sample_file():
    df = read_headaches(SAMPLE_CSV)

    validate_headaches(df, KNOWN_LOCATIONS, NOW)


def test_validate_headaches_rejects_wrong_columns_immediately():
    df = make_headaches().rename(columns={"severity": "pain"})

    with pytest.raises(ValueError, match="expected columns"):
        validate_headaches(df, KNOWN_LOCATIONS, NOW)


@pytest.mark.parametrize(
    ("column", "bad_value", "expected_message"),
    [
        ("started_at", "01/04/2025 6:16pm", "is not an ISO 8601 timestamp"),
        ("started_at", "2025-13-45T06:16:00-05:00", "is not an ISO 8601 timestamp"),
        ("started_at", "", "is not an ISO 8601 timestamp"),
        ("started_at", "2025-01-04T06:16:00", "has no UTC offset"),
        ("started_at", "2026-12-09T09:00:00-05:00", "is in the future"),
        ("started_at", "0001-01-01T00:00:00+05:00", "is out of the supported date range"),
        ("severity", "0", "is not a whole number from 1 to 10"),
        ("severity", "11", "is not a whole number from 1 to 10"),
        ("severity", "7.5", "is not a whole number from 1 to 10"),
        ("severity", "7ish", "is not a whole number from 1 to 10"),
        ("severity", "", "is not a whole number from 1 to 10"),
        ("severity", "²", "is not a whole number from 1 to 10"),
        ("location_id", "baltimroe", "is not in locations.csv"),
    ],
)
def test_validate_headaches_rejects_bad_value(column, bad_value, expected_message):
    df = make_headaches()
    df.loc[1, column] = bad_value

    with pytest.raises(ValueError) as error:
        validate_headaches(df, KNOWN_LOCATIONS, NOW)

    message = str(error.value)
    assert expected_message in message
    assert "row 3:" in message


def test_validate_headaches_rejects_duplicate_started_at():
    df = make_headaches(started_at=["2025-01-04T06:16:00-05:00"] * 2)

    with pytest.raises(ValueError, match="row 3: started_at .* is the same moment as row 2"):
        validate_headaches(df, KNOWN_LOCATIONS, NOW)


def test_validate_headaches_rejects_same_moment_written_with_different_offsets():
    df = make_headaches(started_at=["2025-01-04T06:16:00-05:00", "2025-01-04T11:16:00+00:00"])

    with pytest.raises(ValueError, match="row 3: .* is the same moment as row 2"):
        validate_headaches(df, KNOWN_LOCATIONS, NOW)


def test_validate_headaches_reports_every_problem_at_once():
    df = make_headaches(severity=["0", "11"], location_id=["baltimroe", "baltimore"])

    with pytest.raises(ValueError, match="has 3 problems"):
        validate_headaches(df, KNOWN_LOCATIONS, NOW)


def test_validate_headaches_judges_future_against_the_given_now():
    df = make_headaches(started_at=["2026-12-09T09:00:00-05:00", "2025-07-22T07:19:00-04:00"])
    later = datetime(2026, 12, 10, tzinfo=timezone.utc)

    validate_headaches(df, KNOWN_LOCATIONS, later)


def test_to_utc_converts_each_row_by_its_own_offset():
    result = to_utc(make_headaches())

    assert result["started_at"].tolist() == [
        pd.Timestamp("2025-01-04T11:16:00Z"),
        pd.Timestamp("2025-07-22T11:19:00Z"),
    ]
    assert str(result["started_at"].dt.tz) == "UTC"


def test_to_utc_accepts_every_iso_shape_the_validator_accepts():
    df = make_headaches(started_at=["2025-01-04T06:16:00-05:00", "2025-01-05T06:16-05:00"])
    validate_headaches(df, KNOWN_LOCATIONS, NOW)

    result = to_utc(df)

    assert result["started_at"].tolist() == [
        pd.Timestamp("2025-01-04T11:16:00Z"),
        pd.Timestamp("2025-01-05T11:16:00Z"),
    ]


def test_to_utc_converts_severity_to_integers():
    result = to_utc(make_headaches())

    assert result["severity"].tolist() == [6, 7]
    assert pd.api.types.is_integer_dtype(result["severity"])


def test_to_utc_does_not_modify_input():
    df = make_headaches()

    to_utc(df)

    assert df["started_at"].tolist() == ["2025-01-04T06:16:00-05:00", "2025-07-22T07:19:00-04:00"]
    assert df["severity"].tolist() == ["6", "7"]


def test_validate_headaches_accepts_a_header_only_file():
    empty = make_headaches(started_at=[], severity=[], location_id=[], notes=[])

    validate_headaches(empty, KNOWN_LOCATIONS, NOW)
