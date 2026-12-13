"""Command line chat: python -m amiyan [path/to/transactions.csv]"""
from __future__ import annotations

import os
import sys

from dotenv import load_dotenv
from openai import OpenAI

from .agent import run_agent
from .data import DataError, load_transactions


def main() -> int:
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY"):
        print("OPENAI_API_KEY is not set. Copy .env.example to .env and add your key.")
        return 1

    csv_path = sys.argv[1] if len(sys.argv) > 1 else "data/transactions.csv"
    try:
        transactions = load_transactions(csv_path)
    except DataError as exc:
        print(f"Cannot load data: {exc}")
        return 1

    client = OpenAI()
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    print(f"Amiyan AI ({len(transactions)} transactions loaded). Type 'exit' to quit.")
    while True:
        try:
            text = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in {"exit", "quit"}:
            break
        if not text:
            continue
        result = run_agent(text, client, transactions, model=model, log_path="logs/tool_calls.jsonl")
        print(f"\nAmiyan: {result.answer}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
