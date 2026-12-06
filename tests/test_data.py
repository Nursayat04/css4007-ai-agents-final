import pytest

from amiyan.data import DataError, load_transactions


def test_loads_valid_csv(tmp_path):
    f = tmp_path / "t.csv"
    f.write_text("date,amount,merchant,category\n2026-10-01,-500,Shop,food\n", encoding="utf-8")
    rows = load_transactions(f)
    assert rows[0]["amount"] == -500 and rows[0]["merchant"] == "Shop"


def test_missing_file():
    with pytest.raises(DataError):
        load_transactions("nope.csv")


def test_missing_columns(tmp_path):
    f = tmp_path / "bad.csv"
    f.write_text("date,amount\n2026-10-01,-5\n", encoding="utf-8")
    with pytest.raises(DataError):
        load_transactions(f)


def test_bad_row(tmp_path):
    f = tmp_path / "bad.csv"
    f.write_text("date,amount,merchant,category\nnot-a-date,-5,Shop,food\n", encoding="utf-8")
    with pytest.raises(DataError):
        load_transactions(f)
