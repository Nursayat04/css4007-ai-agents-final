# Semester Week 16 Progress Report

## Completed Work

I turned the console agent into a small personal finance application (Amiyan AI) with a web interface: an overview page with a spending chart and a period selector, an operations tab, a plans tab (subscriptions, debts and savings goals) and an assistant tab. The assistant uses the same tool-calling loop. I added tools for period summaries (income, expenses, savings rate), subscriptions, debts, goals, purchase evaluation, and tools that record data from the chat (goal, debt, subscription, income or expense). The chat now keeps conversation history. The app starts with empty data and the demo data is kept in `data/sample_transactions.csv`.

I evaluated the agent with the test suite (119 tests, all passing) and with live scenarios on the running app, using a real OpenAI model (`gpt-4o-mini`). The live scenarios were run and checked with the help of an AI assistant .

## Important Commits

- Commit hash: 239680b
- Description: Add TransactionStore with validation; allow empty data; keep demo data in sample file
- Link: https://github.com/Nursayat04/css4007-ai-agents-final/commit/239680b

- Commit hash: 536c8d6
- Description: Add FinanceState for subscriptions, debts and savings goals
- Link: https://github.com/Nursayat04/css4007-ai-agents-final/commit/536c8d6

- Commit hash: 104d0b3
- Description: Add period summary, debts, goals, purchase evaluation and write tools; forecast needs history
- Link: https://github.com/Nursayat04/css4007-ai-agents-final/commit/104d0b3

- Commit hash: 7eeae89
- Description: Agent: chat history, write tools, advice rules, LLM failure handling, duplicate-write guard
- Link: https://github.com/Nursayat04/css4007-ai-agents-final/commit/7eeae89

- Commit hash: 4140e6e
- Description: Add web app: overview chart, operations, plans, assistant; start with empty data
- Link: https://github.com/Nursayat04/css4007-ai-agents-final/commit/4140e6e

## Current Functionality

Test results at commit 4140e6e: `python -m pytest` gives 119 passed. The tests cover tool logic, argument validation, the agent loop with a scripted fake LLM, the planner storage, the HTTP API (including invalid input) and the empty-data state.

Live scenarios with a real model: "I received a salary of 300000" calls `add_transaction`; "I spent 3000 on a taxi" calls `add_transaction`; "add a goal to save 2 million for a ring" calls `add_goal`; a message with two debts calls `add_debt` twice with the right directions; "I want to buy an iPhone" calls `summarize_period`, `get_debts`, `get_goals` and `list_subscriptions` and then asks for the price; the answer "700000" calls `evaluate_purchase`.

## Problems Encountered

Failures found by evaluation: (1) the agent did not know that a bare number answers its previous question, because every chat message was sent without history, and it read "700000" as a balance; (2) a request to record a goal ended with "could not finish within the allowed number of steps", because the agent had no write tool; (3) the purchase estimate divided income by three months even when only one day of data existed; (4) the balance forecast multiplied one salary by the whole horizon when the history was only a day long; (5) the agent invented a missing subscription date, and told the user to look in a non-existent settings page when asked to delete data; (6) edge cases found by input fuzzing: `nan`/`Infinity` values caused HTTP 500, a missing API key caused HTTP 500, and a hand-edited data file could crash the page.

## Solutions

(1) The page sends the last 10 messages with each request and the server validates them. (2) Added validated write tools. (3) The estimate divides by the number of months that really have data. (4) The forecast refuses to run on less than 28 days of history and tells the user to add records. (5) The prompt now requires asking for a missing date and lists the real features of the app. (6) Non-finite numbers are rejected, LLM and key failures return a clear message, the planner file is validated on load, and identical writes in one answer are blocked. Each fix has a test.

## What I Learned

Scripted-LLM tests do not find prompt problems: only live runs showed that the agent misread bare numbers and invented dates. Deterministic code should refuse to answer when there is too little data instead of extrapolating. Input fuzzing finds crashes that normal use never reaches.

## Next Week

Final submission: final README with setup and architecture, a statement about the use of AI assistants, tool selection evidence, the final report with the final commit hash, and preparation of the live demonstration and defense.
