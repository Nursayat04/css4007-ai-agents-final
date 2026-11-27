"""Loading and validating the transactions CSV."""
from __future__ import annotations

from pathlib import Path

REQUIRED_COLUMNS = ["date", "amount", "merchant", "category"]


class DataError(ValueError):
    """Raised when the CSV file is missing or malformed."""


def load_transactions(path: str | Path) -> list[dict]:
    """Read a CSV file and return a list of transactions.

    Columns: date (YYYY-MM-DD), amount (negative = expense, positive = income),
    merchant, category.

    TODO: implement reading and validation (missing file, missing columns, bad rows).
    """
    raise NotImplementedError
