"""Storage of transactions: an in-memory list that is also saved to the CSV file."""
from __future__ import annotations

import csv
import math
import threading
from datetime import date
from pathlib import Path

from .data import DataError, load_transactions

MAX_AMOUNT = 1_000_000_000


class TransactionStore:
    """Holds the transactions. `add` validates the input and appends it to the CSV file."""

    def __init__(self, transactions: list[dict] | None = None, csv_path: str | Path | None = None):
        self.csv_path = Path(csv_path) if csv_path else None
        if transactions is None:
            if self.csv_path is None:
                raise ValueError("Give either transactions or csv_path")
            # an empty (header-only) or not yet created file is a valid empty app
            transactions = (load_transactions(self.csv_path, allow_empty=True)
                            if self.csv_path.exists() else [])
        self._items = list(transactions)
        self._lock = threading.Lock()

    def all(self) -> list[dict]:
        with self._lock:
            return list(self._items)

    def add(self, day: str, kind: str, amount: float, merchant: str, category: str) -> dict:
        """Validate and add one transaction. kind is 'expense' or 'income'; amount is positive."""
        try:
            parsed_day = date.fromisoformat(day)
        except (TypeError, ValueError) as exc:
            raise DataError("Invalid date, use YYYY-MM-DD") from exc
        if not 2000 <= parsed_day.year <= 2100:
            raise DataError("Date is out of the allowed range")
        if kind not in ("expense", "income"):
            raise DataError("Type must be 'expense' or 'income'")
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or not math.isfinite(amount):
            raise DataError("Amount must be a number")
        if not 0 < amount <= MAX_AMOUNT:
            raise DataError("Amount must be greater than 0 and not more than 1 000 000 000")

        merchant = (merchant or "").strip()
        category = (category or "").strip()
        for label, value, limit in (("Merchant", merchant, 60), ("Category", category, 30)):
            if not value or len(value) > limit:
                raise DataError(f"{label} must be 1-{limit} characters")
            if any(ord(ch) < 32 for ch in value):
                raise DataError(f"{label} contains invalid characters")
        if merchant[0] in "=+@":  # protects against formulas when the CSV is opened in Excel
            raise DataError("Merchant must not start with '=', '+' or '@'")

        record = {
            "date": parsed_day,
            "amount": float(-amount if kind == "expense" else amount),
            "merchant": merchant,
            "category": category,
        }
        with self._lock:
            self._items.append(record)
            if self.csv_path is not None:
                self._append_csv(record)
        return record

    def _append_csv(self, record: dict) -> None:
        amount = record["amount"]
        text = str(int(amount)) if float(amount).is_integer() else f"{amount:.2f}"
        needs_newline = False
        if self.csv_path.exists() and self.csv_path.stat().st_size > 0:
            with self.csv_path.open("rb") as f:
                f.seek(-1, 2)
                needs_newline = f.read(1) not in (b"\n", b"\r")
        is_new = not self.csv_path.exists() or self.csv_path.stat().st_size == 0
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        with self.csv_path.open("a", newline="", encoding="utf-8") as f:
            if is_new:
                f.write("date,amount,merchant,category\n")
            if needs_newline:
                f.write("\n")
            csv.writer(f).writerow([record["date"].isoformat(), text, record["merchant"], record["category"]])
