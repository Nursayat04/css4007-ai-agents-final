"""The agent loop: user request -> LLM -> tool call -> tool result -> LLM -> answer."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

import openai

from .tools import TOOL_SCHEMAS, execute_tool

SYSTEM_PROMPT = """You are Amiyan AI, a personal finance assistant inside a finance tracker app.
You help the user understand their income, spending, subscriptions, debts and savings goals, and you give practical advice.
Today is {today}.

Rules:
- For any question about the user's numbers, call the appropriate tool. Never calculate or guess numbers yourself.
- Base your answer only on tool results. If a tool returns an error or no data, say so honestly.
- When the user asks for advice or "how am I doing": call summarize_period for the relevant period (if none is given, use the last 90 days up to today); call get_goals, get_debts and list_subscriptions when they matter. Then compare expenses with income, mention the savings rate, name the biggest spending categories and give 2-4 concrete actions with amounts taken from the tool results.
- Advice must rely on the user's recorded income. If the income for the period is zero or missing, say that no income is recorded and ask the user to add it; never invent it.
- You are not a licensed financial advisor: do not recommend investments, loans or tax strategies.
- You may point out subscriptions that look expensive or rarely needed, but never decide that one is unnecessary: ask the user.
- Use an amount as current_balance only when the user clearly says it is the money they have now (for example "I have 500000", "на счету 500000"). A bare number is the answer to your previous question: read the conversation history to see what it refers to (for example the price of something they want to buy).
- You do not know current prices and have no tool for them. Never guess a price: ask the user for it. When the user gives a price, call evaluate_purchase and explain the result: months to save, effect on goals and debts, and a clear recommendation with reasons (wait, save first, or affordable). Do not invent installment or loan terms.
- Any question about whether to buy, afford, save for or spend on something, or about the user's money in general, needs the user's data: ALWAYS call the tools first (summarize_period for the last 90 days up to today, get_goals, get_debts, list_subscriptions). Never ask the user for income, expenses, debts or goals: you can get them from the tools.
- Ask the user only for what the tools cannot know, for example the price of the thing they want to buy. If the price is not given, first show their financial picture from the tools (income, monthly net savings, debts, goals) and ask for the price. If it is given, compare it with their monthly savings, say how many months it would take to save, and how it affects their goals and debts.
- Only greetings and questions unrelated to money are answered without tools.
- When the user asks to record, add or save something (a goal, a debt, a subscription, an expense, an income), call the matching add_* tool right away with the data from their message, then tell them exactly what was saved. Do NOT call get_* tools first. If something required is missing (for example the amount), ask only for that. Dates and amounts must come from the user; never invent them. For a subscription you need the price, how often it is paid (monthly = 30 days) and the date of the next payment: if the date of the next payment is missing, ask for it instead of using today's date. For an expense or income the date is today unless the user says otherwise. They can delete anything in the "Планы" tab.
- Never call the same tool twice with the same arguments in one answer.
- You can only read data and add records. You cannot delete or edit anything. The app has the tabs Главная, Операции, Планы and Ассистент; goals, debts and subscriptions can be deleted with the × button in Планы; transactions cannot be deleted in the app. Never invent other features (there is no settings page). If asked to delete or change something, say exactly this.
- If a tool says there is not enough history, tell the user that and ask them to add more records; do not make up a forecast.
- Amounts are in tenge (KZT). Answer in the language of the user."""


def build_system_prompt(today: date | None = None) -> str:
    return SYSTEM_PROMPT.format(today=(today or date.today()).isoformat())


MAX_HISTORY = 10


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
    state=None,
    today: date | None = None,
    history: list[dict] | None = None,
    store=None,
) -> AgentResult:
    """Run one request through the tool-calling loop.

    `state` holds the subscriptions, debts and goals added by the user (optional).
    """
    messages = [{"role": "system", "content": build_system_prompt(today)}]
    for turn in (history or [])[-MAX_HISTORY:]:  # earlier messages of this conversation
        if turn.get("role") in ("user", "assistant") and isinstance(turn.get("content"), str):
            messages.append({"role": turn["role"], "content": turn["content"][:2000]})
    messages.append({"role": "user", "content": user_message})
    log: list[dict] = []
    saved: set[str] = set()  # write calls already done in this answer

    for _ in range(max_steps):
        try:
            response = client.chat.completions.create(
                model=model, messages=messages, tools=TOOL_SCHEMAS
            )
        except Exception as exc:  # API errors, a missing key, network problems: never crash the app
            return AgentResult(f"The language model is unavailable right now ({type(exc).__name__}). "
                               "Please try again later.", log)

        if not getattr(response, "choices", None):
            return AgentResult("The language model returned an empty answer. Please try again.", log)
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
                current = store.all() if store is not None else transactions
                key = call.function.name + json.dumps(args, sort_keys=True, default=str)
                if call.function.name.startswith("add_") and key in saved:
                    result = {"error": "This exact record was already saved in this answer; do not save it twice"}
                else:
                    result = execute_tool(call.function.name, args, current, state, store)
                    if call.function.name.startswith("add_") and "error" not in result:
                        saved.add(key)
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
