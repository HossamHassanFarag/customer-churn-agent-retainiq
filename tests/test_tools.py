import pytest

from src.ml.predictor import ChurnPredictor
from src.vector.retriever import RetentionRetriever
from src.graph.queries import GraphQueryTool


def test_ml_tool_success(high):
    result = ChurnPredictor().predict(high)

    assert result["success"] is True
    assert result["risk_level"] == "High"
    assert 0 <= result["churn_probability"] <= 1


def test_ml_tool_failure(high):
    customer = dict(high)
    customer["Contract"] = "Forever"
    customer["tenure"] = -1

    result = ChurnPredictor().predict(customer)

    assert result["success"] is False
    assert "Contract" in result["invalid_fields"]
    assert "tenure" in result["invalid_fields"]


def test_vector_tool_success():
    result = RetentionRetriever().search(
        "retention offers for high risk customers",
        top_k=2,
    )

    assert result["success"] is True
    assert len(result["results"]) == 2


def test_vector_tool_failure():
    result = RetentionRetriever().search("", top_k=2)

    assert result["success"] is False
    assert result["error"]


@pytest.fixture
def graph_tool():
    try:
        tool = GraphQueryTool()
    except Exception as exc:
        pytest.skip(f"Neo4j is unreachable: {exc}")

    yield tool
    tool.close()


def test_graph_tool_success(graph_tool, high):
    result = graph_tool.get_eligible_offers(
        "High",
        contract=high["Contract"],
        customer_data=high,
    )

    assert result["success"] is True
    assert isinstance(result["offers"], list)


def test_graph_tool_failure(graph_tool):
    result = graph_tool.get_eligible_offers("Extreme")

    assert result["success"] is False
    assert "risk level" in result["error"].lower()
