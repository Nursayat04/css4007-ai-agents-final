from datetime import date

from amiyan.tools import execute_tool, forecast_balance, validate_args


def tx(day, amount, merchant, category="other"):
    return {"date": date.fromisoformat(day), "amount": amount, "merchant": merchant, "category": category}


DATA = [
    tx("2026-10-01", -10, "Netflix", "subscriptions"),
    tx("2026-10-10", 310, "Salary", "income"),
    tx("2026-10-15", -62, "Shop", "groceries"),
    tx("2026-10-31", -10, "Netflix", "subscriptions"),
]


def test_forecast_matches_hand_calculation():
    # span 31 days: variable spending 62 -> 2/day, income 310 -> 10/day, one Netflix payment (10)
    # 1000 - 2*30 + 10*30 - 10 = 1230
    assert forecast_balance(DATA, days=30, current_balance=1000)["expected_balance"] == 1230


def test_forecast_requires_current_balance():
    assert "error" in forecast_balance(DATA, days=30)


def test_validate_args_rejects_negative_days():
    assert validate_args("forecast_balance", {"days": -5}) is not None


def test_validate_args_rejects_bad_period_format():
    assert validate_args("analyze_expenses", {"period": "October"}) is not None


def test_validate_args_rejects_unknown_tool_and_extra_argument():
    assert validate_args("hack_bank", {}) is not None
    assert validate_args("find_subscriptions", {"foo": 1}) is not None


def test_validate_args_accepts_valid_arguments():
    assert validate_args("forecast_balance", {"days": 30, "current_balance": 1000}) is None


def test_execute_tool_returns_error_instead_of_crashing():
    assert "error" in execute_tool("forecast_balance", {"days": 1000}, DATA)


def test_execute_tool_runs_valid_tool():
    assert execute_tool("find_subscriptions", {}, DATA)["count"] == 1


def test_forecast_refuses_to_extrapolate_from_a_few_days():
    from datetime import date
    few = [{"date": date(2026, 12, 19), "amount": 300000.0, "merchant": "Salary", "category": "income"},
           {"date": date(2026, 12, 19), "amount": -3000.0, "merchant": "Taxi", "category": "transport"}]
    result = forecast_balance(few, 12, current_balance=500000)
    assert "Not enough history" in result["error"]
