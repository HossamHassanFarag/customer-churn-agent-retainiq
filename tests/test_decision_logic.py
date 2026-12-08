import json

import pytest

import src.agent.graph as graph
from src.agent.graph import decision_node


class FakeLLM:
    def __init__(self, action, tool_input=None):
        self.action = action
        self.tool_input = tool_input or {}

    def invoke(self, messages):
        return type(
            "Response",
            (),
            {
                "content": json.dumps(
                    {
                        "action": self.action,
                        "reason": "test reason",
                        "tool_input": self.tool_input,
                    }
                )
            },
        )()


def state(query, customer, done=(), iteration=None):
    return {
        "user_query": query,
        "customer_data": dict(customer),
        "iteration": len(done) if iteration is None else iteration,
        "messages": [],
        "tool_results": list(done),
        "errors": [],
        "logs": [],
    }


def tool_record(action, tool_input=None, success=True):
    if action == "ml_prediction":
        payload = {
            "success": True,
            "prediction": "Yes",
            "churn_probability": 0.7952,
            "risk_level": "High",
        }
    elif action == "graph_query":
        payload = {"success": True, "offers": []}
    else:
        payload = {"success": True, "results": []}

    return {
        "iteration": 0,
        "action": action,
        "tool_input": tool_input or {},
        "result": {
            "success": success,
            "tool": action,
            "result": payload,
            "results": payload,
        },
    }


def decide(monkeypatch, llm_action, agent_state, tool_input=None):
    monkeypatch.setattr(
        graph, "get_llm", lambda: FakeLLM(llm_action, tool_input)
    )
    result = decision_node(agent_state)
    return result["selected_action"], result["tool_input"]


def test_llm_vector_choice_is_respected(monkeypatch, high):
    action, _ = decide(
        monkeypatch,
        "vector_search",
        state("What are the retention policies?", high),
        {"query": "retention policy"},
    )

    assert action == "vector_search"


def test_llm_final_after_one_tool_is_respected(monkeypatch, high):
    done = [tool_record("vector_search", {"query": "policy", "top_k": 3})]

    action, _ = decide(
        monkeypatch,
        "final",
        state("What are the retention policies?", high, done),
    )

    assert action == "final"


def test_identical_repeat_is_blocked_but_new_input_is_allowed(monkeypatch, high):
    done = [tool_record("vector_search", {"query": "policy", "top_k": 3})]
    agent_state = state("Compare retention guidance", high, done)

    repeat, repeat_input = decide(
        monkeypatch,
        "vector_search",
        agent_state,
        {"query": "policy", "top_k": 3},
    )
    fresh, tool_input = decide(
        monkeypatch,
        "vector_search",
        agent_state,
        {"query": "service guidelines", "top_k": 3},
    )

    assert not (
        repeat == "vector_search"
        and repeat_input.get("query") == "policy"
    )
    assert fresh == "vector_search"
    assert tool_input["query"] == "service guidelines"


def test_greeting_and_off_topic_need_no_tool(monkeypatch, high):
    greeting, _ = decide(
        monkeypatch, "vector_search", state("hello, how are you?", high)
    )
    off_topic, _ = decide(
        monkeypatch,
        "graph_query",
        state("What is the capital of France?", {}),
        {"risk_level": "High"},
    )

    assert greeting == "final"
    assert off_topic == "final"


def test_missing_customer_data_asks_the_user(monkeypatch):
    action, _ = decide(
        monkeypatch, "final", state("Predict churn risk.", {})
    )

    assert action == "ask_user"


def test_policy_question_is_not_asked_for_customer_fields(monkeypatch):
    action, _ = decide(
        monkeypatch,
        "ask_user",
        state("How should I talk to a medium risk customer?", {}),
        {"question": "Which contract?"},
    )

    assert action == "vector_search"


def test_graph_risk_comes_from_ml_and_keeps_contract(monkeypatch, high):
    done = [tool_record("ml_prediction")]

    action, tool_input = decide(
        monkeypatch,
        "graph_query",
        state("Recommend offers for this customer.", high, done),
        {"risk_level": "Low", "contract": "Month-to-month"},
    )

    assert action == "graph_query"
    assert tool_input["risk_level"] == "High"
    assert tool_input["contract"] == high["Contract"]


def test_monthly_bill_is_not_a_month_to_month_contract():
    agent_state = state("Why is the monthly bill so high?", {})

    assert graph.build_graph_input(
        agent_state, {"contract": "Month-to-month"}
    ) is None


def test_iteration_cap_ends_the_workflow(monkeypatch, high):
    action, _ = decide(
        monkeypatch,
        "vector_search",
        state("Find retention guidance", high, iteration=graph.MAX_ITERATIONS),
    )

    assert action == "final"


def test_unsafe_tool_input_is_not_copied_from_the_llm(monkeypatch, high):
    action, tool_input = decide(
        monkeypatch,
        "ml_prediction",
        state("Analyze this customer churn risk.", high),
        {"customer_data": {"tenure": 999}},
    )

    assert action == "ml_prediction"
    assert tool_input["customer_data"]["tenure"] == high["tenure"]


def test_invalid_llm_action_uses_a_safe_fallback(monkeypatch, high):
    action, _ = decide(
        monkeypatch, "delete_everything", state("Analyze this customer.", high)
    )

    assert action in graph.VALID_ACTIONS


def test_final_without_evidence_runs_a_tool(monkeypatch, high):
    action, _ = decide(
        monkeypatch,
        "final",
        state("What should we do for this low-risk customer?", high),
    )

    assert action == "vector_search"


def test_final_for_a_greeting_stays_final(monkeypatch, high):
    action, _ = decide(
        monkeypatch, "final", state("hello, how are you?", high)
    )

    assert action == "final"
