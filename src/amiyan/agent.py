"""The agent loop: user request -> LLM -> tool call -> tool result -> LLM -> answer.

Status: skeleton only.
"""
from __future__ import annotations

from dataclasses import dataclass, field

SYSTEM_PROMPT = """You are Amiyan AI, a personal finance assistant.
TODO: write the final rules (use tools for numbers, answer only from tool results,
ask for missing data, do not decide that a subscription is unnecessary)."""


@dataclass
class AgentResult:
    answer: str
    log: list = field(default_factory=list)


def run_agent(user_message: str, client, transactions: list[dict],
              model: str = "gpt-4o-mini", max_steps: int = 5) -> AgentResult:
    """Run one request through the tool-calling loop.

    TODO: call the LLM with tool schemas, execute tool calls, send results back,
    log every call, handle API errors, stop after max_steps.
    """
    raise NotImplementedError
