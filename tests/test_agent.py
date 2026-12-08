import os
import sys
from typing import Any


# ---------------------------------------------------------
# Project root
# ---------------------------------------------------------
PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..")
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


from src.agent.graph import run_agent


# ---------------------------------------------------------
# Test customers
# ---------------------------------------------------------

HIGH_RISK_CUSTOMER = {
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
    "TotalCharges": 29.85,
}


MEDIUM_RISK_CUSTOMER = {
    "gender": "Female",
    "SeniorCitizen": 0,
    "Partner": "No",
    "Dependents": "No",
    "tenure": 24,
    "PhoneService": "Yes",
    "MultipleLines": "No",
    "InternetService": "Fiber optic",
    "OnlineSecurity": "No",
    "OnlineBackup": "Yes",
    "DeviceProtection": "Yes",
    "TechSupport": "No",
    "StreamingTV": "Yes",
    "StreamingMovies": "Yes",
    "Contract": "One year",
    "PaperlessBilling": "Yes",
    "PaymentMethod": "Bank transfer (automatic)",
    "MonthlyCharges": 85.00,
    "TotalCharges": 2040.00,
}


LOW_RISK_CUSTOMER = {
    "gender": "Female",
    "SeniorCitizen": 0,
    "Partner": "Yes",
    "Dependents": "Yes",
    "tenure": 60,
    "PhoneService": "Yes",
    "MultipleLines": "No",
    "InternetService": "DSL",
    "OnlineSecurity": "Yes",
    "OnlineBackup": "Yes",
    "DeviceProtection": "Yes",
    "TechSupport": "Yes",
    "StreamingTV": "No",
    "StreamingMovies": "No",
    "Contract": "Two year",
    "PaperlessBilling": "No",
    "PaymentMethod": "Bank transfer (automatic)",
    "MonthlyCharges": 45.00,
    "TotalCharges": 2700.00,
}


# ---------------------------------------------------------
# Helpers
# ---------------------------------------------------------

def print_separator():
    print("=" * 70)


def get_tool_names(result: dict[str, Any]) -> list[str]:
    """
    Extract successfully executed tool names from the agent logs.

    The agent logs contain entries such as:
        {
            "iteration": 0,
            "action": "ml_prediction",
            "tool_output": {...}
        }

    We use logs because the final AgentState returned by run_agent()
    may not expose tool_results directly.
    """

    names = []

    logs = result.get("logs", [])

    if not isinstance(logs, list):
        return names

    for item in logs:
        if not isinstance(item, dict):
            continue

        action = item.get("action")

        if action in {
            "ml_prediction",
            "graph_query",
            "vector_search",
        }:
            # Only count entries that actually contain tool output.
            if "tool_output" in item:
                if action not in names:
                    names.append(action)

    return names


def get_iteration_count(result: dict[str, Any]) -> int:
    """
    Count tool execution iterations from logs.
    """

    logs = result.get("logs", [])

    if not isinstance(logs, list):
        return 0

    tool_iterations = set()

    for item in logs:
        if not isinstance(item, dict):
            continue

        action = item.get("action")

        if action in {
            "ml_prediction",
            "graph_query",
            "vector_search",
        }:
            iteration = item.get("iteration")

            if iteration is not None:
                tool_iterations.add(iteration)

    return len(tool_iterations)


def validate_result(
    result: dict[str, Any],
    expected_tools: set[str],
    expected_any: set[str] | None = None,
) -> bool:
    """
    Validate the final agent result.

    Checks:
    - final answer exists
    - no errors
    - required tools executed
    - iteration count is within the required maximum
    """

    if not isinstance(result, dict):
        print("[FAIL] Agent result is not a dictionary.")
        return False

    final_answer = result.get("final_answer")

    if not final_answer:
        print("[FAIL] final_answer is missing.")
        return False

    errors = result.get("errors", [])

    if errors:
        print("[FAIL] Agent returned errors:")

        if isinstance(errors, list):
            for error in errors:
                print(f"       {error}")
        else:
            print(f"       {errors}")

        return False

    actual_tools = set(get_tool_names(result))

    missing_tools = expected_tools - actual_tools

    if missing_tools:
        print(
            "[FAIL] Missing required tools: "
            + ", ".join(sorted(missing_tools))
        )

        print(
            "[INFO] Tools executed: "
            + (
                ", ".join(sorted(actual_tools))
                if actual_tools
                else "None"
            )
        )

        return False

    if expected_any and not (expected_any & actual_tools):
        print(
            "[FAIL] None of the alternative evidence tools ran: "
            + ", ".join(sorted(expected_any))
        )
        return False

    iteration_count = get_iteration_count(result)

    if iteration_count > 5:
        print(
            f"[FAIL] Maximum iteration limit exceeded: "
            f"{iteration_count}"
        )
        return False

    print("[PASS] final_answer exists")
    print("[PASS] No agent errors")
    print(
        "[PASS] Required tools executed: "
        + ", ".join(sorted(actual_tools))
    )
    print(
        f"[PASS] Iteration limit respected: "
        f"{iteration_count}/5"
    )

    return True


# ---------------------------------------------------------
# Individual test
# ---------------------------------------------------------

def run_test(
    test_name: str,
    user_query: str,
    customer_data: dict[str, Any],
    expected_tools: set[str],
    expected_any: set[str] | None = None,
) -> bool:

    print_separator()
    print(f"TEST: {test_name}")
    print_separator()

    try:
        result = run_agent(
            user_query=user_query,
            customer_data=customer_data,
        )

        print("\n[Agent] Final answer:")
        print(result.get("final_answer", ""))

        tool_names = get_tool_names(result)

        print("\n[Agent] Tools executed:")
        print(
            ", ".join(tool_names)
            if tool_names
            else "None"
        )

        print("\n[Agent] Errors:")
        print(result.get("errors", []))

        passed = validate_result(
            result=result,
            expected_tools=expected_tools,
            expected_any=expected_any,
        )

        return passed

    except Exception as exc:
        print("[FAIL] Agent crashed:")
        print(f"       {type(exc).__name__}: {exc}")
        return False


# ---------------------------------------------------------
# Main
# ---------------------------------------------------------

def main():
    print()
    print("=" * 70)
    print("CUSTOMER CHURN RETENTION AGENT - TEST SUITE")
    print("=" * 70)

    results = []

    # -----------------------------------------------------
    # Test 1: High risk
    # -----------------------------------------------------
    results.append(
        run_test(
            test_name="High Risk Customer",
            user_query=(
                "Predict churn risk and recommend suitable retention actions "
                "for this customer."
            ),
            customer_data=HIGH_RISK_CUSTOMER,
            expected_tools={"ml_prediction"},
            expected_any={"graph_query", "vector_search"},
        )
    )

    # -----------------------------------------------------
    # Test 2: Medium risk
    # -----------------------------------------------------
    results.append(
        run_test(
            test_name="Medium Risk Customer",
            user_query=(
                "Analyze this customer's churn risk and provide retention "
                "guidance."
            ),
            customer_data=MEDIUM_RISK_CUSTOMER,
            expected_tools={"ml_prediction"},
            expected_any={"graph_query", "vector_search"},
        )
    )

    # -----------------------------------------------------
    # Test 3: Low risk
    # -----------------------------------------------------
    results.append(
        run_test(
            test_name="Low Risk Customer",
            user_query=(
                "Analyze this customer's churn risk and identify "
                "any relevant retention recommendations."
            ),
            customer_data=LOW_RISK_CUSTOMER,
            expected_tools={"ml_prediction"},
            expected_any={"graph_query", "vector_search"},
        )
    )

    # -----------------------------------------------------
    # Summary
    # -----------------------------------------------------
    print()
    print_separator()
    print("TEST SUMMARY")
    print_separator()

    passed = sum(results)
    total = len(results)

    print(f"Passed: {passed}/{total}")
    print(f"Failed: {total - passed}/{total}")

    if passed == total:
        print("\nALL TESTS PASSED")
        print(
            "The Customer Churn Retention Agent passed "
            "all three scenarios."
        )
        return 0

    print("\nSOME TESTS FAILED")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
