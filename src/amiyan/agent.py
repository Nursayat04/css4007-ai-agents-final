"""The agent loop: user request -> LLM -> tool call -> tool result -> LLM -> answer."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import openai

from .tools import TOOL_SCHEMAS, execute_tool

SYSTEM_PROMPT = """You are Amiyan AI, a personal finance assistant.
You help the user understand their spending, find subscriptions and forecast their balance.

Rules:
- For any question about the user's numbers, call the appropriate tool. Never calculate or guess numbers yourself.
- Base your answer only on tool results. If a tool returns an error or no data, say so honestly.
- If a required value is missing (for example the current balance), ask the user for it.
- You may find subscriptions, but never decide that one is unnecessary: ask the user whether they still use it.
- If the request does not need the user's data (greetings, general questions), answer directly without tools.
- Amounts are in tenge (KZT). Answer in the language of the user."""


@dataclass
class AgentResult:
    answer: str
    log: list = field(default_factory=list)


def _write_log(log_path: str | Path | None, entry: dict) -> None:
    if log_path is None:
        return
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")


def run_agent(
    user_message: str,
    client,
    transactions: list[dict],
    model: str = "gpt-4o-mini",
    max_steps: int = 5,
    log_path: str | Path | None = None,
) -> AgentResult:
    """Run one request through the tool-calling loop."""
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]
    log: list[dict] = []

    for _ in range(max_steps):
        try:
            response = client.chat.completions.create(
                model=model, messages=messages, tools=TOOL_SCHEMAS
            )
        except openai.OpenAIError as exc:
            return AgentResult(f"The language model is unavailable right now ({type(exc).__name__}). "
                               "Please try again later.", log)

        message = response.choices[0].message
        if not message.tool_calls:
            return AgentResult(message.content or "", log)

        messages.append(
            {
                "role": "assistant",
                "content": message.content,
                "tool_calls": [
                    {"id": c.id, "type": "function",
                     "function": {"name": c.function.name, "arguments": c.function.arguments}}
                    for c in message.tool_calls
                ],
            }
        )

        for call in message.tool_calls:
            try:
                args = json.loads(call.function.arguments or "{}")
                result = execute_tool(call.function.name, args, transactions)
            except json.JSONDecodeError:
                args = call.function.arguments
                result = {"error": "Invalid arguments: not valid JSON"}

            entry = {
                "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "tool": call.function.name,
                "arguments": args,
                "result": result,
            }
            log.append(entry)
            _write_log(log_path, entry)
            messages.append(
                {"role": "tool", "tool_call_id": call.id,
                 "content": json.dumps(result, ensure_ascii=False, default=str)}
            )

    return AgentResult("I could not finish this request within the allowed number of steps.", log)
