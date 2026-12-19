from datetime import date

from amiyan.data import load_transactions
from amiyan.tools import find_subscriptions


def tx(day, amount, merchant, category="other"):
    return {"date": date.fromisoformat(day), "amount": amount, "merchant": merchant, "category": category}


def test_detects_monthly_subscription():
    data = [tx("2026-09-05", -3490, "Netflix"), tx("2026-10-05", -3490, "Netflix"), tx("2026-11-04", -3490, "Netflix")]
    result = find_subscriptions(data)
    assert result["count"] == 1
    sub = result["subscriptions"][0]
    assert sub["merchant"] == "Netflix"
    assert sub["amount"] == 3490
    assert sub["interval_days"] == 30


def test_ignores_irregular_purchases():
    data = [tx("2026-10-02", -50, "Shop"), tx("2026-10-09", -50, "Shop"), tx("2026-10-30", -50, "Shop")]
    assert find_subscriptions(data)["count"] == 0


def test_ignores_single_payment():
    assert find_subscriptions([tx("2026-10-02", -50, "Shop")])["count"] == 0


def test_ignores_income():
    data = [tx("2026-09-25", 250000, "Salary"), tx("2026-10-25", 250000, "Salary")]
    assert find_subscriptions(data)["count"] == 0


def test_different_amounts_are_not_a_subscription():
    data = [tx("2026-09-05", -1000, "Cafe"), tx("2026-10-05", -5000, "Cafe")]
    assert find_subscriptions(data)["count"] == 0


def test_sample_dataset_finds_expected_subscriptions():
    data = load_transactions("data/sample_transactions.csv")
    names = {s["merchant"] for s in find_subscriptions(data)["subscriptions"]}
    assert {"Netflix", "Spotify"} <= names
    assert "Magnum" not in names
