"""Tools exposed to the LLM. All calculations are done here, in plain code.

All three tools, their schemas for the LLM, argument validation and execution are implemented.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import timedelta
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
    """Estimate the balance after N days. Pure arithmetic, no LLM involved."""
    if current_balance is None:
        return {"error": "current_balance is required. Ask the user for their current balance."}

    as_of = max(t["date"] for t in transactions)
    span_days = (as_of - min(t["date"] for t in transactions)).days + 1

    subs = find_subscriptions(transactions)["subscriptions"]
    sub_merchants = {s["merchant"] for s in subs}

    variable_spend = sum(-t["amount"] for t in transactions
                         if t["amount"] < 0 and t["merchant"] not in sub_merchants)
    income = sum(t["amount"] for t in transactions if t["amount"] > 0)
    daily_spend = variable_spend / span_days
    daily_income = income / span_days

    end = as_of + timedelta(days=days)
    upcoming = 0.0
    for s in subs:
        next_date = as_of.fromisoformat(s["last_payment"]) + timedelta(days=s["interval_days"])
        while next_date <= end:
            upcoming += s["amount"]
            next_date += timedelta(days=s["interval_days"])

    expected = current_balance - daily_spend * days + daily_income * days - upcoming
    return {
        "as_of": as_of.isoformat(),
        "days": days,
        "current_balance": current_balance,
        "expected_balance": round(expected, 2),
        "breakdown": {
            "variable_spending": round(daily_spend * days, 2),
            "expected_income": round(daily_income * days, 2),
            "recurring_payments": round(upcoming, 2),
        },
        "assumptions": [
            "Spending and income continue at the average daily rate of the loaded history.",
            "Detected subscriptions are paid on their regular schedule.",
            f"Forecast starts from the last transaction date ({as_of.isoformat()}).",
        ],
    }


# ------------------------------------------------------- schemas for the LLM

TOOL_SPECS = {
    "analyze_expenses": {
        "description": "Spending totals per category and top merchants for one month. "
                       "Use for questions about how much was spent and on what.",
        "parameters": {
            "type": "object",
            "properties": {
                "period": {"type": "string", "pattern": r"^\d{4}-(0[1-9]|1[0-2])$",
                           "description": "Month in YYYY-MM format, e.g. 2026-10"},
                "category": {"type": "string", "description": "Optional category filter, e.g. groceries"},
            },
            "required": ["period"],
        },
    },
    "find_subscriptions": {
        "description": "Find recurring payments (subscriptions) in the transaction history.",
        "parameters": {
            "type": "object",
            "properties": {
                "min_occurrences": {"type": "integer", "minimum": 2, "maximum": 12,
                                    "description": "Minimum number of payments to count as recurring (default 2)"},
            },
            "required": [],
        },
    },
    "forecast_balance": {
        "description": "Forecast the account balance after N days. "
                       "Requires the user's current balance; ask the user if it is unknown.",
        "parameters": {
            "type": "object",
            "properties": {
                "days": {"type": "integer", "minimum": 1, "maximum": 90,
                         "description": "How many days ahead to forecast (1-90)"},
                "current_balance": {"type": "number", "description": "The user's current balance"},
            },
            "required": ["days"],
        },
    },
}

TOOL_SCHEMAS = [
    {"type": "function", "function": {"name": name, **spec}} for name, spec in TOOL_SPECS.items()
]

TOOL_FUNCTIONS = {
    "analyze_expenses": analyze_expenses,
    "find_subscriptions": find_subscriptions,
    "forecast_balance": forecast_balance,
}

# ---------------------------------------------------------------- validation

_TYPES = {"string": str, "integer": int, "number": (int, float)}


def validate_args(tool_name: str, args) -> str | None:
    """Return an error message if the arguments are invalid, otherwise None."""
    if tool_name not in TOOL_SPECS:
        return f"Unknown tool: {tool_name}"
    if not isinstance(args, dict):
        return "Arguments must be a JSON object"

    schema = TOOL_SPECS[tool_name]["parameters"]
    props = schema["properties"]

    for name in schema.get("required", []):
        if name not in args:
            return f"Missing required argument: {name}"

    for name, value in args.items():
        if name not in props:
            return f"Unexpected argument: {name}"
        rule = props[name]
        expected = _TYPES[rule["type"]]
        if isinstance(value, bool) or not isinstance(value, expected):
            return f"Argument '{name}' must be of type {rule['type']}"
        if "minimum" in rule and value < rule["minimum"]:
            return f"Argument '{name}' must be >= {rule['minimum']}"
        if "maximum" in rule and value > rule["maximum"]:
            return f"Argument '{name}' must be <= {rule['maximum']}"
        if "pattern" in rule and not re.match(rule["pattern"], value):
            return f"Argument '{name}' has an invalid format"
    return None


def execute_tool(tool_name: str, args, transactions: list[dict]) -> dict:
    """Validate the arguments and run the tool. Never raises; errors are returned as data."""
    error = validate_args(tool_name, args)
    if error:
        return {"error": f"Invalid arguments: {error}"}
    try:
        return TOOL_FUNCTIONS[tool_name](transactions, **args)
    except Exception as exc:  # a tool must never crash the agent
        return {"error": f"Tool failed: {exc}"}
