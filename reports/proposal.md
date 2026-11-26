# Project Proposal — Semester Week 10

## Project Title

Amiyan AI (Әмиян AI) — Personal Finance Optimization Agent

## Problem Description

People rarely know where their money goes. Small recurring payments (subscriptions) are easy to forget, and it is hard to estimate how much money will remain by the end of the month. Spreadsheets are tedious, and a plain chatbot cannot be trusted with numbers because an LLM may invent them.

Amiyan AI ("әмиян" means "wallet" in Kazakh) lets a user ask questions about their own transactions in natural language. The LLM decides which analysis tool to call; all calculations are done by deterministic code, and the answer is built only from tool results.

## Target Users

Students and young professionals who want to understand their spending, find recurring payments, and plan their budget without manual spreadsheet work.

## Selected Difficulty

C

## Expected Functionality

- Load transactions from a CSV file (date, amount, merchant, description).
- Analyze expenses by category and period.
- Detect recurring payments (potential subscriptions) and ask the user whether to keep them; the agent never decides on its own that a subscription is unnecessary.
- Forecast the balance for the next N days using average spending and detected recurring payments.
- Compare the price of a product using a local, documented price database (test data, not live market prices).
- Answer requests that need no tools (greetings, general questions) without calling any tool.
- Report clearly when data is missing or a tool fails; never invent numbers.
- Write a log of every tool call (tool name, arguments, result summary, errors).

Under consideration (no final decision yet; I am still thinking about whether and how to include these):

- Comparison of real prices from available data sources or APIs (currently planned with a local price database).
- Search for current discounts and promotions.
- Detection of unusual transactions.

The final decision will be made during development and documented in the weekly reports.

## Proposed Functions

Language: to be fixed in Week 13 (Python planned). Signatures below are language-neutral Python-style.

| Function | Purpose | Input | Output | Dependencies |
|---|---|---|---|---|
| `load_transactions(path)` | Read and validate the CSV | file path | list of transactions or error | csv/pandas |
| `analyze_expenses(period, category=None)` | Totals per category, top merchants | period (e.g. `2026-10`), optional category | dict of category totals | loaded transactions |
| `find_subscriptions(min_occurrences=2)` | Find recurring payments by merchant, similar amount and regular interval | min occurrences | list of `{merchant, amount, interval_days}` | loaded transactions |
| `forecast_balance(days)` | Estimate balance after N days | days (1–90) | `{expected_balance, assumptions}` | loaded transactions, `find_subscriptions` |
| `compare_prices(product)` | Find the cheapest offer in the local price DB | product name | list of offers sorted by price | `prices.json` |
| `validate_args(tool, args)` | Check tool arguments against a schema | tool name, args dict | validated args or error | jsonschema/pydantic |
| `run_agent(user_message)` | Main agent loop | user message | final answer + log | OpenAI API, all tools |

## Proposed Agent Tools

| Tool | Why the agent needs it |
|---|---|
| `analyze_expenses` | Questions about spending ("where did my money go in October?") need real totals, not LLM guesses. |
| `find_subscriptions` | Detecting regular payments is a data task; the LLM only presents the result and asks the user what to do. |
| `forecast_balance` | Balance prediction must be computed by code; the LLM only explains the assumptions. |
| `compare_prices` | Lets the agent suggest cheaper alternatives from a verifiable local price database. Optional if time is short (Week 15). |

`load_transactions` and `validate_args` are internal and are not exposed to the LLM.

## Model Selection

OpenAI API with function calling (Chat Completions with the `tools` parameter). Model: a small, inexpensive chat model such as `gpt-4o-mini`; the model name is read from an environment variable so it can be changed. The API key is stored in `.env` (excluded by `.gitignore`); `.env.example` is committed.

## Architecture

```text
User message
     |
     v
[ Agent loop ] --- prompt + tool schemas ---> [ OpenAI LLM ]
     ^                                             |
     |                                  tool call (name + args)
     |                                             v
     |                                  [ validate_args ]
     |                                             |
     |                              valid          |        invalid -> error to LLM
     |                                             v
     |                                   [ Tool execution ]
     |                           (analyze / subscriptions / forecast / prices)
     |                                             |
     +------------- tool result (or error) --------+
     |
     v
LLM final answer (based only on tool results) --> User
          every step is written to the tool log
```

If the LLM returns no tool call, its answer is returned directly (requests that do not need tools). The loop has a maximum number of iterations to avoid infinite calls.

## Example Requests

1. "What subscriptions do I have?" → `find_subscriptions`.
2. "How much did I spend on food in October?" → `analyze_expenses(period="2026-10", category="food")`.
3. "How much money will I have in 30 days?" → `forecast_balance(days=30)`.
4. "Where is milk cheaper?" → `compare_prices(product="milk")`.
5. "Hi, what can you do?" → no tool is called.
6. "Forecast my balance for -5 days" → argument validation fails, the agent explains the problem.
7. "What did I spend in March 2020?" → no data, the agent says so instead of inventing numbers.

## Evaluation Plan

At least eight automated tests (the LLM is replaced by a mock client where determinism is needed, plus a few live smoke tests):

1. Subscription question → `find_subscriptions` is selected.
2. Forecast question → `forecast_balance` is selected with correct arguments.
3. Spending question → `analyze_expenses` with correct period/category.
4. Request that needs no tool → no tool call.
5. Invalid arguments (negative days) → rejected by validation, no crash.
6. Tool failure → the agent reports the error and does not invent results.
7. Period without data → "no data" answer.
8. Forecast checked against a hand-calculated number on a fixed dataset.
9. Invalid or empty CSV → clear error.
10. Tool log contains the tool name, arguments and result for each call.

Tests use a synthetic CSV (no real personal data is committed). Results are recorded in `reports/week-16.md`.

## Weekly Milestones

| Week | Plan |
|---|---|
| 10 | Fork created. Proposal written late (this document); work started in Week 13. |
| 11 | Not started (documented honestly). |
| 12 | Not started (documented honestly). |
| 13 (23–29 Nov) | Choose language, set up environment, OpenAI integration, synthetic CSV, first tools (`analyze_expenses`, `find_subscriptions`), LLM tool selection works. |
| 14 (30 Nov–6 Dec) | `forecast_balance`, full tool-calling loop, tool error handling, tool log. |
| 15 (7–13 Dec) | Argument validation, failure handling, `compare_prices` (if time), tests up to 8+. |
| 16 (14–20 Dec) | Run the whole test suite, record results, analyze and fix failures, update README. |
| 17 (21–22 Dec) | Final README, final commit hash, demonstration and defense. |
