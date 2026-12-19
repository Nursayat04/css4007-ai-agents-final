from datetime import date

import pytest

from amiyan.data import DataError, load_transactions
from amiyan.store import TransactionStore


def make_store(tmp_path, with_csv=True):
    path = tmp_path / "t.csv"
    path.write_text("date,amount,merchant,category\n2026-10-01,-500,Shop,food\n", encoding="utf-8")
    return TransactionStore(csv_path=path), path


def test_add_expense_is_stored_with_negative_amount_and_saved_to_csv(tmp_path):
    store, path = make_store(tmp_path)
    store.add("2026-10-05", "expense", 1200, "Magnum", "groceries")
    assert store.all()[-1]["amount"] == -1200
    rows = load_transactions(path)          # the file can be read back by the normal loader
    assert rows[-1] == {"date": date(2026, 10, 5), "amount": -1200.0, "merchant": "Magnum", "category": "groceries"}


def test_add_income_has_positive_amount(tmp_path):
    store, _ = make_store(tmp_path)
    assert store.add("2026-10-25", "income", 250000, "Salary", "income")["amount"] == 250000


def test_csv_without_trailing_newline_is_handled(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("date,amount,merchant,category\n2026-10-01,-500,Shop,food", encoding="utf-8")  # no final newline
    TransactionStore(csv_path=path).add("2026-10-02", "expense", 100, "Cafe", "food")
    assert len(load_transactions(path)) == 2


@pytest.mark.parametrize("args", [
    ("not-a-date", "expense", 100, "Shop", "food"),
    ("2026-10-05", "gift", 100, "Shop", "food"),
    ("2026-10-05", "expense", 0, "Shop", "food"),
    ("2026-10-05", "expense", -5, "Shop", "food"),
    ("2026-10-05", "expense", float("nan"), "Shop", "food"),
    ("2026-10-05", "expense", 5_000_000_000, "Shop", "food"),
    ("2026-10-05", "expense", 100, "", "food"),
    ("2026-10-05", "expense", 100, "x" * 61, "food"),
    ("2026-10-05", "expense", 100, "=HYPERLINK(1)", "food"),
    ("2026-10-05", "expense", 100, "Shop", ""),
    ("2026-10-05", "expense", 100, "Sh\nop", "food"),
])
def test_invalid_input_is_rejected_and_nothing_is_saved(tmp_path, args):
    store, path = make_store(tmp_path)
    before = path.read_text(encoding="utf-8")
    with pytest.raises(DataError):
        store.add(*args)
    assert path.read_text(encoding="utf-8") == before and len(store.all()) == 1


def test_comma_in_merchant_is_saved_safely(tmp_path):
    store, path = make_store(tmp_path)
    store.add("2026-10-06", "expense", 300, "Cafe, Almaty", "food")
    assert load_transactions(path)[-1]["merchant"] == "Cafe, Almaty"
