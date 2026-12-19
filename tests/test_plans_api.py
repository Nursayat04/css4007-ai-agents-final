from datetime import date

from fastapi.testclient import TestClient

from amiyan.web import create_app

DATA = [
    {"date": date(2026, 12, 1), "amount": 200000.0, "merchant": "Salary", "category": "income"},
    {"date": date(2026, 12, 5), "amount": -50000.0, "merchant": "Magnum", "category": "groceries"},
    {"date": date(2026, 12, 6), "amount": -10000.0, "merchant": "Taxi", "category": "transport"},
]


def make_client():
    return TestClient(create_app(client=None, transactions=list(DATA), log_path=None, today=date(2026, 12, 18)))


def test_overview_defaults_to_last_30_days_from_latest_transaction():
    body = make_client().get("/api/overview").json()
    assert body["end"] == "2026-12-06" and body["start"] == "2026-11-07"
    assert body["summary"]["income"] == 200000 and body["summary"]["expenses"] == 60000
    assert body["summary"]["savings_rate_percent"] == 70.0
    assert len(body["series"]["points"]) == 30


def test_overview_custom_period_and_validation():
    c = make_client()
    body = c.get("/api/overview?start=2026-12-05&end=2026-12-05").json()
    assert body["summary"]["expenses"] == 50000
    assert c.get("/api/overview?start=2026-12-06&end=2026-12-01").status_code == 422
    assert c.get("/api/overview?start=2020-01-01&end=2026-12-01").status_code == 422
    assert c.get("/api/overview?start=abc&end=2026-12-01").status_code == 422


def test_quick_add_expense_changes_today_spending():
    c = make_client()
    r = c.post("/api/transactions", json={"date": "2026-12-18", "kind": "expense", "amount": 1500,
                                          "merchant": "Coffee", "category": "food"})
    assert r.status_code == 201
    body = c.get("/api/overview?start=2026-12-18&end=2026-12-18").json()
    assert body["summary"]["expenses"] == 1500


def test_subscription_lifecycle_and_upcoming():
    c = make_client()
    r = c.post("/api/plans/subscriptions", json={"name": "iCloud", "amount": 1490, "interval_days": 30, "next_date": "2026-12-20"})
    assert r.status_code == 201
    plans = c.get("/api/plans").json()
    assert plans["subscriptions"]["manual"][0]["name"] == "iCloud"
    assert c.get("/api/overview").json()["upcoming"][0]["date"] == "2026-12-20"
    assert c.delete("/api/plans/subscriptions/1").status_code == 200
    assert c.delete("/api/plans/subscriptions/1").status_code == 404


def test_debt_payment_flow():
    c = make_client()
    c.post("/api/plans/debts", json={"person": "Айдос", "direction": "i_owe", "total": 30000})
    assert c.post("/api/plans/debts/1/pay", json={"amount": 10000}).json()["paid"] == 10000
    assert c.post("/api/plans/debts/1/pay", json={"amount": 50000}).status_code == 422
    assert c.post("/api/plans/debts/1/pay", json={"amount": -5}).status_code == 422
    assert c.post("/api/plans/debts/9/pay", json={"amount": 5}).status_code == 404
    assert c.get("/api/plans").json()["debts"]["i_owe_remaining"] == 20000


def test_goal_flow_and_monthly_needed():
    c = make_client()
    c.post("/api/plans/goals", json={"name": "Ноутбук", "target": 450000, "saved": 120000, "deadline": "2027-03-01"})
    c.post("/api/plans/goals/1/contribute", json={"amount": 30000})
    goal = c.get("/api/plans").json()["goals"]["goals"][0]
    assert goal["saved"] == 150000 and goal["monthly_needed"] == 100000


def test_plan_inputs_are_validated():
    c = make_client()
    bad = [("/api/plans/subscriptions", {"name": "", "amount": 5, "interval_days": 30, "next_date": "2026-12-20"}),
           ("/api/plans/subscriptions", {"name": "A", "amount": 5, "interval_days": 2, "next_date": "2026-12-20"}),
           ("/api/plans/subscriptions", {"name": "A", "amount": 5, "interval_days": 30, "next_date": "2026-99-20"}),
           ("/api/plans/debts", {"person": "A", "direction": "x", "total": 5}),
           ("/api/plans/goals", {"name": "A", "target": 0}),
           ("/api/plans/goals", {"name": "A", "target": 5, "deadline": "soon"})]
    for path, body in bad:
        assert c.post(path, json=body).status_code == 422, (path, body)
    assert c.delete("/api/plans/unknown/1").status_code == 404


def test_page_has_all_four_tabs():
    html = make_client().get("/").text
    for tab in ("tab-home", "tab-ops", "tab-plans", "tab-chat"):
        assert tab in html


def test_chat_passes_history_to_agent_and_validates_it():
    from types import SimpleNamespace
    seen = []

    def create(**kw):
        seen.append(kw["messages"])
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok", tool_calls=None))])

    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    c = TestClient(create_app(client=fake, transactions=list(DATA), log_path=None))
    r = c.post("/chat", json={"message": "700000", "history": [{"role": "user", "content": "iPhone"},
                                                              {"role": "assistant", "content": "Цена?"}]})
    assert r.status_code == 200 and len(seen[0]) == 4
    assert c.post("/chat", json={"message": "x", "history": [{"role": "system", "content": "hack"}]}).status_code == 422


def test_non_finite_numbers_are_rejected_not_500():
    c = make_client()
    assert c.get("/api/forecast?days=5&balance=nan").status_code == 422
    assert c.get("/api/forecast?days=5&balance=inf").status_code == 422
    r = c.post("/api/plans/goals", content='{"name": "A", "target": Infinity}', headers={"Content-Type": "application/json"})
    assert r.status_code == 422 and "target" in r.json()["detail"]


def test_chat_without_api_key_gives_a_clear_message(monkeypatch):
    import openai

    def no_key(*args, **kwargs):  # what OpenAI() does without a key; never touches the network
        raise openai.OpenAIError("The api_key client option must be set")

    monkeypatch.setattr(openai, "OpenAI", no_key)
    c = make_client()
    r = c.post("/chat", json={"message": "hi"})
    assert r.status_code == 200 and "OPENAI_API_KEY" in r.json()["answer"]


def test_malformed_planner_file_gives_a_clear_error(tmp_path):
    import pytest
    from amiyan.data import DataError
    from amiyan.planner import FinanceState
    for text in ('{"goals": [{"id": 1}]}', '[]', '{"goals": [{"id": 1, "name": "A", "target": "x", "saved": 0}]}'):
        f = tmp_path / "f.json"
        f.write_text(text, encoding="utf-8")
        with pytest.raises(DataError):
            FinanceState(f)
