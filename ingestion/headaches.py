"""load csv headache data"""

import csv
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


EXPECTED_COLUMNS = ["started_at", "severity", "location_id", "notes"]


def read_headaches(path: Path) -> pd.DataFrame:
    """read csv, everything as text, indexed so that index + 2 is the file line number"""
    with path.open(newline="") as file:
        reader = csv.reader(file)
        header = next(reader, [])
        records, line_numbers, errors = [], [], []
        for fields in reader:
            if not fields:
                continue
            if len(fields) != len(header):
                errors.append(
                    f"row {reader.line_num}: has {len(fields)} fields, expected {len(header)} "
                    "(put notes that contain commas in double quotes)"
                )
            records.append(fields)
            line_numbers.append(reader.line_num)

    if errors:
        raise ValueError(f"headaches.csv has {len(errors)} problems:\n" + "\n".join(errors))

    return pd.DataFrame(
        records, columns=header, index=[line - 2 for line in line_numbers], dtype=str
    )


def validate_headaches(df: pd.DataFrame, known_location_ids: set[str], now: datetime) -> None:
    """validate headache csv to verify it follows the contract"""

    errors = []

    if list(df.columns) != EXPECTED_COLUMNS:
        raise ValueError(f"expected columns: {EXPECTED_COLUMNS}, got {list(df.columns)}")

    first_row_by_moment = {}

    for index, value in df["started_at"].items():
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            errors.append(f"row {index + 2}: started_at '{value}' is not an ISO 8601 timestamp")
            continue

        if parsed.tzinfo is None:
            errors.append(f"row {index + 2}: started_at '{value}' has no UTC offset")
            continue
        if parsed > now:
            errors.append(f"row {index + 2}: started_at '{value}' is in the future")

        try:
            moment = parsed.astimezone(timezone.utc)
        except OverflowError:
            errors.append(f"row {index + 2}: started_at '{value}' is out of the supported date range")
            continue
        if moment in first_row_by_moment:
            errors.append(
                f"row {index + 2}: started_at '{value}' is the same moment as "
                f"row {first_row_by_moment[moment]}"
            )
        else:
            first_row_by_moment[moment] = index + 2

    for index, value in df["severity"].items():
        # '²'.isdigit() is True, but int('²') raises
        if not (value.isascii() and value.isdigit() and 1 <= int(value) <= 10):
            errors.append(f"row {index + 2}: '{value}' severity is not a whole number from 1 to 10")

    for index, value in df["location_id"].items():
        if value not in known_location_ids:
            errors.append(f"row {index + 2}: location_id '{value}' is not in locations.csv")

    if errors:
        raise ValueError(f"headaches.csv has {len(errors)} problems:\n" + "\n".join(errors))


def to_utc(df: pd.DataFrame) -> pd.DataFrame:
    """convert validated text to types: started_at to UTC timestamps, severity to int"""

    return df.assign(
        # without format, pandas infers one format from the first row and rejects other ISO shapes
        started_at=pd.to_datetime(df["started_at"], utc=True, format="ISO8601"),
        severity=df["severity"].astype(int),
    )
