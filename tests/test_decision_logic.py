
"""
Offline tests for the agent's decision logic.

No Ollama, Neo4j or ChromaDB calls are made.
The real decision_node() is driven by a scripted fake LLM.

Run:
    python tests\\test_decision_logic.py
"""

import contextlib
import io
import json
import os
import sys
import types

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..")
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import src.agent.graph as agent_graph


with open(
    os.path.join(PROJECT_ROOT, "data", "sample_customers.json"),
    encoding="utf-8",
) as f:
    CUSTOMER = json.load(f)["high"]


ML_RESULT = {
    "success": True,
    "prediction": "Yes",
    "churn_probability": 0.7952,
    "risk_level": "High",
}


def tool_entry(action):
    if action == "ml_prediction":
        result = {
            "success": True,
            "tool": action,
            "result": dict(ML_RESULT),
        }
    elif action == "graph_query":
        result = {
            "success": True,
            "tool": action,
            "results": {"success": True, "offers": []},
        }
    elif action == "vector_search":
        result = {
            "success": True,
            "tool": action,
            "result": {"success": True, "results": []},
        }
    else:
        result = {"success": True, "tool": action}

    return {
        "iteration": 0,
        "action": action,
        "result": result,
    }


def decide(llm_action, test_state, tool_input=None):
    class FakeLLM:
        def invoke(self, messages):
            return types.SimpleNamespace(
                content=json.dumps({
                    "action": llm_action,
                    "reason": "scripted",
                    "tool_input": tool_input or {},
                })
            )

    agent_graph.get_llm = lambda: FakeLLM()

    with contextlib.redirect_stdout(io.StringIO()):
        output = agent_graph.decision_node(test_state)

    return output["selected_action"], output["tool_input"]


def state(
    done=(),
    data=None,
    query="test",
    iteration=None,
):
    customer_data = dict(CUSTOMER) if data is None else dict(data)

    return {
        "user_query": query,
        "customer_data": customer_data,
        "iteration": (
            len(done) if iteration is None else iteration
        ),
        "tool_results": [tool_entry(action) for action in done],
    }


CASES = [
    (
        "LLM picks ML first",
        "ml_prediction",
        state(),
        "ml_prediction",
    ),
    (
        "LLM picks Vector first (dynamic)",
        "vector_search",
        state(),
        "vector_search",
    ),
    (
        "LLM may query the graph for an explicit churn analysis",
        "graph_query",
        state(query="Analyze this customer's churn risk"),
        "graph_query",
    ),
    (
        "LLM may stop once it has enough evidence",
        "final",
        state(query="Analyze this customer's churn risk"),
        "final",
    ),
    (
        "Early stop after standalone churn prediction",
        "final",
        state(
            done=["ml_prediction"],
            query="Predict this customer's churn",
        ),
        "final",
    ),
    (
        "Vector before Graph is allowed",
        "vector_search",
        state(done=["ml_prediction"]),
        "vector_search",
    ),
    (
        "Repeated ML is blocked",
        "ml_prediction",
        state(done=["ml_prediction"]),
        "graph_query",
    ),
    (
        "Graph after ML and Vector is allowed",
        "graph_query",
        state(done=["ml_prediction", "vector_search"]),
        "graph_query",
    ),
    (
        "Repeated Graph is blocked",
        "graph_query",
        state(done=["ml_prediction", "graph_query"]),
        "vector_search",
    ),
    (
        "All tools done leads to final",
        "vector_search",
        state(
            done=[
                "ml_prediction",
                "graph_query",
                "vector_search",
            ]
        ),
        "final",
    ),
    (
        "Vector works without customer data",
        "vector_search",
        state(data={}, query="What retention guidance applies?"),
        "vector_search",
    ),
    (
        "Missing churn data triggers ask_user",
        "ask_user",
        state(
            data={},
            query="Predict this customer's churn",
        ),
        "ask_user",
    ),
    (
        "LLM may ask for a missing detail on any request",
        "ask_user",
        state(data={}, query="Which offer fits this customer?"),
        "ask_user",
    ),
    (
        "Repeated Vector leads to final when no other action exists",
        "vector_search",
        state(done=["vector_search"], data={}),
        "final",
    ),
    (
        "Iteration limit forces final",
        "vector_search",
        state(iteration=agent_graph.MAX_ITERATIONS),
        "final",
    ),
]


def main():
    passed = 0
    failed = 0

    for name, llm_action, test_state, expected in CASES:
        got, _ = decide(llm_action, test_state)
        ok = got == expected

        passed += int(ok)
        failed += int(not ok)

        print(
            f"[{'PASS' if ok else 'FAIL'}] {name}: "
            f"LLM={llm_action} -> {got}"
            + ("" if ok else f" (expected {expected})")
        )

    # The Graph risk level must come from the successful ML result.
    _, tool_input = decide(
        "graph_query",
        state(done=["ml_prediction"]),
        {"risk_level": "Low"},
    )

    ok = tool_input.get("risk_level") == "High"
    passed += int(ok)
    failed += int(not ok)

    print(
        f"[{'PASS' if ok else 'FAIL'}] "
        "Risk level comes from ML result, not the LLM"
    )

    # Customer fields must come from state, not LLM-proposed input.
    _, tool_input = decide(
        "ml_prediction",
        state(),
        {"customer_data": {"tenure": 999}},
    )

    ok = (
        tool_input.get("customer_data", {}).get("tenure")
        == CUSTOMER["tenure"]
    )

    passed += int(ok)
    failed += int(not ok)

    print(
        f"[{'PASS' if ok else 'FAIL'}] "
        "Customer fields come from state, not the LLM"
    )

    total = passed + failed

    print(f"\nPassed: {passed}/{total}")
    print(f"Failed: {failed}/{total}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
