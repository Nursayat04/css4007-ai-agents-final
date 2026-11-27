"""Tools exposed to the LLM. All calculations are done here, in plain code.

Status: skeleton only. Functions are stubs and will be implemented step by step.
"""
from __future__ import annotations


def analyze_expenses(transactions: list[dict], period: str, category: str | None = None) -> dict:
    """Totals per category and top merchants for one month (period = YYYY-MM).

    TODO: implement.
    """
    raise NotImplementedError


def find_subscriptions(transactions: list[dict], min_occurrences: int = 2) -> dict:
    """Find recurring payments: same merchant, similar amount, regular interval.

    TODO: implement.
    """
    raise NotImplementedError


def forecast_balance(transactions: list[dict], days: int, current_balance: float | None = None) -> dict:
    """Estimate the balance after N days (pure arithmetic, no LLM).

    TODO: implement.
    """
    raise NotImplementedError


# TODO: JSON schemas of the tools that are sent to the LLM
TOOL_SCHEMAS: list[dict] = []


def validate_args(tool_name: str, args) -> str | None:
    """Return an error message if the arguments are invalid, otherwise None.

    TODO: implement.
    """
    raise NotImplementedError


def execute_tool(tool_name: str, args, transactions: list[dict]) -> dict:
    """Validate the arguments and run the tool. Errors are returned as data.

    TODO: implement.
    """
    raise NotImplementedError
