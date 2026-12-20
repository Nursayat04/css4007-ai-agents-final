# Semester Week 15 Progress Report

## Completed Work

I implemented the last core tool, `forecast_balance`, together with the tool schemas for the LLM, argument validation (`validate_args`) and a safe executor (`execute_tool`) that returns errors as data instead of raising exceptions. I then connected the OpenAI client and wrote the agent loop: the LLM chooses a tool, the code validates the arguments and runs the tool, the result goes back to the LLM, and the final answer is based on the tool results. Every tool call is written to a JSONL log, and API failures and a step limit are handled. I added tests with a scripted fake LLM, so the tests need no API key (32 tests passed at the end of the week). I also ran the agent live with a real OpenAI model. The code was written with the help of an AI assistant (Claude); I ran it, tested it and made the commits.

## Important Commits

- Commit hash: 166d740
- Description: Implement forecast_balance, tool schemas, argument validation and execute_tool
- Link: https://github.com/Nursayat04/css4007-ai-agents-final/commit/166d740

- Commit hash: f627a36
- Description: Implement agent loop with OpenAI tool calling, logging and error handling
- Link: https://github.com/Nursayat04/css4007-ai-agents-final/commit/f627a36

## Current Functionality

The agent answers questions about spending, subscriptions and balance forecasts using three tools on a synthetic CSV. In the live run it found the four subscriptions in the sample data (Fit Zone Gym, Beeline Internet, Netflix, Spotify) and reported the October total correctly. Invalid tool arguments, missing data and API errors produce an explanation instead of a crash. Requests that need no tool are answered directly.

## Problems Encountered

In the live run the python-dotenv file had a malformed line, so the key was not loaded. The agent also asked for the balance although I had written "I have 500000" in the question, so the forecast tool was not called.

## Solutions

I fixed the `.env` file (two clean lines). For the second problem I changed the system prompt and the tool description of `current_balance` so that an amount stated by the user is used as the balance.

## What I Learned

An LLM follows the prompt, not the intention behind it: tool descriptions and the system prompt must say explicitly how to use values from the user's message. Testing the agent loop with a scripted fake LLM makes it possible to check validation and error handling without network calls.

## Next Week

Evaluate the agent on realistic requests, record test results, fix the failures I find, and improve the application (a usable interface and more tools) and the documentation.
