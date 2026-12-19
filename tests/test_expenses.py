from datetime import date

from amiyan.data import load_transactions
from amiyan.tools import analyze_expenses


def tx(day, amount, merchant, category="other"):
    return {"date": date.fromisoformat(day), "amount": amount, "merchant": merchant, "category": category}


DATA = [
    tx("2026-10-01", -10, "Netflix", "subscriptions"),
    tx("2026-10-10", 310, "Salary", "income"),
    tx("2026-10-15", -62, "Shop", "groceries"),
    tx("2026-10-20", -8, "Shop", "groceries"),
    tx("2026-11-05", -100, "Shop", "groceries"),
]


def test_totals_by_category():
    result = analyze_expenses(DATA, "2026-10")
    assert result["total_spent"] == 80
    assert result["by_category"] == {"groceries": 70, "subscriptions": 10}


def test_income_is_not_counted_as_expense():
    result = analyze_expenses(DATA, "2026-10")
    assert "income" not in result["by_category"]


def test_top_merchants_sorted_by_spending():
    result = analyze_expenses(DATA, "2026-10")
    assert result["top_merchants"][0] == {"merchant": "Shop", "spent": 70}


def test_category_filter():
    result = analyze_expenses(DATA, "2026-10", category="Groceries")
    assert result["total_spent"] == 70
    assert list(result["by_category"]) == ["groceries"]


def test_period_without_data_returns_error():
    assert "error" in analyze_expenses(DATA, "2020-03")


def test_invalid_period_format_returns_error():
    assert "error" in analyze_expenses(DATA, "October")


def test_sample_dataset_october_has_expected_categories():
    data = load_transactions("data/sample_transactions.csv")
    result = analyze_expenses(data, "2026-10")
    assert result["total_spent"] > 0
    assert "groceries" in result["by_category"]
