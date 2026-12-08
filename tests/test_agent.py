import json

import src.agent.graph as graph


class FakeLLM:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)
        item = self.script[min(len(self.calls) - 1, len(self.script) - 1)]
        content = item if isinstance(item, str) else json.dumps(item)
        return type("Response", (), {"content": content})()


def action(name, **tool_input):
    return {
        "action": name,
        "reason": "test reason",
        "tool_input": tool_input,
    }


def ok_ml():
    return {
        "success": True,
        "tool": "ml_prediction",
        "result": {
            "success": True,
            "prediction": "Yes",
            "churn_probability": 0.7952,
            "risk_level": "High",
        },
    }


def ok_vector():
    return {
        "success": True,
        "tool": "vector_search",
        "result": {
            "success": True,
            "results": [
                {
                    "document": "Use a calm tone.",
                    "source": "service_guidelines.md",
                }
            ],
        },
    }


def ok_graph():
    return {
        "success": True,
        "tool": "graph_query",
        "results": {
            "success": True,
            "offers": [
                {
                    "name": "Retention Communication",
                    "description": "Send a short message.",
                }
            ],
        },
    }


def install(monkeypatch, script, dispatcher):
    fake = FakeLLM(script)
    monkeypatch.setattr(graph, "get_llm", lambda: fake)
    monkeypatch.setattr(graph, "execute_tool", dispatcher)
    return fake


def test_full_run_uses_llm_order_and_keeps_messages(monkeypatch, high):
    replies = {
        "ml_prediction": ok_ml(),
        "graph_query": ok_graph(),
        "vector_search": ok_vector(),
    }
    calls = []

    def dispatcher(action, **kwargs):
        calls.append(action)
        return replies[action]

    install(
        monkeypatch,
        [
            action("ml_prediction"),
            action("graph_query"),
            action("vector_search"),
            action("final"),
        ],
        dispatcher,
    )

    result = graph.run_agent("Analyze this customer churn risk.", high)
    answer = result["final_answer"]

    assert calls == ["ml_prediction", "graph_query", "vector_search"]
    assert "79.52%" in answer
    assert "Retention Communication" in answer
    assert result["messages"]
    assert not result["errors"]


def test_invented_explanation_is_dropped(monkeypatch, high):
    monkeypatch.setattr(
        graph,
        "get_llm",
        lambda: FakeLLM(
            ["Offer the Platinum Bonus with a 12% churn probability."]
        ),
    )
    state = {
        "user_query": "Analyze this customer churn risk.",
        "customer_data": dict(high),
        "iteration": 1,
        "tool_results": [
            {"iteration": 0, "action": "ml_prediction", "result": ok_ml()}
        ],
        "errors": [],
    }

    result = graph.final_node(state)

    assert "Platinum Bonus" not in result["final_answer"]
    assert "12%" not in result["final_answer"]
    assert "Retention Analysis" in result["final_answer"]


def test_iteration_cap_lists_what_was_not_run(monkeypatch, high):
    install(
        monkeypatch,
        [action("vector_search", query=f"policy {index}") for index in range(5)],
        lambda action, **kwargs: ok_vector(),
    )

    result = graph.run_agent("Find retention guidance.", high)
    answer = result["final_answer"].lower()

    assert len(
        [
            item
            for item in result["logs"]
            if item.get("node") == "tool"
        ]
    ) == graph.MAX_ITERATIONS
    assert "tools not run" in answer


def test_failed_tool_is_reported(monkeypatch, high):
    failure = {
        "success": False,
        "tool": "graph_query",
        "error": "Neo4j is unavailable.",
        "results": {"success": False, "error": "Neo4j is unavailable."},
    }
    install(
        monkeypatch,
        [action("ml_prediction"), action("graph_query"), action("final")],
        lambda action, **kwargs: ok_ml()
        if action == "ml_prediction"
        else failure,
    )

    result = graph.run_agent("Analyze this customer churn risk.", high)

    assert result["errors"]
    assert "Unavailable Components" in result["final_answer"]
    assert "79.52%" in result["final_answer"]
