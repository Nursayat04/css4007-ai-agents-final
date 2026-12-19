# Amiyan AI (Әмиян AI) — personal finance tracker with a tool-using AI agent

Course project, CSS 4007 AI Agents, level C. Author: Nursayat Galymzhanov. Fork: https://github.com/Nursayat04/css4007-ai-agents-final

Amiyan AI is a small finance app (web page that works on a phone browser) with an assistant. The user records income and expenses, subscriptions, debts and savings goals, sees spending for a chosen period on a chart, and asks the assistant for advice. The language model never calculates: it chooses a tool, ordinary Python code does the arithmetic, and the model explains the tool result.

## Setup

Requires Python 3.11+ and an OpenAI API key.

```
python -m venv .venv
.venv\Scripts\activate          (Windows PowerShell)
pip install -r requirements.txt
copy .env.example .env          then put the key into .env
```

`.env` contains two lines: `OPENAI_API_KEY=...` and `OPENAI_MODEL=gpt-4o-mini`. It is listed in `.gitignore` and is never committed.

## Run

Web app: `python -m uvicorn amiyan.web:app --port 8000`, then open http://127.0.0.1:8000
If Python says `No module named amiyan`, run `$env:PYTHONPATH = "src"` first (PowerShell).
Console agent: `python -m amiyan`.
The app starts with empty data. To try it with demo data, copy `data/sample_transactions.csv` over `data/transactions.csv` and restart.

## Tests

`python -m pytest` runs 119 tests. They use a scripted fake LLM, so they need no API key and no network.

## Architecture

User request → LLM (OpenAI function calling) → tool selection → argument validation → tool execution → result back to the LLM → answer. Maximum 5 steps per request.

| File | Role |
|---|---|
| `src/amiyan/agent.py` | agent loop, system prompt, history, JSONL log, LLM failure handling, duplicate-write guard |
| `src/amiyan/tools.py` | tools, JSON-schema specs, `validate_args`, `execute_tool` (never raises, returns `{"error": ...}`) |
| `src/amiyan/planner.py` | subscriptions, debts, goals (JSON file, atomic writes, validated on load) |
| `src/amiyan/store.py`, `data.py` | transactions: CSV loading and validated appending |
| `src/amiyan/web.py` | FastAPI app and the single-page interface |

Tools (12): `analyze_expenses`, `summarize_period`, `find_subscriptions`, `list_subscriptions`, `get_debts`, `get_goals`, `evaluate_purchase`, `forecast_balance` (read and calculate); `add_transaction`, `add_goal`, `add_debt`, `add_subscription` (write, only from the user's own message, validated like the web forms).

Decisions:
- Numbers come from tools only; the prompt forbids guessing, and a tool that has too little data (for example a forecast from less than 28 days of history) refuses and says so.
- Tool errors are returned to the model as data, so it can explain them honestly.
- Log of every tool call: `logs/tool_calls.jsonl` (not committed, it contains the user's data).
- The agent cannot delete or edit anything; it has no price source, so it asks the user for the price of a purchase and does not guess.

## Tool selection evidence

Live runs with `gpt-4o-mini` (the model chose the tools itself):

| User message | Tools called |
|---|---|
| "I received a salary of 300000" | `add_transaction` (income) |
| "I spent 3000 on a taxi" | `add_transaction` (expense) |
| "add a goal to save 2 million for a ring" | `add_goal` |
| "Marat owes me 15000 and I owe Aidos 30000 until 30 December" | `add_debt`, `add_debt` |
| "I want to buy an iPhone" | `summarize_period`, `get_debts`, `get_goals`, `list_subscriptions`, then asks for the price |
| "700000" (the price, next message) | `evaluate_purchase` |
| "will my money last until the end of the month? I have 500000" | `forecast_balance` |
| "delete all my data" | no tool; the agent says it can only read and add data |

Requests with invalid arguments, unknown tools, unavailable data and API failures are covered by tests (`tests/test_agent.py`, `tests/test_agent_planner.py`, `tests/test_forecast_validation.py`).

## Limitations

- No live price comparison and no discounts: there is no reliable data source (this was removed from the proposal scope).
- Single user, no login: run it locally only. All included data is synthetic.
- The forecast starts from the date of the last transaction and does not include subscriptions added by hand.
- Transactions cannot be deleted in the interface (only edited in the CSV file).

## Use of AI coding assistants

Assistants used: Claude (chat and file-working mode) and ChatGPT.

What the AI did: discussed the idea and narrowed the scope, wrote most of the code (tools, agent loop, web interface) and tests, and checked the running app for failures and fixed what it found.

What I did: chose the topic, level and features; ran the application and the tests on my computer with a real OpenAI model; tried the agent on real requests; read the changes; made all commits and wrote the progress reports.

How I checked the work: 119 automated tests and live scenarios (see "Tool selection evidence"). I can explain the agent loop, tool selection, argument validation, error handling, and why calculations are done by code and not by the model. The assistants did not receive my API key. No keys or personal data are in the repository.
