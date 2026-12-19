from datetime import date

from fastapi.testclient import TestClient

from amiyan.web import create_app


def tx(day, amount, merchant, category="other"):
    return {"date": date.fromisoformat(day), "amount": amount, "merchant": merchant, "category": category}


DATA = [
    tx("2026-09-01", -10, "Netflix", "subscriptions"),
    tx("2026-10-01", -10, "Netflix", "subscriptions"),
    tx("2026-10-10", 310, "Salary", "income"),
    tx("2026-10-15", -62, "Shop", "groceries"),
    tx("2026-10-31", -10, "Netflix", "subscriptions"),
]


def make_client():
    return TestClient(create_app(client=None, transactions=list(DATA), log_path=None))


def test_subscriptions_endpoint():
    body = make_client().get("/api/subscriptions").json()
    assert [s["merchant"] for s in body["subscriptions"]] == ["Netflix"]


def test_forecast_endpoint_uses_tool_and_validates_arguments():
    client = make_client()
    ok = client.get("/api/forecast?days=30&balance=1000").json()
    assert "expected_balance" in ok
    bad = client.get("/api/forecast?days=500&balance=1000").json()
    assert "error" in bad                       # rejected by validate_args, no crash
    assert client.get("/api/forecast?days=abc&balance=1").status_code == 422


def test_add_transaction_then_it_appears_in_list_and_overview():
    client = make_client()
    created = client.post("/api/transactions", json={
        "date": "2026-10-20", "kind": "expense", "amount": 500, "merchant": "Cafe", "category": "food"})
    assert created.status_code == 201 and created.json()["amount"] == -500
    assert client.get("/api/transactions").json()["transactions"][0]["merchant"] in {"Cafe", "Netflix"}
    over = client.get("/api/overview?start=2026-10-01&end=2026-10-31").json()
    assert over["summary"]["expenses"] == 582


def test_add_transaction_rejects_bad_input():
    client = make_client()
    base = {"date": "2026-10-20", "kind": "expense", "amount": 500, "merchant": "Cafe", "category": "food"}
    for change in ({"amount": -5}, {"amount": 0}, {"kind": "gift"}, {"merchant": ""}, {"date": "20-10-2026"},
                   {"merchant": "=SUM(A1)"}, {"date": "2026-13-45"}):
        assert client.post("/api/transactions", json={**base, **change}).status_code == 422, change
    assert len(client.get("/api/transactions?limit=200").json()["transactions"]) == len(DATA)


def test_transaction_list_is_sorted_newest_first_and_limited():
    items = make_client().get("/api/transactions?limit=2").json()["transactions"]
    assert [t["date"] for t in items] == ["2026-10-31", "2026-10-15"]
