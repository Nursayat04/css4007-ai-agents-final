"""Agent tests use a scripted fake LLM client, so they are fast and deterministic."""
import json
from datetime import date
from types import SimpleNamespace

import httpx
import openai

from amiyan.agent import run_agent


def tx(day, amount, merchant, category="other"):
    return {"date": date.fromisoformat(day), "amount": amount, "merchant": merchant, "category": category}


DATA = [
    tx("2026-10-01", -3490, "Netflix", "subscriptions"),
    tx("2026-10-31", -3490, "Netflix", "subscriptions"),
]


def tool_call_message(name, arguments, call_id="call_1"):
    call = SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=arguments))
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=None, tool_calls=[call]))])


def text_message(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text, tool_calls=None))])


class FakeClient:
    """Returns scripted responses in order and records what the agent sent."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def test_agent_calls_tool_and_answers_from_result():
    client = FakeClient(
        tool_call_message("find_subscriptions", "{}"),
        text_message("You have one subscription: Netflix."),
    )
    result = run_agent("What subscriptions do I have?", client, DATA)
    assert result.answer == "You have one subscription: Netflix."
    assert [e["tool"] for e in result.log] == ["find_subscriptions"]
    # the tool result must be sent back to the LLM
    tool_msg = client.requests[1]["messages"][-1]
    assert tool_msg["role"] == "tool"
    assert "Netflix" in tool_msg["content"]


def test_agent_answers_without_tool_when_not_needed():
    client = FakeClient(text_message("Hello! I can analyze your spending."))
    result = run_agent("Hi", client, DATA)
    assert result.log == []
    assert len(client.requests) == 1


def test_invalid_tool_arguments_are_rejected_and_reported_to_llm():
    client = FakeClient(
        tool_call_message("forecast_balance", json.dumps({"days": -5, "current_balance": 100})),
        text_message("Days must be positive."),
    )
    result = run_agent("Forecast for -5 days", client, DATA)
    assert "error" in result.log[0]["result"]
    assert "Invalid arguments" in client.requests[1]["messages"][-1]["content"]


def test_malformed_json_arguments_do_not_crash():
    client = FakeClient(tool_call_message("find_subscriptions", "{not json"), text_message("Sorry."))
    result = run_agent("subscriptions?", client, DATA)
    assert result.log[0]["result"] == {"error": "Invalid arguments: not valid JSON"}


def test_llm_api_failure_is_handled():
    error = openai.APIConnectionError(request=httpx.Request("POST", "https://api.openai.com"))
    client = FakeClient(error)
    result = run_agent("Hi", client, DATA)
    assert "unavailable" in result.answer


def test_step_limit_stops_endless_tool_calls():
    client = FakeClient(*[tool_call_message("find_subscriptions", "{}", f"c{i}") for i in range(10)])
    result = run_agent("loop", client, DATA, max_steps=3)
    assert "allowed number of steps" in result.answer
    assert len(result.log) == 3


def test_tool_calls_are_written_to_log_file(tmp_path):
    log_file = tmp_path / "logs" / "calls.jsonl"
    client = FakeClient(tool_call_message("find_subscriptions", "{}"), text_message("ok"))
    run_agent("subscriptions?", client, DATA, log_path=log_file)
    entry = json.loads(log_file.read_text(encoding="utf-8").splitlines()[0])
    assert entry["tool"] == "find_subscriptions"
    assert entry["result"]["count"] == 1
