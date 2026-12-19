from datetime import date

import pytest

from amiyan.data import DataError
from amiyan.planner import FinanceState, NotFoundError


def test_add_and_snapshot_each_kind():
    st = FinanceState()
    sub = st.add_subscription("Netflix", 3490, 30, "2026-12-20")
    debt = st.add_debt("Айдос", "i_owe", 30000, "2026-12-30")
    goal = st.add_goal("Ноутбук", 450000, "2027-03-01", saved=100000)
    snap = st.snapshot()
    assert sub["id"] == debt["id"] == goal["id"] == 1
    assert snap["subscriptions"][0]["name"] == "Netflix"
    assert snap["debts"][0]["paid"] == 0
    assert snap["goals"][0]["saved"] == 100000


def test_snapshot_is_a_copy():
    st = FinanceState()
    st.add_goal("A", 100)
    st.snapshot()["goals"].clear()
    assert len(st.snapshot()["goals"]) == 1


@pytest.mark.parametrize("amount", [0, -1, float("nan"), float("inf"), 2e9, True, "5"])
def test_amount_validation(amount):
    with pytest.raises(DataError):
        FinanceState().add_goal("A", amount)


def test_text_date_and_interval_validation():
    st = FinanceState()
    for bad in [lambda: st.add_subscription("", 10, 30, "2026-12-20"),
                lambda: st.add_subscription("x" * 61, 10, 30, "2026-12-20"),
                lambda: st.add_subscription("A", 10, 3, "2026-12-20"),
                lambda: st.add_subscription("A", 10, 30, "20-12-2026"),
                lambda: st.add_subscription("A", 10, 30, None),
                lambda: st.add_debt("A", "gift", 10),
                lambda: st.add_debt("A", "i_owe", 10, "2026-99-99"),
                lambda: st.add_goal("A", 10, "1999-01-01")]:
        with pytest.raises(DataError):
            bad()
    assert st.snapshot() == {"subscriptions": [], "debts": [], "goals": []}


def test_pay_debt_and_overpayment_rejected():
    st = FinanceState()
    d = st.add_debt("A", "i_owe", 1000)
    assert st.pay_debt(d["id"], 400)["paid"] == 400
    with pytest.raises(DataError):
        st.pay_debt(d["id"], 700)
    assert st.pay_debt(d["id"], 600)["paid"] == 1000


def test_contribute_goal_is_capped_at_target():
    st = FinanceState()
    g = st.add_goal("A", 1000, saved=900)
    assert st.contribute_goal(g["id"], 500)["saved"] == 1000


def test_delete_and_not_found():
    st = FinanceState()
    g = st.add_goal("A", 100)
    st.delete("goals", g["id"])
    assert st.snapshot()["goals"] == []
    with pytest.raises(NotFoundError):
        st.delete("goals", g["id"])
    with pytest.raises(NotFoundError):
        st.delete("nonsense", 1)
    with pytest.raises(NotFoundError):
        st.pay_debt(99, 5)


def test_ids_are_not_reused_after_delete_of_older_item():
    st = FinanceState()
    a, b = st.add_goal("A", 1), st.add_goal("B", 1)
    st.delete("goals", a["id"])
    assert st.add_goal("C", 1)["id"] == b["id"] + 1


def test_persistence_roundtrip(tmp_path):
    path = tmp_path / "sub" / "finance.json"
    st = FinanceState(path)
    st.add_goal("Ноутбук", 450000)
    st.add_debt("A", "owed_to_me", 5)
    again = FinanceState(path)
    assert again.snapshot() == st.snapshot()
    assert not list(path.parent.glob("*.tmp"))


def test_corrupt_file_raises_data_error(tmp_path):
    path = tmp_path / "f.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(DataError):
        FinanceState(path)


def test_upcoming_rolls_dates_forward_and_filters():
    st = FinanceState()
    st.add_subscription("Old", 100, 30, "2026-11-01")     # rolls to 2026-12-01 -> 12-31
    st.add_subscription("Soon", 200, 30, "2026-12-20")
    st.add_subscription("Far", 300, 30, "2027-02-01")
    result = st.upcoming(date(2026, 12, 18), days=14)
    assert [(u["name"], u["date"]) for u in result] == [("Soon", "2026-12-20"), ("Old", "2026-12-31")]
