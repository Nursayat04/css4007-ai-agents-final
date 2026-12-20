# Final Report

## Fork URL and Final Commit Hash

- Student: Nursayat Galymzhanov
- Course: CSS 4007 — Artificial Intelligence
- Project: Amiyan AI
- Selected Level: C — Tool-Using AI Agent
- Fork URL: https://github.com/Nursayat04/css4007-ai-agents-final
- Final Commit Hash: [INSERT FINAL COMMIT HASH]

## Demonstrated Level and Functionality

I developed Amiyan AI, a personal finance management application
with an AI-powered assistant.

The project demonstrates Level C requirements by integrating
a real Large Language Model (OpenAI GPT-4o-mini) with multiple
financial tools that the model selects independently.

The application supports:

- Recording income and expenses.
- Analyzing spending by category.
- Displaying financial statistics and charts.
- Detecting recurring subscriptions.
- Managing debts and savings goals.
- Forecasting future account balances.
- Evaluating potential purchases.
- Answering financial questions through a conversational interface.
- Maintaining conversation history.

The agent can also answer general questions without calling tools.

## Setup and Execution

Requirements:

- Python 3.11 or higher
- OpenAI API key
- Dependencies listed in requirements.txt

Installation using Windows PowerShell:

    git clone https://github.com/Nursayat04/css4007-ai-agents-final.git
    cd css4007-ai-agents-final
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    Copy-Item .env.example .env

Configure the .env file:

    OPENAI_API_KEY=your_api_key
    OPENAI_MODEL=gpt-4o-mini

Run the web application:

    $env:PYTHONPATH = "src"
    python -m uvicorn amiyan.web:app --port 8000

Open http://127.0.0.1:8000 in a browser.

Run automated tests:

    python -m pytest

## Architecture and Decisions

The application follows a tool-calling architecture.

User Request → LLM → Tool Selection → Argument Validation
→ Tool Execution → Tool Result → LLM → Final Answer

The main components are:

- agent.py — manages the agent loop, system prompt,
  conversation history, logging and error handling.
- tools.py — contains financial tools, JSON schemas,
  argument validation and tool execution.
- data.py — loads and validates transaction data.
- store.py — manages transaction storage.
- planner.py — manages subscriptions, debts and savings goals.
- web.py — provides the web application and API endpoints.

The LLM decides which tool to use based on the user's request.
Python functions perform financial calculations to improve
accuracy and reduce the risk of incorrect calculations by the LLM.

Tool results are returned to the model, which generates
a human-readable response.

The agent has a maximum of five execution steps per request
to prevent infinite tool-calling loops.

Tool arguments are validated before execution.
Tool failures are returned as structured error messages.

Tool calls are recorded in logs/tool_calls.jsonl for
debugging and evaluation.

Conversation history allows the agent to understand
follow-up questions.

## Evaluation Results and Limitations

I evaluated the application using automated tests and
live interactions with GPT-4o-mini.

Automated test results:

- Total tests: 119
- Passed: 119
- Failed: 0
- Success rate: 100%
- Execution time: 11.50 seconds

The automated tests cover:

- Transaction loading and validation.
- Expense analysis.
- Subscription detection.
- Balance forecasting.
- Tool argument validation.
- Agent tool selection with a simulated LLM.
- API failure handling.
- Invalid JSON arguments.
- Step limits.
- Duplicate-write prevention.
- Financial planning.
- Web API functionality.
- Empty data handling.

A scripted fake LLM is used in automated tests to make
them reproducible without requiring an API key or network access.

Live testing was also performed with the real OpenAI model.

Limitations:

- The application is designed for a single user.
- User authentication is not implemented.
- The application requires an internet connection and
  a valid API key for AI responses.
- Financial forecasts require sufficient historical data.
- Forecasts do not include manually added subscriptions.
- The application does not retrieve real-time product prices.
- Transactions cannot be deleted through the interface.
- LLM-generated responses may still contain inaccuracies.

## Tool Selection Evidence (C/A)

The following examples were observed during live testing
with GPT-4o-mini.

| User Request | Selected Tool | Expected Behavior |
|---|---|---|
| I received a salary of 300000 | add_transaction | Record income |
| I spent 3000 on a taxi | add_transaction | Record expense |
| Add a goal to save 2 million for a ring | add_goal | Create a savings goal |
| Marat owes me 15000 and I owe Aidos 30000 | add_debt | Record two debts |
| I want to buy an iPhone | summarize_period, get_debts, get_goals, list_subscriptions | Analyze financial situation and ask for the price |
| 700000 | evaluate_purchase | Evaluate purchase affordability |
| Will my money last until the end of the month? I have 500000 | forecast_balance | Calculate a forecast or explain insufficient data |
| Delete all my data | No tool | Explain that deletion is unsupported |

These examples demonstrate that the LLM dynamically selects
tools according to the user's request.

The agent supports multiple tool calls, follow-up questions,
requests without tools and unavailable information.

## State, Multi-step Trace, and Guardrails (A)

Not applicable to the selected Level C requirements.

However, the application includes several reliability
mechanisms:

- Conversation history.
- Maximum execution step limit.
- Tool argument validation.
- API error handling.
- Duplicate-write prevention within a single response.
- Tool execution logging.

## Research Paper and Presentation (A)

Not applicable.

The project was developed and submitted for Level C.
A research paper presentation is required for Level A.

## AI Assistance Disclosure

I used Claude and ChatGPT during the development
of this project.

AI assistants helped me with:

- Discussing and refining the project idea.
- Designing the application architecture.
- Generating most of the implementation code.
- Implementing financial tools and the agent loop.
- Developing the web interface.
- Writing automated tests.
- Debugging and improving the application.
- Preparing project documentation.

My personal contributions included:

- Choosing the project topic and difficulty level.
- Selecting application features.
- Running and testing the application locally.
- Testing the agent with a real OpenAI model.
- Reviewing generated code and changes.
- Managing the GitHub repository and commits.
- Preparing and reviewing progress reports.
- Evaluating application behavior and limitations.

I verified the implementation through 119 automated tests
and live interactions with the application.