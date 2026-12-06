"""Tools exposed to the LLM. All calculations are done here, in plain code.

Status: analyze_expenses and find_subscriptions are implemented; the rest are stubs.
"""
from __future__ import annotations

import re
from collections import defaultdict
from statistics import median


def analyze_expenses(transactions: list[dict], period: str, category: str | None = None) -> dict:
    """Totals per category and top merchants for one month (period = YYYY-MM).

    Returns {"error": ...} when the period is malformed or has no expense data,
    so the LLM can tell the user honestly instead of inventing numbers.
    """
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", period):
        return {"error": "period must be in YYYY-MM format, e.g. 2026-10"}

    # keep only expenses (negative amounts) from the requested month
    expenses = [
        t for t in transactions
        if t["amount"] < 0 and t["date"].strftime("%Y-%m") == period
    ]
    if category:
        expenses = [t for t in expenses if t["category"].lower() == category.lower()]
    if not expenses:
        return {"error": f"No expense data for period {period}"
                         + (f" and category '{category}'" if category else "")}

    # sum by category and by merchant
    by_category: dict[str, float] = defaultdict(float)
    by_merchant: dict[str, float] = defaultdict(float)
    for t in expenses:
        by_category[t["category"]] += -t["amount"]
        by_merchant[t["merchant"]] += -t["amount"]

    top = sorted(by_merchant.items(), key=lambda kv: kv[1], reverse=True)[:3]
    return {
        "period": period,
        "total_spent": round(sum(by_category.values()), 2),
        "by_category": {k: round(v, 2) for k, v in sorted(by_category.items(), key=lambda kv: -kv[1])},
        "top_merchants": [{"merchant": m, "spent": round(v, 2)} for m, v in top],
    }


def find_subscriptions(transactions: list[dict], min_occurrences: int = 2) -> dict:
    """Find recurring payments: same merchant, similar amount, regular interval.

    A merchant is a subscription if it has at least `min_occurrences` payments,
    the amounts are within 10% of the typical amount, and the gaps between
    payments are regular (differ by at most 4 days, typical gap 6-35 days).
    """
    # 1. group expenses (negative amounts) by merchant
    groups: dict[str, list[dict]] = defaultdict(list)
    for t in transactions:
        if t["amount"] < 0:
            groups[t["merchant"]].append(t)

    found = []
    for merchant, items in groups.items():
        if len(items) < min_occurrences:
            continue

        # 2. look at amounts and the number of days between payments
        items.sort(key=lambda t: t["date"])
        amounts = [-t["amount"] for t in items]
        gaps = [(b["date"] - a["date"]).days for a, b in zip(items, items[1:])]
        typical_gap = median(gaps)
        typical_amount = median(amounts)

        # 3. decide: similar amounts + regular interval = subscription
        similar_amounts = all(abs(a - typical_amount) <= 0.1 * typical_amount for a in amounts)
        regular_gaps = max(gaps) - min(gaps) <= 4 and 6 <= typical_gap <= 35
        if similar_amounts and regular_gaps:
            found.append(
                {
                    "merchant": merchant,
                    "amount": round(typical_amount, 2),
                    "interval_days": int(typical_gap),
                    "occurrences": len(items),
                    "last_payment": items[-1]["date"].isoformat(),
                    "approx_monthly_cost": round(typical_amount * 30 / typical_gap, 2),
                }
            )

    found.sort(key=lambda s: s["approx_monthly_cost"], reverse=True)
    return {"subscriptions": found, "count": len(found)}


def forecast_balance(transactions: list[dict], days: int, current_balance: float | None = None) -> dict:
    """Estimate the balance after N days (pure arithmetic, no LLM).

    TODO: implement.
    """
    raise NotImplementedError


# TODO: JSON schemas of the tools that are sent to the LLM
TOOL_SCHEMAS: list[dict] = []


def validate_args(tool_name: str, args) -> str | None:
    """Return an error message if the arguments are invalid, otherwise None.

    TODO: implement.
    """
    raise NotImplementedError


def execute_tool(tool_name: str, args, transactions: list[dict]) -> dict:
    """Validate the arguments and run the tool. Errors are returned as data.

    TODO: implement.
    """
    raise NotImplementedError
