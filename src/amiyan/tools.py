"""Tools exposed to the LLM. All calculations are done here, in plain code.

Tools for the LLM (expenses, subscriptions, forecast, period summary, debts, goals), their schemas,
argument validation and execution.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from datetime import date, timedelta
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


MIN_FORECAST_HISTORY_DAYS = 28


def forecast_balance(transactions: list[dict], days: int, current_balance: float | None = None) -> dict:
    """Estimate the balance after N days. Pure arithmetic, no LLM involved."""
    if current_balance is None:
        return {"error": "current_balance is required. Ask the user for their current balance."}

    as_of = max(t["date"] for t in transactions)
    span_days = (as_of - min(t["date"] for t in transactions)).days + 1
    if span_days < MIN_FORECAST_HISTORY_DAYS:
        # a forecast from a few days would multiply one salary or one purchase by the whole horizon
        return {"error": f"Not enough history for a forecast: the transactions cover {span_days} day(s), "
                         f"at least {MIN_FORECAST_HISTORY_DAYS} days are needed. Tell the user to add more records."}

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


# ------------------------------------------------ period summary and planner tools

MAX_PERIOD_DAYS = 366


def _parse_day(value, label: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a date in YYYY-MM-DD format") from None


def summarize_period(transactions: list[dict], start: str, end: str) -> dict:
    """Income, expenses, net result and savings rate between two dates (inclusive)."""
    try:
        first, last = _parse_day(start, "start"), _parse_day(end, "end")
    except ValueError as exc:
        return {"error": str(exc)}
    if last < first:
        return {"error": "end must not be before start"}
    days = (last - first).days + 1
    if days > MAX_PERIOD_DAYS:
        return {"error": f"The period must not be longer than {MAX_PERIOD_DAYS} days"}

    items = [t for t in transactions if first <= t["date"] <= last]
    income = sum(t["amount"] for t in items if t["amount"] > 0)
    by_category: dict[str, float] = defaultdict(float)
    by_merchant: dict[str, float] = defaultdict(float)
    for t in items:
        if t["amount"] < 0:
            by_category[t["category"]] += -t["amount"]
            by_merchant[t["merchant"]] += -t["amount"]
    expenses = sum(by_category.values())
    net = income - expenses
    top = sorted(by_merchant.items(), key=lambda kv: kv[1], reverse=True)[:3]

    result = {
        "start": first.isoformat(),
        "end": last.isoformat(),
        "days": days,
        "transactions": len(items),
        "income": round(income, 2),
        "expenses": round(expenses, 2),
        "net": round(net, 2),
        "savings_rate_percent": round(net / income * 100, 1) if income > 0 else None,
        "average_daily_spending": round(expenses / days, 2),
        "by_category": {k: round(v, 2) for k, v in sorted(by_category.items(), key=lambda kv: -kv[1])},
        "top_merchants": [{"merchant": m, "spent": round(v, 2)} for m, v in top],
    }
    if not items:
        result["note"] = "No transactions in this period"
    return result


def spending_series(transactions: list[dict], start: date, end: date) -> dict:
    """Spending for a chart: one point per day (up to 62 days), otherwise one point per week."""
    spent: dict[date, float] = defaultdict(float)
    for t in transactions:
        if t["amount"] < 0 and start <= t["date"] <= end:
            spent[t["date"]] += -t["amount"]
    days = (end - start).days + 1
    if days <= 62:
        points = [{"label": (start + timedelta(days=i)).isoformat(),
                   "spent": round(spent[start + timedelta(days=i)], 2)} for i in range(days)]
        return {"unit": "day", "points": points}
    points = []
    for offset in range(0, days, 7):
        total = sum(spent[start + timedelta(days=offset + k)] for k in range(7)
                    if offset + k < days)
        points.append({"label": (start + timedelta(days=offset)).isoformat(), "spent": round(total, 2)})
    return {"unit": "week", "points": points}


def list_subscriptions(transactions: list[dict], state) -> dict:
    """Subscriptions added by the user plus recurring payments detected in the transactions."""
    manual = [{**s, "approx_monthly_cost": round(s["amount"] * 30 / s["interval_days"], 2)}
              for s in state.snapshot()["subscriptions"]]
    detected = find_subscriptions(transactions)["subscriptions"]
    return {
        "manual": manual,
        "detected": detected,
        "manual_monthly_total": round(sum(s["approx_monthly_cost"] for s in manual), 2),
        "detected_monthly_total": round(sum(s["approx_monthly_cost"] for s in detected), 2),
    }


def get_debts(transactions: list[dict], state) -> dict:
    """Debts: what the user owes and what is owed to the user."""
    debts = [{**d, "remaining": round(d["total"] - d["paid"], 2)} for d in state.snapshot()["debts"]]
    return {
        "debts": debts,
        "i_owe_remaining": round(sum(d["remaining"] for d in debts if d["direction"] == "i_owe"), 2),
        "owed_to_me_remaining": round(sum(d["remaining"] for d in debts if d["direction"] == "owed_to_me"), 2),
    }


def get_goals(transactions: list[dict], state, today: date | None = None) -> dict:
    """Savings goals with progress and the monthly amount needed to reach the deadline."""
    today = today or date.today()
    goals = []
    for g in state.snapshot()["goals"]:
        remaining = max(0.0, g["target"] - g["saved"])
        item = {**g, "remaining": round(remaining, 2),
                "percent": round(min(100.0, g["saved"] / g["target"] * 100), 1), "done": remaining == 0}
        if g.get("deadline") and remaining > 0:
            days_left = (date.fromisoformat(g["deadline"]) - today).days
            if days_left <= 0:
                item["overdue"] = True
            else:
                item["months_left"] = max(1, math.ceil(days_left / 30))
                item["monthly_needed"] = round(remaining / item["months_left"], 2)
        goals.append(item)
    return {"goals": goals}


def evaluate_purchase(transactions: list[dict], state, price: float, today: date | None = None) -> dict:
    """Can the user afford a purchase? Uses the last 90 days of transactions, debts and goals."""
    if not transactions:
        return {"error": "No transactions to base the evaluation on"}
    end = max(t["date"] for t in transactions)
    start = end - timedelta(days=89)
    period = summarize_period(transactions, start.isoformat(), end.isoformat())
    # divide by the months of history that really exist (at least 1, at most 3), not always by 3
    first = min((t["date"] for t in transactions if t["date"] >= start), default=end)
    months = max(1.0, ((end - first).days + 1) / 30)
    monthly_income = period["income"] / months
    monthly_expenses = period["expenses"] / months
    monthly_net = monthly_income - monthly_expenses
    debts = get_debts(transactions, state)
    goals = get_goals(transactions, state, today=today or end)["goals"]
    result = {
        "price": round(price, 2),
        "based_on_period": f"{start.isoformat()}..{end.isoformat()}",
        "months_of_history_used": round(months, 1),
        "avg_monthly_income": round(monthly_income, 2),
        "avg_monthly_expenses": round(monthly_expenses, 2),
        "avg_monthly_savings": round(monthly_net, 2),
        "price_vs_monthly_income": round(price / monthly_income, 2) if monthly_income > 0 else None,
        "i_owe_remaining": debts["i_owe_remaining"],
        "active_goals": [{"name": g["name"], "remaining": g["remaining"]} for g in goals if not g["done"]],
        "note": "Savings in the app are estimated from recorded income and expenses; actual cash on hand is unknown.",
    }
    if monthly_net > 0:
        result["months_to_save"] = round(price / monthly_net, 1)
    else:
        result["months_to_save"] = None
        result["warning"] = "Recorded expenses are not lower than income, so there is nothing to save from"
    return result


# ------------------------------------------------------- tools that WRITE data
# The data comes only from the user's own chat message, and the app validates it like the forms do.
# Everything written can be deleted in the "Планы" tab; the agent must tell the user what it saved.

def add_goal_tool(store, state, name: str, target: float, deadline: str | None = None, saved: float = 0) -> dict:
    return {"added": "goal", "item": state.add_goal(name, target, deadline, saved)}


def add_debt_tool(store, state, person: str, direction: str, total: float, due_date: str | None = None) -> dict:
    return {"added": "debt", "item": state.add_debt(person, direction, total, due_date)}


def add_subscription_tool(store, state, name: str, amount: float, interval_days: int, next_date: str) -> dict:
    return {"added": "subscription", "item": state.add_subscription(name, amount, interval_days, next_date)}


def add_transaction_tool(store, state, kind: str, amount: float, merchant: str, category: str,
                         date: str | None = None) -> dict:
    day = date or datetime_today().isoformat()
    record = store.add(day, kind, amount, merchant, category)
    return {"added": kind, "item": {**record, "date": record["date"].isoformat()}}


def datetime_today() -> "date":
    return date.today()


WRITE_FUNCTIONS = {
    "add_goal": add_goal_tool,
    "add_debt": add_debt_tool,
    "add_subscription": add_subscription_tool,
    "add_transaction": add_transaction_tool,
}


# ------------------------------------------------------- schemas for the LLM

_DATE = r"^\d{4}-\d{2}-\d{2}$"

TOOL_SPECS = {
    "analyze_expenses": {
        "description": "Spending totals per category and top merchants for one calendar month. "
                       "Use for questions about how much was spent and on what in a month.",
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
    "summarize_period": {
        "description": "Income, expenses, net result, savings rate and spending by category for any date range. "
                       "Use it first for questions about income vs expenses and for advice.",
        "parameters": {
            "type": "object",
            "properties": {
                "start": {"type": "string", "pattern": _DATE, "description": "First day, YYYY-MM-DD"},
                "end": {"type": "string", "pattern": _DATE, "description": "Last day, YYYY-MM-DD"},
            },
            "required": ["start", "end"],
        },
    },
    "find_subscriptions": {
        "description": "Find recurring payments (subscriptions) automatically in the transaction history.",
        "parameters": {
            "type": "object",
            "properties": {
                "min_occurrences": {"type": "integer", "minimum": 2, "maximum": 12,
                                    "description": "Minimum number of payments to count as recurring (default 2)"},
            },
            "required": [],
        },
    },
    "list_subscriptions": {
        "description": "All subscriptions: those the user added manually and those detected automatically, "
                       "with monthly totals.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    "get_debts": {
        "description": "The user's debts: what they owe, what others owe them, and the remaining amounts.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    "get_goals": {
        "description": "The user's savings goals with progress and the monthly amount needed to reach each deadline.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    "evaluate_purchase": {
        "description": "Evaluate whether the user can afford a purchase of a given price: average monthly savings, "
                       "months needed to save, debts and goals. Call it when the user gives the price of something they want to buy.",
        "parameters": {
            "type": "object",
            "properties": {
                "price": {"type": "number", "minimum": 1, "maximum": 1000000000,
                          "description": "Price of the purchase in tenge"},
            },
            "required": ["price"],
        },
    },
    "add_goal": {
        "description": "Save a new savings goal (what the user saves for). Use when the user asks to record/add a goal.",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "What the user saves for, e.g. a ring"},
            "target": {"type": "number", "minimum": 1, "maximum": 1000000000, "description": "Target amount in tenge"},
            "deadline": {"type": "string", "pattern": _DATE, "description": "Optional deadline YYYY-MM-DD"},
            "saved": {"type": "number", "minimum": 0, "maximum": 1000000000, "description": "Already saved, default 0"},
        }, "required": ["name", "target"]},
    },
    "add_debt": {
        "description": "Save a debt: 'i_owe' if the user owes someone, 'owed_to_me' if someone owes the user.",
        "parameters": {"type": "object", "properties": {
            "person": {"type": "string", "description": "Name of the person"},
            "direction": {"type": "string", "enum": ["i_owe", "owed_to_me"]},
            "total": {"type": "number", "minimum": 1, "maximum": 1000000000, "description": "Amount in tenge"},
            "due_date": {"type": "string", "pattern": _DATE, "description": "Optional due date YYYY-MM-DD"},
        }, "required": ["person", "direction", "total"]},
    },
    "add_subscription": {
        "description": "Save a subscription the user pays regularly.",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string", "description": "Service name"},
            "amount": {"type": "number", "minimum": 1, "maximum": 1000000000, "description": "Price per payment in tenge"},
            "interval_days": {"type": "integer", "minimum": 7, "maximum": 365, "description": "Days between payments (monthly = 30)"},
            "next_date": {"type": "string", "pattern": _DATE, "description": "Date of the next payment YYYY-MM-DD"},
        }, "required": ["name", "amount", "interval_days", "next_date"]},
    },
    "add_transaction": {
        "description": "Record an expense or income. Use when the user says they spent or received money. "
                       "If no date is given, it is recorded for today.",
        "parameters": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["expense", "income"]},
            "amount": {"type": "number", "minimum": 1, "maximum": 1000000000, "description": "Positive amount in tenge"},
            "merchant": {"type": "string", "description": "Where the money was spent or who paid"},
            "category": {"type": "string", "description": "groceries, food, transport, health, subscriptions, utilities, entertainment, other, or income"},
            "date": {"type": "string", "pattern": _DATE, "description": "Optional date YYYY-MM-DD, default today"},
        }, "required": ["kind", "amount", "merchant", "category"]},
    },
    "forecast_balance": {
        "description": "Forecast the account balance after N days. Requires the user's current balance; "
                       "if the user says how much money they have, use that amount.",
        "parameters": {
            "type": "object",
            "properties": {
                "days": {"type": "integer", "minimum": 1, "maximum": 90,
                         "description": "How many days ahead to forecast (1-90)"},
                "current_balance": {"type": "number",
                                    "description": "The user's current balance in tenge. "
                                                   "A phrase like 'I have 500000' means 500000"},
            },
            "required": ["days"],
        },
    },
}

TOOL_SCHEMAS = [
    {"type": "function", "function": {"name": name, **spec}} for name, spec in TOOL_SPECS.items()
]

# tools that only need the transactions
TOOL_FUNCTIONS = {
    "analyze_expenses": analyze_expenses,
    "summarize_period": summarize_period,
    "find_subscriptions": find_subscriptions,
    "forecast_balance": forecast_balance,
}

# tools that also need the planner data (manual subscriptions, debts, goals)
STATE_TOOL_FUNCTIONS = {
    "list_subscriptions": list_subscriptions,
    "get_debts": get_debts,
    "get_goals": get_goals,
    "evaluate_purchase": evaluate_purchase,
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
        if isinstance(value, float) and not math.isfinite(value):
            return f"Argument '{name}' must be a finite number"
        if "minimum" in rule and value < rule["minimum"]:
            return f"Argument '{name}' must be >= {rule['minimum']}"
        if "maximum" in rule and value > rule["maximum"]:
            return f"Argument '{name}' must be <= {rule['maximum']}"
        if "enum" in rule and value not in rule["enum"]:
            return f"Argument '{name}' must be one of {rule['enum']}"
        if "pattern" in rule and not re.match(rule["pattern"], value):
            return f"Argument '{name}' has an invalid format"
    return None


def execute_tool(tool_name: str, args, transactions: list[dict], state=None, store=None) -> dict:
    """Validate the arguments and run the tool. Never raises; errors are returned as data."""
    error = validate_args(tool_name, args)
    if error:
        return {"error": f"Invalid arguments: {error}"}
    try:
        if tool_name in WRITE_FUNCTIONS:
            if state is None or store is None:
                return {"error": "Saving data is not available in this session"}
            return WRITE_FUNCTIONS[tool_name](store, state, **args)
        if tool_name in STATE_TOOL_FUNCTIONS:
            if state is None:
                return {"error": "Subscriptions, debts and goals are not available in this session"}
            return STATE_TOOL_FUNCTIONS[tool_name](transactions, state, **args)
        return TOOL_FUNCTIONS[tool_name](transactions, **args)
    except Exception as exc:  # a tool must never crash the agent
        return {"error": f"Tool failed: {exc}"}
