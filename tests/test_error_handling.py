"""
Error-handling tests that assert the expected result.

Run with pytest:
    python -m pytest tests/test_error_handling.py

Or as a plain script:
    python tests/test_error_handling.py
"""

import contextlib
import os
import sys
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..")
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import src.agent.graph as agent_graph
from src.agent.graph import run_agent
from src.agent.tools import execute_tool
from src.ml.predictor import ChurnPredictor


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


@contextlib.contextmanager
def offline_llm():
    """Make the decision planner use its fallback, without Ollama."""

    def unavailable():
        raise RuntimeError("Ollama is unavailable in this test")

    original = agent_graph.get_llm
    agent_graph.get_llm = unavailable

    try:
        yield
    finally:
        agent_graph.get_llm = original


def executed_tools(result):
    """Tools that actually ran, taken from the agent logs."""

    return {
        item.get("action")
        for item in result.get("logs", [])
        if isinstance(item, dict) and "tool_output" in item
    }


# ---------------------------------------------------------------------
# Agent input problems
# ---------------------------------------------------------------------


def test_missing_customer_data():
    """An empty customer record must not run ML or crash the agent."""

    with offline_llm():
        result = run_agent(
            user_query="Predict churn risk for this customer.",
            customer_data={},
        )

    assert isinstance(result, dict)
    assert result.get("final_answer", "").strip()
    assert "ml_prediction" not in executed_tools(result)
    assert any(
        entry.get("action") == "ask_user"
        for entry in result.get("logs", [])
    )


def test_incomplete_customer_data():
    """Partial customer data must not be treated as a full prediction."""

    incomplete_customer = {
        "gender": "Male",
        "SeniorCitizen": 0,
        "Partner": "Yes",
        "tenure": 12,
        "MonthlyCharges": 50.0,
    }

    with offline_llm():
        result = run_agent(
            user_query="Analyze this customer.",
            customer_data=incomplete_customer,
        )

    assert result.get("final_answer", "").strip()
    assert "ml_prediction" not in executed_tools(result)


def test_run_agent_rejects_bad_arguments():
    """An empty query or a non-dict customer is a clear ValueError."""

    for query, customer in (
        ("", {}),
        ("   ", {}),
        ("hello", ["not", "a", "dict"]),
    ):
        try:
            run_agent(user_query=query, customer_data=customer)
        except ValueError:
            continue

        raise AssertionError(
            f"run_agent accepted query={query!r}, customer={customer!r}"
        )


# ---------------------------------------------------------------------
# Invalid predictor input (TEST_PLAN UT-02 .. UT-06, UT-08)
# ---------------------------------------------------------------------


def test_missing_ml_field_is_reported():
    customer = dict(HIGH_RISK_CUSTOMER)
    del customer["tenure"]

    result = ChurnPredictor().predict(customer)

    assert result["success"] is False
    assert "tenure" in result.get("missing_fields", [])


def test_non_numeric_field_is_invalid():
    customer = dict(HIGH_RISK_CUSTOMER)
    customer["tenure"] = "abc"
    customer["TotalCharges"] = " "

    result = ChurnPredictor().predict(customer)

    assert result["success"] is False
    assert "tenure" in result.get("invalid_fields", [])
    assert "TotalCharges" in result.get("invalid_fields", [])


def test_unknown_category_is_rejected():
    customer = dict(HIGH_RISK_CUSTOMER)
    customer["gender"] = "Robot"
    customer["Contract"] = "Forever"

    result = ChurnPredictor().predict(customer)

    assert result["success"] is False
    assert "gender" in result.get("invalid_fields", [])
    assert "Contract" in result.get("invalid_fields", [])


def test_out_of_range_numbers_are_rejected():
    customer = dict(HIGH_RISK_CUSTOMER)
    customer["tenure"] = -5
    customer["MonthlyCharges"] = -100
    customer["SeniorCitizen"] = 7

    result = ChurnPredictor().predict(customer)

    assert result["success"] is False
    assert {
        "tenure",
        "MonthlyCharges",
        "SeniorCitizen",
    } <= set(result.get("invalid_fields", []))


def test_null_category_is_rejected():
    customer = dict(HIGH_RISK_CUSTOMER)
    customer["gender"] = None
    customer["Contract"] = ""

    result = ChurnPredictor().predict(customer)

    assert result["success"] is False
    assert "gender" in result.get("invalid_fields", [])
    assert "Contract" in result.get("invalid_fields", [])


def test_missing_model_file_returns_an_error():
    result = ChurnPredictor(
        model_path=Path(PROJECT_ROOT) / "models" / "does-not-exist.joblib"
    ).predict({})

    assert result["success"] is False
    assert "not found" in result["error"].lower()


# ---------------------------------------------------------------------
# Invalid tool input (TEST_PLAN UT-09, UT-14, UT-15)
# ---------------------------------------------------------------------


def test_invalid_ml_tool_input():
    """A failed prediction is reported as a failure by both layers."""

    result = execute_tool(
        action="ml_prediction",
        customer_data={"gender": "InvalidValue"},
    )

    assert result["success"] is False
    assert result["result"]["success"] is False
    assert result["result"].get("error")


def test_invalid_graph_tool_input():
    result = execute_tool(action="graph_query", tool_input={})

    assert result["success"] is False
    assert result.get("error")


def test_invalid_vector_tool_input():
    empty_query = execute_tool(
        action="vector_search",
        tool_input={"query": "", "top_k": 3},
    )
    bad_top_k = execute_tool(
        action="vector_search",
        query="policy",
        top_k="3",
    )

    assert empty_query["success"] is False
    assert empty_query.get("error")
    assert bad_top_k["success"] is False
    assert bad_top_k.get("error")


def test_unknown_tool_action_is_rejected():
    result = execute_tool("bogus_action")

    assert result["success"] is False
    assert result.get("error")


# ---------------------------------------------------------------------
# Final answer facts and summary filter
# ---------------------------------------------------------------------


def test_summary_check_rejects_invented_text():
    """A summary with invented values or offers is not shown."""

    from src.agent.answer import build_final_facts, summary_problem

    facts = build_final_facts(
        {
            "user_query": "Predict churn and recommend offers.",
            "customer_data": {},
            "iteration": 2,
            "tool_results": [
                {
                    "action": "ml_prediction",
                    "tool_input": {},
                    "result": {
                        "success": True,
                        "tool": "ml_prediction",
                        "result": {
                            "success": True,
                            "prediction": "Yes",
                            "churn_probability": 0.7952,
                            "risk_level": "High",
                        },
                    },
                },
                {
                    "action": "graph_query",
                    "tool_input": {},
                    "result": {
                        "success": True,
                        "tool": "graph_query",
                        "results": {
                            "success": True,
                            "offers": [
                                {
                                    "name": "Retention Communication",
                                    "description": "Send a message.",
                                }
                            ],
                        },
                    },
                },
            ],
        }
    )

    for text in (
        "The customer will definitely churn and qualifies for a free phone.",
        "The probability is 0.8 so the customer is Low risk.",
        "We offer a fifty percent discount.",
        "Offer the Platinum Bonus with a 12% churn probability.",
        "The customer is at Medium risk.",
        '{"action": "final", "reason": "scripted"}',
    ):
        assert summary_problem(text, facts), text


def test_summary_check_accepts_grounded_prose():
    from src.agent.answer import build_final_facts, summary_problem

    facts = build_final_facts(
        {
            "user_query": "Predict churn for this customer.",
            "customer_data": {},
            "iteration": 1,
            "tool_results": [
                {
                    "action": "ml_prediction",
                    "tool_input": {},
                    "result": {
                        "success": True,
                        "tool": "ml_prediction",
                        "result": {
                            "success": True,
                            "prediction": "Yes",
                            "churn_probability": 0.7952,
                            "risk_level": "High",
                        },
                    },
                }
            ],
        }
    )

    assert summary_problem(
        "The available service details may guide the next conversation.",
        facts,
    ) is None
    assert summary_problem(
        "The churn probability is 79.52% and the risk is High.",
        facts,
    ) is None


def test_final_facts_show_tool_values_and_the_fixed_notice():
    from src.agent.answer import FINAL_NOTICE, build_final_facts

    state = {
        "user_query": "Predict churn and recommend offers.",
        "customer_data": {"Contract": "Month-to-month"},
        "iteration": 2,
        "tool_results": [
            {
                "action": "ml_prediction",
                "tool_input": {},
                "result": {
                    "success": True,
                    "tool": "ml_prediction",
                    "result": {
                        "success": True,
                        "prediction": "Yes",
                        "churn_probability": 0.7952,
                        "risk_level": "High",
                    },
                },
            },
            {
                "action": "graph_query",
                "tool_input": {"risk_level": "High"},
                "result": {
                    "success": True,
                    "tool": "graph_query",
                    "results": {
                        "success": True,
                        "offers": [
                            {
                                "name": "Retention Communication",
                                "description": "Send a message.",
                            }
                        ],
                    },
                },
            },
        ],
    }

    answer = build_final_facts(state)

    assert "79.52%" in answer
    assert "0.7952" in answer
    assert "High" in answer
    assert "Retention Communication: Send a message." in answer
    assert FINAL_NOTICE in answer


# ---------------------------------------------------------------------
# Agent survives a failing tool (TEST_PLAN EH-04)
# ---------------------------------------------------------------------


def test_agent_handles_graph_failure():
    """A graph failure is recorded and the agent keeps its ML result."""

    from src.agent.tools import execute_tool as real_execute

    def simulated_execute(*args, **kwargs):
        action = kwargs.get("action")

        if action == "graph_query":
            return {
                "success": False,
                "tool": "graph_query",
                "results": {
                    "success": False,
                    "query_type": "connection",
                    "error": "Simulated Neo4j failure",
                },
                "error": "Simulated Neo4j failure",
            }

        return real_execute(*args, **kwargs)

    with offline_llm(), patch(
        "src.agent.graph.execute_tool",
        side_effect=simulated_execute,
    ):
        result = run_agent(
            user_query=(
                "Analyze this customer churn risk, retrieve relevant "
                "retention guidelines, and identify suitable offers."
            ),
            customer_data=HIGH_RISK_CUSTOMER,
        )

    assert result.get("final_answer", "").strip()
    assert "79.52%" in result["final_answer"]

    graph_calls = [
        item for item in result.get("tool_results", [])
        if item.get("action") == "graph_query"
    ]

    assert len(graph_calls) == 1
    assert any(
        "Simulated Neo4j failure" in str(error)
        for error in result.get("errors", [])
    )


# ---------------------------------------------------------------------
# Plain-script runner
# ---------------------------------------------------------------------


def main():
    tests = [
        (name, value)
        for name, value in sorted(globals().items())
        if name.startswith("test_") and callable(value)
    ]

    passed = 0

    for name, test in tests:
        try:
            test()
        except AssertionError:
            print(f"[FAIL] {name}")
        else:
            print(f"[PASS] {name}")
            passed += 1

    print(f"\nPassed: {passed}/{len(tests)}")

    return 0 if passed == len(tests) else 1


if __name__ == "__main__":
    raise SystemExit(main())
