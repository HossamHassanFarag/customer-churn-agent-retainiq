import json

import pytest

import src.agent.graph as graph
from src.agent.graph import run_agent
from src.agent.tools import execute_tool, run_ml_tool


class FakeLLM:
    def invoke(self, messages):
        return type(
            "Response",
            (),
            {
                "content": json.dumps(
                    {
                        "action": "final",
                        "reason": "test reason",
                        "tool_input": {},
                    }
                )
            },
        )()


@pytest.fixture(autouse=True)
def no_live_llm(monkeypatch):
    monkeypatch.setattr(graph, "get_llm", lambda: FakeLLM())


def test_missing_customer_data_asks_instead_of_running_ml():
    result = run_agent("Predict churn risk for this customer.", {})

    assert "ml_prediction" not in [
        item.get("action")
        for item in result["logs"]
        if item.get("node") == "tool"
    ]
    assert "tenure" in result["final_answer"]
    assert any(
        item.get("action") == "ask_user" for item in result["logs"]
    )


def test_incomplete_customer_data_is_not_predicted(high):
    customer = {"gender": "Male", "tenure": 12}

    result = run_agent("Analyze this customer.", customer)

    assert "ml_prediction" not in [
        item.get("action")
        for item in result["logs"]
        if item.get("node") == "tool"
    ]


def test_invalid_ml_input_reports_failure():
    result = execute_tool(
        action="ml_prediction",
        tool_input={"customer_data": {"gender": "Robot"}},
    )

    assert result["success"] is False


def test_ml_outer_status_matches_the_inner_result():
    result = run_ml_tool({"gender": "Male"})

    assert result["success"] is False
    assert result["result"]["success"] is False


def test_empty_graph_input_is_an_error():
    result = execute_tool(action="graph_query", tool_input={})

    assert result["success"] is False


def test_empty_vector_query_is_an_error():
    result = execute_tool(
        action="vector_search",
        tool_input={"query": "   ", "top_k": 3},
    )

    assert result["success"] is False


def test_unknown_tool_is_an_error():
    result = execute_tool("bogus_action")

    assert result["success"] is False


@pytest.mark.parametrize("top_k", ["3", 3.5, None])
def test_invalid_top_k_is_an_error(top_k):
    result = execute_tool(
        action="vector_search",
        tool_input={"query": "policy", "top_k": top_k},
    )

    assert result["success"] is False
