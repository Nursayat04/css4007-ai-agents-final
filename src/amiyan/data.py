"""Loading and validating the transactions CSV."""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

REQUIRED_COLUMNS = ["date", "amount", "merchant", "category"]


class DataError(ValueError):
    """Raised when the CSV file is missing or malformed."""


def load_transactions(path: str | Path, allow_empty: bool = False) -> list[dict]:
    """Read a CSV file and return a list of transactions.

    Columns: date (YYYY-MM-DD), amount (negative = expense, positive = income),
    merchant, category.
    """
    p = Path(path)
    if not p.exists():
        raise DataError(f"File not found: {path}")

    with p.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        columns = reader.fieldnames or []
        missing = [c for c in REQUIRED_COLUMNS if c not in columns]
        if missing:
            raise DataError(f"Missing columns: {', '.join(missing)}")

        rows = []
        for line_no, row in enumerate(reader, start=2):
            try:
                rows.append({
                    "date": date.fromisoformat(row["date"]),
                    "amount": float(row["amount"]),
                    "merchant": row["merchant"].strip(),
                    "category": row["category"].strip(),
                })
            except (ValueError, TypeError, AttributeError) as exc:
                raise DataError(f"Bad row at line {line_no}: {exc}") from exc

    if not rows and not allow_empty:
        raise DataError("The file contains no transactions")
    return rows
