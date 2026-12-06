# Semester Week 14 Progress Report

## Completed Work

I implemented the data layer and two of the three core tools, with tests: `load_transactions` (CSV reading and validation), `find_subscriptions` (recurring payment detection) and `analyze_expenses` (spending totals by category and top merchants for a month). I also added a synthetic sample dataset (`data/transactions.csv`, no real personal data) and 17 pytest tests. The work was committed at the end of the week in three logical steps.

## Important Commits

- Commit hash: 9768f28
- Description: Implement load_transactions with validation and tests
- Link: https://github.com/Nursayat04/css4007-ai-agents-final/commit/9768f28

- Commit hash: d4589ec
- Description: Implement find_subscriptions and analyze_expenses tools; add subscription tests and sample data
- Link: https://github.com/Nursayat04/css4007-ai-agents-final/commit/d4589ec

- Commit hash: d24732f
- Description: Add tests for analyze_expenses
- Link: https://github.com/Nursayat04/css4007-ai-agents-final/commit/d24732f

## Current Functionality

The functions can be called from Python and are covered by 17 passing tests: loading and validating a CSV, detecting subscriptions (same merchant, similar amount, regular interval), and summarizing a month of expenses with error results for missing data or a wrong period format. The LLM is not connected yet: the agent loop, tool schemas, argument validation and `forecast_balance` are still stubs.

## Problems Encountered

Telling subscriptions apart from ordinary repeated purchases (groceries, taxi) was the main difficulty. I was also behind the planned schedule, because the tool-calling workflow planned for this week is not finished.

## Solutions

A merchant is treated as a subscription only if its amounts are within 10% of each other and the gaps between payments are regular (at most 4 days apart, roughly 6–35 days). Irregular purchases are excluded. Functions return error results instead of raising exceptions for missing data, so the agent can report them honestly. The unfinished workflow is moved to Week 15.

## What I Learned

How to design a tool so that it is testable without an LLM, and why tools should return errors as data. I also learned how to write tests with a small hand-built dataset and check results by hand.

## Next Week

Implement `forecast_balance`, tool schemas and argument validation, connect the OpenAI client and the agent loop with tool-call logging, run the agent live, and add failure handling and more tests.
