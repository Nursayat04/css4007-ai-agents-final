from datetime import date

from amiyan.planner import FinanceState
from amiyan.tools import (execute_tool, get_debts, get_goals, list_subscriptions,
                          spending_series, summarize_period, validate_args)


def tx(day, amount, merchant="M", category="other"):
    return {"date": date.fromisoformat(day), "amount": amount, "merchant": merchant, "category": category}


DATA = [
    tx("2026-12-01", 200000, "Salary", "income"),
    tx("2026-12-02", -30000, "Magnum", "groceries"),
    tx("2026-12-03", -10000, "Taxi", "transport"),
    tx("2026-12-10", -20000, "Magnum", "groceries"),
    tx("2027-01-05", -999, "Later", "other"),
]


def test_summarize_period_totals():
    r = summarize_period(DATA, "2026-12-01", "2026-12-10")
    assert r["income"] == 200000 and r["expenses"] == 60000 and r["net"] == 140000
    assert r["savings_rate_percent"] == 70.0
    assert r["by_category"] == {"groceries": 50000, "transport": 10000}
    assert r["top_merchants"][0] == {"merchant": "Magnum", "spent": 50000}
    assert r["average_daily_spending"] == 6000


def test_summarize_period_edges():
    assert summarize_period(DATA, "2026-12-11", "2026-12-20")["note"]
    no_income = summarize_period(DATA, "2026-12-02", "2026-12-03")
    assert no_income["savings_rate_percent"] is None
    assert "error" in summarize_period(DATA, "2026-12-10", "2026-12-01")
    assert "error" in summarize_period(DATA, "2020-01-01", "2026-12-01")
    assert "error" in summarize_period(DATA, "nope", "2026-12-01")


def test_period_boundaries_are_inclusive():
    assert summarize_period(DATA, "2026-12-10", "2026-12-10")["expenses"] == 20000


def test_series_daily_and_weekly():
    daily = spending_series(DATA, date(2026, 12, 1), date(2026, 12, 10))
    assert daily["unit"] == "day" and len(daily["points"]) == 10
    assert daily["points"][1]["spent"] == 30000
    weekly = spending_series(DATA, date(2026, 8, 1), date(2026, 12, 31))
    assert weekly["unit"] == "week"
    assert round(sum(p["spent"] for p in weekly["points"]), 2) == 60000


def make_state():
    st = FinanceState()
    st.add_subscription("iCloud", 1500, 30, "2026-12-20")
    st.add_debt("Айдос", "i_owe", 30000)
    st.add_debt("Марат", "owed_to_me", 15000)
    st.pay_debt(1, 10000)
    st.add_goal("Ноутбук", 450000, "2027-03-01", saved=120000)
    st.add_goal("Готово", 100, saved=100)
    return st


def test_list_subscriptions_includes_manual_and_detected():
    data = [tx("2026-09-01", -3490, "Netflix"), tx("2026-10-01", -3490, "Netflix"), tx("2026-10-31", -3490, "Netflix")]
    r = list_subscriptions(data, make_state())
    assert r["manual"][0]["approx_monthly_cost"] == 1500
    assert [s["merchant"] for s in r["detected"]] == ["Netflix"]


def test_get_debts_remaining():
    r = get_debts([], make_state())
    assert r["i_owe_remaining"] == 20000 and r["owed_to_me_remaining"] == 15000


def test_get_goals_monthly_needed_and_done():
    r = get_goals([], make_state(), today=date(2026, 12, 18))
    laptop, done = r["goals"]
    assert laptop["remaining"] == 330000 and laptop["percent"] == 26.7
    assert laptop["months_left"] == 3 and laptop["monthly_needed"] == 110000
    assert done["done"] is True and "monthly_needed" not in done


def test_get_goals_overdue():
    st = FinanceState()
    st.add_goal("A", 100, "2026-01-01")
    assert get_goals([], st, today=date(2026, 12, 18))["goals"][0]["overdue"] is True


def test_execute_tool_with_state_and_without():
    assert execute_tool("get_debts", {}, [], make_state())["i_owe_remaining"] == 20000
    assert "error" in execute_tool("get_debts", {}, [], None)
    assert "error" in execute_tool("summarize_period", {"start": "2026-12-01"}, DATA)
    assert "error" in execute_tool("get_goals", {"x": 1}, DATA, make_state())
    assert execute_tool("summarize_period", {"start": "2026-12-01", "end": "2026-12-31"}, DATA)["income"] == 200000


def test_validate_args_for_new_tools():
    assert validate_args("summarize_period", {"start": "2026-12-01", "end": "2026-12-31"}) is None
    assert validate_args("summarize_period", {"start": "12/01/2026", "end": "2026-12-31"})
    assert validate_args("get_goals", {}) is None


def test_evaluate_purchase_months_to_save():
    from amiyan.tools import evaluate_purchase
    data = [tx("2026-09-04", 300000, "Salary", "income"), tx("2026-11-01", 300000, "Salary", "income"),
            tx("2026-12-01", 300000, "Salary", "income"), tx("2026-12-02", -540000, "Life", "other")]
    r = evaluate_purchase(data, make_state(), 720000)
    assert r["avg_monthly_savings"] == 120000 and r["months_to_save"] == 6.0
    assert r["i_owe_remaining"] == 20000


def test_evaluate_purchase_when_nothing_to_save_and_validation():
    from amiyan.tools import evaluate_purchase
    data = [tx("2026-12-01", 1000, "Salary", "income"), tx("2026-12-02", -5000, "Life", "other")]
    r = evaluate_purchase(data, make_state(), 100)
    assert r["months_to_save"] is None and "warning" in r
    assert "error" in evaluate_purchase([], make_state(), 100)
    assert "error" in execute_tool("evaluate_purchase", {"price": 0}, data, make_state())
    assert execute_tool("evaluate_purchase", {"price": 500}, data, make_state())["price"] == 500


def test_evaluate_purchase_with_short_history_does_not_divide_by_three():
    from amiyan.tools import evaluate_purchase
    data = [tx("2026-12-19", 300000, "Salary", "income"), tx("2026-12-19", -3000, "Taxi", "transport")]
    r = evaluate_purchase(data, FinanceState(), 700000)
    assert r["avg_monthly_income"] == 300000 and r["avg_monthly_savings"] == 297000
    assert r["months_of_history_used"] == 1.0 and r["months_to_save"] == 2.4
