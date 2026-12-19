from fastapi.testclient import TestClient

from amiyan.data import DataError, load_transactions
from amiyan.store import TransactionStore
from amiyan.web import create_app
import pytest


def make(tmp_path, csv_text=None):
    csv = tmp_path / "data" / "transactions.csv"
    if csv_text is not None:
        csv.parent.mkdir()
        csv.write_text(csv_text, encoding="utf-8")
    app = create_app(csv_path=str(csv), planner_path=str(tmp_path / "data" / "finance.json"), log_path=None)
    return TestClient(app), csv


@pytest.mark.parametrize("text", ["date,amount,merchant,category\n", None])
def test_empty_app_works_everywhere(tmp_path, text):
    c, _ = make(tmp_path, text)
    over = c.get("/api/overview").json()
    assert over["summary"]["income"] == 0 and over["summary"]["expenses"] == 0
    assert over["summary"]["savings_rate_percent"] is None
    assert c.get("/api/transactions").json()["transactions"] == []
    plans = c.get("/api/plans").json()
    assert plans["goals"]["goals"] == [] and plans["debts"]["debts"] == []
    assert c.get("/api/subscriptions").json()["subscriptions"] == []
    assert c.get("/api/forecast?days=7&balance=100").status_code == 200


def test_first_record_creates_the_file_with_header(tmp_path):
    c, csv = make(tmp_path)
    r = c.post("/api/transactions", json={"date": "2026-12-19", "kind": "income", "amount": 100000,
                                          "merchant": "Salary", "category": "income"})
    assert r.status_code == 201
    assert csv.read_text(encoding="utf-8").splitlines()[0] == "date,amount,merchant,category"
    assert len(load_transactions(csv)) == 1


def test_header_only_file_gets_rows_appended_after_header(tmp_path):
    c, csv = make(tmp_path, "date,amount,merchant,category\n")
    c.post("/api/transactions", json={"date": "2026-12-19", "kind": "expense", "amount": 500,
                                      "merchant": "Cafe", "category": "food"})
    assert csv.read_text(encoding="utf-8").splitlines() == ["date,amount,merchant,category", "2026-12-19,-500,Cafe,food"]


def test_strict_loader_still_rejects_empty_file(tmp_path):
    f = tmp_path / "t.csv"
    f.write_text("date,amount,merchant,category\n", encoding="utf-8")
    with pytest.raises(DataError):
        load_transactions(f)
    assert load_transactions(f, allow_empty=True) == []
    assert TransactionStore(csv_path=f).all() == []
