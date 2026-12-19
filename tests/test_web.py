from datetime import date
from types import SimpleNamespace

from fastapi.testclient import TestClient

from amiyan.web import create_app

DATA = [
    {"date": date(2026, 10, 1), "amount": -3490.0, "merchant": "Netflix", "category": "subscriptions"},
    {"date": date(2026, 10, 31), "amount": -3490.0, "merchant": "Netflix", "category": "subscriptions"},
]


def tool_call(name, arguments="{}"):
    call = SimpleNamespace(id="c1", function=SimpleNamespace(name=name, arguments=arguments))
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=None, tool_calls=[call]))])


def text(answer):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=answer, tool_calls=None))])


class FakeClient:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: self.responses.pop(0)))


def make_client(*responses):
    return TestClient(create_app(client=FakeClient(*responses), transactions=DATA, log_path=None))


def test_index_page_is_served():
    response = make_client().get("/")
    assert response.status_code == 200
    assert "Amiyan AI" in response.text


def test_chat_returns_answer_and_used_tools():
    client = make_client(tool_call("find_subscriptions"), text("You have one subscription: Netflix."))
    response = client.post("/chat", json={"message": "What subscriptions do I have?"})
    assert response.status_code == 200
    assert response.json() == {"answer": "You have one subscription: Netflix.", "tools": ["find_subscriptions"]}


def test_chat_rejects_empty_message():
    assert make_client().post("/chat", json={"message": ""}).status_code == 422


def test_chat_rejects_too_long_message():
    assert make_client().post("/chat", json={"message": "x" * 1001}).status_code == 422
