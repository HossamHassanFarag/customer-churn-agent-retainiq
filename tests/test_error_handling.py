import os
import sys
from pprint import pprint

# Add project root to Python path
PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..")
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.agent.graph import run_agent
from src.agent.tools import execute_tool


def print_result(title, result):
    print("=" * 70)
    print(title)
    print("=" * 70)

    if not isinstance(result, dict):
        print("[FAIL] Result is not a dictionary")
        return False

    print("\n[Result]")
    pprint(result)

    return True


def executed_tools(result):
    """Tools that actually ran, taken from the agent logs."""

    return {
        item.get("action")
        for item in result.get("logs", [])
        if isinstance(item, dict) and "tool_output" in item
    }


def is_error(result):
    """True when a tool result reports a failure (outer or inner)."""

    inner = result.get("result", result.get("results", {}))

    return (
        result.get("success") is False
        or (isinstance(inner, dict) and inner.get("success") is False)
    ) and bool(
        result.get("error")
        or (isinstance(inner, dict) and inner.get("error"))
    )


def test_missing_customer_data():
    """
    Test that the agent handles missing customer data
    without crashing.
    """

    print("\n" + "=" * 70)
    print("TEST 1: Missing Customer Data")
    print("=" * 70)

    try:
        result = run_agent(
            user_query="Predict churn risk for this customer.",
            customer_data={}
        )

        print("\n[Agent Result]")
        pprint(result)

        if not isinstance(result, dict):
            print("[FAIL] Agent did not return a dictionary")
            return False

        if not str(result.get("final_answer", "")).strip():
            print("[FAIL] Agent returned an empty final_answer")
            return False

        if "ml_prediction" in executed_tools(result):
            print("[FAIL] ML prediction ran without any customer data")
            return False

        print("[PASS] Agent handled missing customer data without crashing")
        print("[PASS] No ML prediction was made without customer data")

        return True

    except Exception as e:
        print(f"[FAIL] Agent crashed with exception: {type(e).__name__}: {e}")
        return False


def test_incomplete_customer_data():
    """
    Test that the agent handles incomplete customer data
    without crashing.
    """

    print("\n" + "=" * 70)
    print("TEST 2: Incomplete Customer Data")
    print("=" * 70)

    incomplete_customer = {
        "gender": "Male",
        "SeniorCitizen": 0,
        "Partner": "Yes",
        "tenure": 12,
        "MonthlyCharges": 50.0
    }

    try:
        result = run_agent(
            user_query="Analyze this customer.",
            customer_data=incomplete_customer
        )

        print("\n[Agent Result]")
        pprint(result)

        if not isinstance(result, dict):
            print("[FAIL] Agent did not return a dictionary")
            return False

        if not str(result.get("final_answer", "")).strip():
            print("[FAIL] Agent returned an empty final_answer")
            return False

        if "ml_prediction" in executed_tools(result):
            print("[FAIL] ML prediction ran with incomplete customer data")
            return False

        print("[PASS] Agent handled incomplete customer data without crashing")
        print("[PASS] No ML prediction was made with incomplete data")

        return True

    except Exception as e:
        print(f"[FAIL] Agent crashed with exception: {type(e).__name__}: {e}")
        return False


def test_invalid_ml_tool_input():
    """
    Directly test ML tool error handling with invalid input.
    """

    print("\n" + "=" * 70)
    print("TEST 3: Invalid ML Tool Input")
    print("=" * 70)

    invalid_customer = {
        "gender": "InvalidValue",
        "tenure": "not_a_number",
        "MonthlyCharges": "invalid"
    }

    try:
        result = execute_tool(
            action="ml_prediction",
            tool_input={
                "customer_data": invalid_customer
            }
        )

        print("\n[Tool Result]")
        pprint(result)

        if not isinstance(result, dict):
            print("[FAIL] Tool did not return a dictionary")
            return False

        if not is_error(result):
            print("[FAIL] ML tool did not report an error for invalid input")
            return False

        print("[PASS] ML tool returned a structured error for invalid input")

        return True

    except Exception as e:
        print(f"[FAIL] ML tool crashed with exception: {type(e).__name__}: {e}")
        return False


def test_invalid_graph_tool_input():
    """
    Directly test Neo4j tool with no valid query parameters.
    """

    print("\n" + "=" * 70)
    print("TEST 4: Invalid Graph Tool Input")
    print("=" * 70)

    try:
        result = execute_tool(
            action="graph_query",
            tool_input={}
        )

        print("\n[Tool Result]")
        pprint(result)

        if not isinstance(result, dict):
            print("[FAIL] Tool did not return a dictionary")
            return False

        if not is_error(result):
            print("[FAIL] Graph tool did not report an error for empty input")
            return False

        print("[PASS] Graph tool returned a structured error for empty input")

        return True

    except Exception as e:
        print(f"[FAIL] Graph tool crashed with exception: {type(e).__name__}: {e}")
        return False


def test_invalid_vector_tool_input():
    """
    Directly test vector search with invalid query input.
    """

    print("\n" + "=" * 70)
    print("TEST 5: Invalid Vector Tool Input")
    print("=" * 70)

    try:
        result = execute_tool(
            action="vector_search",
            tool_input={
                "query": "",
                "top_k": 3
            }
        )

        print("\n[Tool Result]")
        pprint(result)

        if not isinstance(result, dict):
            print("[FAIL] Tool did not return a dictionary")
            return False

        if not is_error(result):
            print("[FAIL] Vector tool did not report an error for empty query")
            return False

        print("[PASS] Vector tool returned a structured error for empty query")

        return True

    except Exception as e:
        print(f"[FAIL] Vector tool crashed with exception: {type(e).__name__}: {e}")
        return False


def test_agent_handles_graph_failure():
    """
    Test that the agent handles a Neo4j failure during execution
    without crashing or repeating the failed graph tool.
    """

    from unittest.mock import patch

    print("\n" + "=" * 70)
    print("TEST 6: Agent Handles Graph Execution Failure")
    print("=" * 70)

    customer = {
        "gender": "Male",
        "SeniorCitizen": 0,
        "Partner": "Yes",
        "Dependents": "No",
        "tenure": 1,
        "PhoneService": "Yes",
        "MultipleLines": "No",
        "InternetService": "DSL",
        "OnlineSecurity": "No",
        "OnlineBackup": "Yes",
        "DeviceProtection": "No",
        "TechSupport": "No",
        "StreamingTV": "No",
        "StreamingMovies": "No",
        "Contract": "Month-to-month",
        "PaperlessBilling": "Yes",
        "PaymentMethod": "Electronic check",
        "MonthlyCharges": 29.85,
        "TotalCharges": 29.85
    }

    from src.agent.tools import execute_tool as real_execute

    def simulated_execute(*args, **kwargs):
        action = kwargs.get("action")

        if action == "graph_query":
            return {
                "success": True,
                "tool": "graph_query",
                "results": {
                    "success": False,
                    "query_type": "connection",
                    "error": "Simulated Neo4j failure"
                }
            }

        return real_execute(*args, **kwargs)

    try:
        with patch(
            "src.agent.graph.execute_tool",
            side_effect=simulated_execute
        ):
            result = run_agent(
                user_query=(
                    "Analyze this customer churn risk, retrieve relevant "
                    "retention guidelines, and identify suitable retention offers."
                ),
                customer_data=customer
            )

        print("\n[Agent Result]")
        pprint(result)

        if not isinstance(result, dict):
            print("[FAIL] Agent did not return a dictionary")
            return False

        if not str(result.get("final_answer", "")).strip():
            print("[FAIL] Agent returned an empty final answer")
            return False

        graph_calls = [
            item for item in result.get("tool_results", [])
            if item.get("action") == "graph_query"
        ]

        if len(graph_calls) != 1:
            print(f"[FAIL] Expected one Graph call, got {len(graph_calls)}")
            return False

        if not any(
            "Simulated Neo4j failure" in str(error)
            for error in result.get("errors", [])
        ):
            print("[FAIL] Agent did not record the simulated Graph failure")
            return False

        print("[PASS] Agent completed without crashing")
        print("[PASS] Graph failure was recorded")
        print("[PASS] Graph was not repeated")

        return True

    except Exception as e:
        print(f"[FAIL] Agent crashed: {type(e).__name__}: {e}")
        return False

def main():
    print("\n" + "=" * 70)
    print("CUSTOMER CHURN RETENTION AGENT - ERROR HANDLING TESTS")
    print("=" * 70)

    tests = [
    ("Missing Customer Data", test_missing_customer_data),
    ("Incomplete Customer Data", test_incomplete_customer_data),
    ("Invalid ML Tool Input", test_invalid_ml_tool_input),
    ("Invalid Graph Tool Input", test_invalid_graph_tool_input),
    ("Invalid Vector Tool Input", test_invalid_vector_tool_input),
    ("Agent Handles Graph Failure", test_agent_handles_graph_failure),
]

    passed = 0
    failed = 0

    for name, test_function in tests:
        try:
            success = test_function()

            if success:
                passed += 1
            else:
                failed += 1

        except Exception as e:
            failed += 1
            print(f"[FAIL] Unexpected test runner error: {type(e).__name__}: {e}")

    print("\n" + "=" * 70)
    print("ERROR HANDLING TEST SUMMARY")
    print("=" * 70)

    print(f"Passed: {passed}/{len(tests)}")
    print(f"Failed: {failed}/{len(tests)}")

    if failed == 0:
        print("\nALL ERROR HANDLING TESTS PASSED")
        print("The agent and tools handled invalid inputs without crashing.")
        return 0

    print("\nERROR HANDLING TESTS FAILED")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
