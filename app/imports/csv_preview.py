"""Strict CSV validation for read-only import previews; never persists uploaded rows."""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from datetime import date
from typing import Any

MAX_CSV_BYTES = 5 * 1024 * 1024
MAX_CSV_ROWS = 10_000
MAX_TEXT_LENGTH = 100
MAX_INTEGER = 9_223_372_036_854_775_807
REQUIRED_COLUMNS = (
    "operation_date",
    "region",
    "product",
    "units_sold",
    "revenue_irr",
    "production_units",
    "scrap_units",
    "inventory_units",
)
_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class CSVPreviewError(ValueError):
    """Raised when an uploaded CSV does not match the reviewed AION schema."""


def _integer(value: str | None, column: str, row_number: int) -> int:
    text = (value or "").strip()
    if not text or not text.isascii() or not text.isdigit():
        raise CSVPreviewError(f"Row {row_number}: {column} must be a non-negative integer.")
    number = int(text)
    if number > MAX_INTEGER:
        raise CSVPreviewError(f"Row {row_number}: {column} is too large.")
    return number


def parse_csv_preview(raw: bytes) -> dict[str, Any]:
    """Validate a bounded UTF-8 CSV and return a small preview without storing it."""
    if len(raw) > MAX_CSV_BYTES:
        raise CSVPreviewError("CSV exceeds the 5 MB upload limit.")
    if not raw:
        raise CSVPreviewError("CSV file is empty.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CSVPreviewError("CSV must use UTF-8 encoding.") from exc

    try:
        reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        headers = reader.fieldnames or []
        if len(headers) != len(set(headers)):
            raise CSVPreviewError("CSV contains duplicate column names.")
        if tuple(headers) != REQUIRED_COLUMNS:
            raise CSVPreviewError(
                "CSV headers must match the AION template exactly and in the documented order."
            )

        preview: list[dict[str, Any]] = []
        seen: set[tuple[str, str, str]] = set()
        row_count = 0
        totals = {
            "units_sold": 0,
            "revenue_irr": 0,
            "production_units": 0,
            "scrap_units": 0,
            "inventory_units": 0,
        }
        min_date: str | None = None
        max_date: str | None = None

        for row_number, raw_row in enumerate(reader, start=2):
            if None in raw_row:
                raise CSVPreviewError(f"Row {row_number}: unexpected extra columns.")
            if all(not (value or "").strip() for value in raw_row.values()):
                continue
            row_count += 1
            if row_count > MAX_CSV_ROWS:
                raise CSVPreviewError(f"CSV exceeds the {MAX_CSV_ROWS:,} row limit.")
            if any(value is None for value in raw_row.values()):
                raise CSVPreviewError(f"Row {row_number}: one or more cells are missing.")

            values = {key: (value or "").strip() for key, value in raw_row.items()}
            for column, value in values.items():
                if len(value) > 500:
                    raise CSVPreviewError(f"Row {row_number}: {column} is too long.")
                if any(unicodedata.category(char) == "Cc" for char in value):
                    raise CSVPreviewError(f"Row {row_number}: {column} contains a control character.")
                if value.lstrip().startswith(("=", "+", "-", "@")):
                    raise CSVPreviewError(f"Row {row_number}: formula-like cell is not allowed.")

            date_text = values["operation_date"]
            if not _DATE_PATTERN.fullmatch(date_text):
                raise CSVPreviewError(f"Row {row_number}: operation_date must be YYYY-MM-DD.")
            try:
                parsed_date = date.fromisoformat(date_text)
            except ValueError as exc:
                raise CSVPreviewError(f"Row {row_number}: operation_date is invalid.") from exc
            if not values["region"] or len(values["region"]) > MAX_TEXT_LENGTH:
                raise CSVPreviewError(f"Row {row_number}: region is required and limited to 100 characters.")
            if not values["product"] or len(values["product"]) > MAX_TEXT_LENGTH:
                raise CSVPreviewError(f"Row {row_number}: product is required and limited to 100 characters.")

            numeric = {
                column: _integer(values[column], column, row_number)
                for column in totals
            }
            if numeric["scrap_units"] > numeric["production_units"]:
                raise CSVPreviewError(f"Row {row_number}: scrap_units cannot exceed production_units.")

            key = (date_text, values["region"], values["product"])
            if key in seen:
                raise CSVPreviewError(f"Row {row_number}: duplicate date/region/product record.")
            seen.add(key)

            row = {
                "operation_date": parsed_date.isoformat(),
                "region": values["region"],
                "product": values["product"],
                **numeric,
            }
            for column in totals:
                totals[column] += numeric[column]
            min_date = date_text if min_date is None else min(min_date, date_text)
            max_date = date_text if max_date is None else max(max_date, date_text)
            if len(preview) < 10:
                preview.append(row)

    except csv.Error as exc:
        raise CSVPreviewError("CSV structure is invalid.") from exc

    if row_count == 0:
        raise CSVPreviewError("CSV contains no data rows.")
    production = totals["production_units"]
    totals["scrap_rate_percent"] = round(totals["scrap_units"] / production * 100, 2) if production else 0
    return {
        "accepted": True,
        "persisted": False,
        "data_mode": "uploaded_preview_unstored",
        "row_count": row_count,
        "date_range": {"start": min_date, "end": max_date},
        "totals": totals,
        "preview": preview,
        "preview_limit": 10,
        "message": "CSV validated successfully. No data has been saved or imported.",
    }
