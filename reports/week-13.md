# Semester Week 13 Progress Report

## Completed Work

I started the final project late: I created the fork on 26 November, so semester Weeks 10–12 have no project activity. This week I chose the topic and level (Amiyan AI, a personal finance agent, level C), narrowed the scope (live price comparison and live discount search were moved to "under consideration" because there is no reliable data source), wrote and submitted the project proposal, and created the project skeleton in `src/amiyan/` with module and function stubs.

## Important Commits

- Commit hash: 52c79ca
- Description: Add project proposal: Amiyan AI (level C)
- Link: https://github.com/Nursayat04/css4007-ai-agents-final/commit/52c79ca

- Commit hash: bb57703
- Description: Add some file like skeleton (project structure with stubs, no logic yet)
- Link: https://github.com/Nursayat04/css4007-ai-agents-final/commit/bb57703

## Current Functionality

No working functionality yet. The repository contains the proposal and a skeleton: `data.py`, `tools.py`, `agent.py` and `__main__.py` with function signatures and docstrings.

## Problems Encountered

Starting late left little time. It was also unclear how much of the original idea (price comparison, discounts) could be done reliably in the remaining time.

## Solutions

I reduced the scope to three core tools (analyze expenses, find subscriptions, forecast balance) and planned price comparison on a local test database instead of live websites. I planned the remaining work week by week in the proposal.

## What I Learned

How a tool-using agent is structured: the LLM chooses a tool, ordinary code does the calculation, and the answer is based only on the tool result. Numbers such as the balance forecast should be computed by code, not by the LLM.

## Next Week

Implement the data loading and the first tools with tests, and write the progress report.
