"""Subscriptions, debts and savings goals added by the user. Stored in a small JSON file."""
from __future__ import annotations

import json
import math
import os
import tempfile
import threading
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

from .data import DataError

MAX_AMOUNT = 1_000_000_000
KINDS = ("subscriptions", "debts", "goals")


class NotFoundError(DataError):
    """Raised when an item with the given id does not exist."""


def _amount(value, label: str = "Amount", allow_zero: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise DataError(f"{label} must be a number")
    low_ok = value >= 0 if allow_zero else value > 0
    if not low_ok or value > MAX_AMOUNT:
        raise DataError(f"{label} must be greater than 0 and not more than 1 000 000 000")
    return float(value)


def _text(value, label: str, limit: int = 60) -> str:
    value = (value or "").strip()
    if not value or len(value) > limit:
        raise DataError(f"{label} must be 1-{limit} characters")
    if any(ord(ch) < 32 for ch in value):
        raise DataError(f"{label} contains invalid characters")
    return value


def _date(value, label: str, required: bool = False) -> str | None:
    if value in (None, ""):
        if required:
            raise DataError(f"{label} is required")
        return None
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise DataError(f"{label}: use the format YYYY-MM-DD") from None
    if not 2000 <= parsed.year <= 2100:
        raise DataError(f"{label} is out of the allowed range")
    return parsed.isoformat()


class FinanceState:
    """Thread-safe store of subscriptions, debts and goals (in memory, optionally saved to a file)."""

    def __init__(self, path: str | Path | None = None, initial: dict | None = None):
        self.path = Path(path) if path else None
        self._lock = threading.RLock()
        self._data = {kind: [] for kind in KINDS}
        if self.path is not None and self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise DataError(f"Cannot read {self.path}: {exc}") from exc
            if not isinstance(loaded, dict):
                raise DataError(f"{self.path}: expected a JSON object")
            for kind in KINDS:
                items = loaded.get(kind, [])
                if not isinstance(items, list):
                    raise DataError(f"{self.path}: '{kind}' must be a list")
                for item in items:
                    self._check_item(kind, item)
                self._data[kind] = items
        elif initial:
            for kind in KINDS:
                self._data[kind] = deepcopy(initial.get(kind, []))

    _FIELDS = {
        "subscriptions": ("id", "name", "amount", "interval_days", "next_date"),
        "debts": ("id", "person", "direction", "total", "paid"),
        "goals": ("id", "name", "target", "saved"),
    }

    def _check_item(self, kind: str, item) -> None:
        """A hand-edited file must not crash the app later: check the shape when loading."""
        if not isinstance(item, dict) or any(f not in item for f in self._FIELDS[kind]):
            raise DataError(f"{self.path}: every item in '{kind}' needs the fields {', '.join(self._FIELDS[kind])}")
        for f in self._FIELDS[kind]:
            if f in ("amount", "total", "paid", "target", "saved", "id", "interval_days"):
                if isinstance(item[f], bool) or not isinstance(item[f], (int, float)):
                    raise DataError(f"{self.path}: '{f}' in '{kind}' must be a number")

    # ------------------------------------------------------------------ reading
    def snapshot(self) -> dict:
        with self._lock:
            return deepcopy(self._data)

    def upcoming(self, today: date, days: int = 14) -> list[dict]:
        """Next payments of the subscriptions within `days` days (the date is rolled forward)."""
        result = []
        for sub in self.snapshot()["subscriptions"]:
            when = date.fromisoformat(sub["next_date"])
            step = timedelta(days=sub["interval_days"])
            while when < today:
                when += step
            if when <= today + timedelta(days=days):
                result.append({"id": sub["id"], "name": sub["name"], "amount": sub["amount"],
                               "date": when.isoformat()})
        return sorted(result, key=lambda item: item["date"])

    # ------------------------------------------------------------------ adding
    def add_subscription(self, name, amount, interval_days, next_date) -> dict:
        if isinstance(interval_days, bool) or not isinstance(interval_days, int) or not 7 <= interval_days <= 365:
            raise DataError("Interval must be a whole number of days from 7 to 365")
        item = {"name": _text(name, "Name"), "amount": _amount(amount),
                "interval_days": interval_days, "next_date": _date(next_date, "Next payment date", required=True)}
        return self._add("subscriptions", item)

    def add_debt(self, person, direction, total, due_date=None) -> dict:
        if direction not in ("i_owe", "owed_to_me"):
            raise DataError("Direction must be 'i_owe' or 'owed_to_me'")
        item = {"person": _text(person, "Person"), "direction": direction, "total": _amount(total),
                "paid": 0.0, "due_date": _date(due_date, "Due date")}
        return self._add("debts", item)

    def add_goal(self, name, target, deadline=None, saved=0) -> dict:
        target = _amount(target, "Target")
        saved = _amount(saved, "Saved amount", allow_zero=True)
        item = {"name": _text(name, "Name"), "target": target, "saved": min(saved, target),
                "deadline": _date(deadline, "Deadline")}
        return self._add("goals", item)

    # ------------------------------------------------------------------ changing
    def pay_debt(self, item_id: int, amount) -> dict:
        amount = _amount(amount)
        with self._lock:
            debt = self._find("debts", item_id)
            remaining = debt["total"] - debt["paid"]
            if amount > remaining + 1e-9:
                raise DataError(f"The payment is larger than the remaining debt ({remaining:g})")
            debt["paid"] = round(debt["paid"] + amount, 2)
            self._save()
            return dict(debt)

    def contribute_goal(self, item_id: int, amount) -> dict:
        amount = _amount(amount)
        with self._lock:
            goal = self._find("goals", item_id)
            goal["saved"] = round(min(goal["target"], goal["saved"] + amount), 2)
            self._save()
            return dict(goal)

    def delete(self, kind: str, item_id: int) -> None:
        if kind not in KINDS:
            raise NotFoundError("Unknown section")
        with self._lock:
            item = self._find(kind, item_id)
            self._data[kind].remove(item)
            self._save()

    # ------------------------------------------------------------------ internals
    def _add(self, kind: str, item: dict) -> dict:
        with self._lock:
            item["id"] = max((x["id"] for x in self._data[kind]), default=0) + 1
            self._data[kind].append(item)
            self._save()
            return dict(item)

    def _find(self, kind: str, item_id: int) -> dict:
        for item in self._data[kind]:
            if item["id"] == item_id:
                return item
        raise NotFoundError("Item not found")

    def _save(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)  # a crash never leaves a half-written file
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
