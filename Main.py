"""
Command-line interface for the Customer Churn Retention Agent.

Usage
-----
    python Main.py                              interactive chat
    python Main.py --sample high                start with a sample customer
    python Main.py --customer my_customer.json  start with your own customer (JSON)
    python Main.py --sample low --query "Which retention offers fit this customer?"

Interactive commands
--------------------
    /sample high|medium|low   load a sample customer
    /customer <file.json>     load a customer record from a JSON file
    /show                     show the current customer record
    /clear                    remove the current customer record
    /help                     show this help
    /quit                     exit
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent
SAMPLES_PATH = PROJECT_ROOT / "data" / "sample_customers.json"

DEFAULT_QUERY = (
    "Analyze this customer and recommend an appropriate retention strategy."
)


def load_sample(name: str) -> dict[str, Any]:
    samples = json.loads(SAMPLES_PATH.read_text(encoding="utf-8"))

    if name not in samples:
        raise ValueError(
            f"Unknown sample '{name}'. Choose from: {', '.join(samples)}."
        )

    return samples[name]


def load_customer_file(path: str) -> dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))

    if not isinstance(data, dict):
        raise ValueError("The customer file must contain a JSON object.")

    return data


def print_logs(logs: list[dict[str, Any]]) -> None:
    print("\n========== ITERATION LOG ==========")

    for entry in logs:
        action = entry.get("action") or entry.get("selected_action")
        line = f"[iteration {entry.get('iteration')}] action={action}"

        if entry.get("reason"):
            line += f" | reason: {entry['reason']}"

        if "tool_input" in entry:
            line += f" | input: {json.dumps(entry['tool_input'], default=str)[:300]}"

        if "tool_output" in entry:
            output = json.dumps(entry["tool_output"], default=str)
            line += f" | output: {output[:500]}"

        print(line)


def ask_agent(query: str, customer: dict[str, Any]) -> None:
    # Imported lazily so '--help' works without loading the heavy libraries.
    from src.agent.graph import run_agent

    try:
        result = run_agent(user_query=query, customer_data=customer)

    except Exception as exc:  # the CLI must never crash on an agent error
        print(f"\n[Error] The agent could not complete the request: {exc}")
        return

    print("\n========== ANSWER ==========")
    print(result.get("final_answer", "(no answer)"))

    print_logs(result.get("logs", []))

    errors = result.get("errors", [])

    if errors:
        print("\n========== ERRORS ==========")
        for error in errors:
            print(f"- {error}")


def handle_command(command: str, customer: dict[str, Any]) -> dict[str, Any] | None:
    """Run a slash command. Returns the (possibly new) customer, or None to quit."""

    parts = command.split(maxsplit=1)
    name = parts[0].lower()
    argument = parts[1].strip() if len(parts) > 1 else ""

    try:
        if name in {"/quit", "/exit"}:
            return None

        if name == "/help":
            print(__doc__)

        elif name == "/sample":
            customer = load_sample(argument)
            print(f"Loaded sample customer '{argument}'.")

        elif name == "/customer":
            customer = load_customer_file(argument)
            print(f"Loaded customer record from {argument}.")

        elif name == "/show":
            print(json.dumps(customer, indent=2) if customer else "(no customer loaded)")

        elif name == "/clear":
            customer = {}
            print("Customer record cleared.")

        else:
            print("Unknown command. Type /help.")

    except Exception as exc:
        print(f"[Error] {exc}")

    return customer


def main() -> int:
    parser = argparse.ArgumentParser(description="Customer Churn Retention Agent")
    parser.add_argument("--sample", help="load a sample customer: high, medium or low")
    parser.add_argument("--customer", help="path to a customer JSON file")
    parser.add_argument("--query", help="run one request and exit")
    args = parser.parse_args()

    customer: dict[str, Any] = {}

    try:
        if args.sample:
            customer = load_sample(args.sample)
        elif args.customer:
            customer = load_customer_file(args.customer)
    except Exception as exc:
        print(f"[Error] {exc}")
        return 1

    if args.query:
        ask_agent(args.query, customer)
        return 0

    print("=" * 60)
    print("CUSTOMER CHURN RETENTION AGENT  (type /help, /quit to exit)")
    print("=" * 60)

    if customer:
        print("A customer record is loaded. Type /show to view it.")
    else:
        print("No customer loaded. Use /sample high|medium|low or /customer <file.json>.")

    while True:
        try:
            text = input("\nYou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not text:
            continue

        if text.startswith("/"):
            customer = handle_command(text, customer)

            if customer is None:
                break

            continue

        ask_agent(text, customer)

    print("Goodbye.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
