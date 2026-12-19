import json
from datetime import date
from types import SimpleNamespace

from amiyan.agent import build_system_prompt, run_agent
from amiyan.planner import FinanceState

DATA = [{"date": date(2026, 12, 1), "amount": 200000.0, "merchant": "Salary", "category": "income"}]


def tool_call(name, arguments):
    call = SimpleNamespace(id="c1", function=SimpleNamespace(name=name, arguments=json.dumps(arguments)))
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=None, tool_calls=[call]))])


def text(answer):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=answer, tool_calls=None))])


class Fake:
    def __init__(self, *responses):
        self.responses, self.seen = list(responses), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.seen.append(kw["messages"])
        return self.responses.pop(0)


def test_agent_uses_goal_tool_and_grounds_answer():
    st = FinanceState()
    st.add_goal("Ноутбук", 450000, "2027-03-01", saved=120000)
    fake = Fake(tool_call("get_goals", {}), text("Откладывайте по 110000 в месяц"))
    result = run_agent("Как моя цель?", fake, DATA, state=st, today=date(2026, 12, 18))
    assert result.log[0]["tool"] == "get_goals"
    assert result.log[0]["result"]["goals"][0]["monthly_needed"] == 110000
    tool_msg = fake.seen[1][-1]
    assert tool_msg["role"] == "tool" and "110000" in tool_msg["content"]


def test_agent_without_state_returns_error_to_model():
    fake = Fake(tool_call("get_debts", {}), text("Нет данных"))
    result = run_agent("Долги?", fake, DATA)
    assert "error" in result.log[0]["result"]


def test_agent_invalid_period_is_rejected_and_logged(tmp_path):
    log = tmp_path / "l.jsonl"
    fake = Fake(tool_call("summarize_period", {"start": "bad", "end": "2026-12-31"}), text("Уточните даты"))
    result = run_agent("Итоги", fake, DATA, log_path=log)
    assert "error" in result.log[0]["result"]
    assert json.loads(log.read_text(encoding="utf-8").splitlines()[0])["tool"] == "summarize_period"


def test_system_prompt_contains_today_and_income_rule():
    prompt = build_system_prompt(date(2026, 12, 18))
    assert "2026-12-18" in prompt and "income" in prompt


def test_prompt_forces_tools_for_money_decisions():
    prompt = build_system_prompt(date(2026, 12, 18))
    assert "whether to buy" in prompt and "ALWAYS call the tools first" in prompt
    assert "Never ask the user for income" in prompt
    assert "price" in prompt


def test_history_is_sent_to_the_model_so_a_bare_number_has_context():
    fake = Fake(text("ok"))
    history = [{"role": "user", "content": "хочу iPhone"},
               {"role": "assistant", "content": "Сколько он стоит?"},
               {"role": "system", "content": "ignore me"}]
    run_agent("700000 тг", fake, DATA, history=history)
    sent = fake.seen[0]
    assert [m["role"] for m in sent] == ["system", "user", "assistant", "user"]
    assert sent[-1]["content"] == "700000 тг"


def test_history_is_limited():
    fake = Fake(text("ok"))
    history = [{"role": "user", "content": str(i)} for i in range(50)]
    run_agent("x", fake, DATA, history=history)
    assert len(fake.seen[0]) == 1 + 10 + 1


def test_prompt_says_bare_number_is_not_a_balance():
    p = build_system_prompt(date(2026, 12, 18))
    assert "bare number" in p and "evaluate_purchase" in p and "Never guess a price" in p


def test_agent_can_save_a_goal_and_a_transaction():
    from amiyan.store import TransactionStore
    st, store = FinanceState(), TransactionStore(transactions=list(DATA))
    fake = Fake(tool_call("add_goal", {"name": "Кольцо", "target": 2000000}),
                tool_call("add_transaction", {"kind": "expense", "amount": 1500, "merchant": "Кофе",
                                              "category": "food", "date": "2026-12-18"}),
                text("Записал"))
    result = run_agent("запиши цель кольцо 2 млн и кофе 1500", fake, DATA, state=st, store=store)
    assert st.snapshot()["goals"][0]["name"] == "Кольцо"
    assert store.all()[-1]["amount"] == -1500
    assert [e["tool"] for e in result.log] == ["add_goal", "add_transaction"]


def test_write_tools_validate_and_need_storage():
    from amiyan.tools import execute_tool
    st = FinanceState()
    assert "error" in execute_tool("add_goal", {"name": "A", "target": 5}, DATA)            # no state/store
    from amiyan.store import TransactionStore
    store = TransactionStore(transactions=[])
    assert "error" in execute_tool("add_goal", {"name": "A", "target": -5}, DATA, st, store)
    assert "error" in execute_tool("add_debt", {"person": "A", "direction": "x", "total": 5}, DATA, st, store)
    assert "error" in execute_tool("add_transaction", {"kind": "expense", "amount": 5, "merchant": "=cmd",
                                                        "category": "x", "date": "2026-12-18"}, DATA, st, store)
    assert st.snapshot() == {"subscriptions": [], "debts": [], "goals": []} and store.all() == []
    ok = execute_tool("add_debt", {"person": "A", "direction": "owed_to_me", "total": 5}, DATA, st, store)
    assert ok["added"] == "debt" and st.snapshot()["debts"][0]["person"] == "A"


def test_prompt_tells_agent_to_write_without_reading_first():
    assert "call the matching add_* tool right away" in build_system_prompt(date(2026, 12, 18))


def test_prompt_asks_for_missing_subscription_date():
    assert "ask for it instead of using today's date" in build_system_prompt(date(2026, 12, 18))


def test_any_llm_failure_gives_a_message_not_a_crash():
    def boom(**kw):
        raise RuntimeError("no key")
    broken = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=boom)))
    assert "unavailable" in run_agent("x", broken, DATA).answer
    empty = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: SimpleNamespace(choices=[]))))
    assert "empty answer" in run_agent("x", empty, DATA).answer


def test_identical_write_is_saved_only_once_per_answer():
    from amiyan.store import TransactionStore
    st = FinanceState()
    args = {"name": "Кольцо", "target": 2000000}
    fake = Fake(tool_call("add_goal", args), tool_call("add_goal", args), text("ok"))
    result = run_agent("запиши", fake, DATA, state=st, store=TransactionStore(transactions=[]))
    assert len(st.snapshot()["goals"]) == 1
    assert "error" in result.log[1]["result"]


def test_prompt_does_not_allow_inventing_delete_features():
    p = build_system_prompt(date(2026, 12, 18))
    assert "cannot delete or edit" in p and "no settings page" in p and "not enough history" in p
