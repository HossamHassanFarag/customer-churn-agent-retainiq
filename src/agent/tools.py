from typing import Any

from src.ml.predictor import ChurnPredictor, apply_overrides
from src.vector.retriever import RetentionRetriever
from src.graph.queries import GraphQueryTool


# ============================================================
# TOOL INSTANCES
# ============================================================

ml_predictor = ChurnPredictor()
vector_retriever = RetentionRetriever()

# The Neo4j connection is opened on first use, so importing this module
# never fails when Neo4j is stopped or .env is missing.
graph_tool: GraphQueryTool | None = None


def _get_graph_tool() -> GraphQueryTool:
    global graph_tool

    if graph_tool is None:
        graph_tool = GraphQueryTool()

    return graph_tool


# ============================================================
# ML TOOL
# ============================================================

def run_ml_tool(
    customer_data: dict[str, Any],
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    try:
        if not isinstance(customer_data, dict):
            return {
                "success": False,
                "tool": "ml_prediction",
                "error": "customer_data must be a dictionary.",
            }

        customer, unknown = apply_overrides(customer_data, overrides)

        if unknown:
            result = {
                "success": False,
                "error": "Scenario change could not be applied.",
                "invalid_fields": unknown,
            }
            return {
                "success": False,
                "tool": "ml_prediction",
                "result": result,
            }

        result = ml_predictor.predict(customer)

        return {
            # The outer status must match the inner prediction status,
            # so a failed prediction is never reported as a success.
            "success": result.get("success") is True,
            "tool": "ml_prediction",
            "result": result,
        }

    except Exception as e:
        return {
            "success": False,
            "tool": "ml_prediction",
            "error": str(e),
        }


# ============================================================
# VECTOR TOOL
# ============================================================

def run_vector_tool(
    query: str,
    top_k: int = 3,
) -> dict[str, Any]:
    try:
        if not isinstance(query, str):
            return {
                "success": False,
                "tool": "vector_search",
                "error": "Vector search query must be a string.",
            }

        query = query.strip()

        if not query:
            return {
                "success": False,
                "tool": "vector_search",
                "error": "Vector search query cannot be empty.",
            }

        if not isinstance(top_k, int) or isinstance(top_k, bool):
            return {
                "success": False,
                "tool": "vector_search",
                "error": "top_k must be an integer.",
            }

        result = vector_retriever.search(
            query=query,
            top_k=top_k,
        )

        return {
            "success": result.get("success") is True,
            "tool": "vector_search",
            "result": result,
        }

    except Exception as e:
        return {
            "success": False,
            "tool": "vector_search",
            "error": str(e),
        }


# ============================================================
# GRAPH TOOL
# ============================================================

def run_graph_tool(
    risk_level: str | None = None,
    service: str | None = None,
    contract: str | None = None,
    contracts: list[str] | None = None,
    customer_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    try:

        if risk_level or service or contract or contracts:

            try:
                tool = _get_graph_tool()

            except Exception as e:
                # Report a failed tool so the agent records the error and
                # carries on with the remaining tools.
                return {
                    "success": False,
                    "tool": "graph_query",
                    "results": {
                        "success": False,
                        "query_type": "connection",
                        "error": f"Neo4j is unavailable: {e}",
                    },
                    "error": f"Neo4j is unavailable: {e}",
                }

        if risk_level and not (contracts or service):
            result = tool.get_eligible_offers(
                risk_level,
                contract=contract,
                customer_data=customer_data,
            )

        elif service or contract or contracts:
            result = tool.get_related_offers(
                service=service,
                contract=contract,
                contracts=contracts,
                customer_data=customer_data,
            )

        else:
            return {
                "success": False,
                "tool": "graph_query",
                "error": (
                    "Graph query requires risk_level, "
                    "service, or contract."
                ),
            }

        return {
            "success": result.get("success") is True,
            "tool": "graph_query",
            "results": result,
            "error": result.get("error"),
        }

    except Exception as e:
        return {
            "success": False,
            "tool": "graph_query",
            "error": str(e),
        }


# ============================================================
# TOOL EXECUTOR
# ============================================================

def execute_tool(
    action: str,
    tool_input: dict[str, Any] | None = None,
    customer_data: dict[str, Any] | None = None,
    query: str | None = None,
    top_k: int = 3,
    risk_level: str | None = None,
    service: str | None = None,
    contract: str | None = None,
    contracts: list[str] | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run one tool. Inputs are the same whether passed directly or as
    a ``tool_input`` dictionary."""

    try:
        if isinstance(tool_input, dict):
            customer_data = (
                customer_data
                if customer_data is not None
                else tool_input.get("customer_data")
            )
            query = query if query is not None else tool_input.get("query")
            top_k = tool_input.get("top_k", top_k)
            risk_level = (
                risk_level
                if risk_level is not None
                else tool_input.get("risk_level")
            )
            service = (
                service
                if service is not None
                else tool_input.get("service")
            )
            contract = (
                contract
                if contract is not None
                else tool_input.get("contract")
            )
            contracts = (
                contracts
                if contracts is not None
                else tool_input.get("contracts")
            )
            overrides = (
                overrides
                if overrides is not None
                else tool_input.get("overrides")
            )

        if action == "ml_prediction":

            if not isinstance(customer_data, dict):
                return {
                    "success": False,
                    "tool": "ml_prediction",
                    "error": (
                        "customer_data must be provided "
                        "as a dictionary."
                    ),
                }

            return run_ml_tool(customer_data, overrides=overrides)

        if action == "vector_search":

            if not isinstance(query, str):
                return {
                    "success": False,
                    "tool": "vector_search",
                    "error": "Vector search requires a string query.",
                }

            return run_vector_tool(query=query, top_k=top_k)

        if action == "graph_query":
            return run_graph_tool(
                risk_level=risk_level,
                service=service,
                contract=contract,
                contracts=contracts,
                customer_data=customer_data,
            )

        return {
            "success": False,
            "tool": action,
            "error": f"Unknown action: {action}",
        }

    except Exception as e:

        return {
            "success": False,
            "tool": action,
            "error": f"Tool execution error: {str(e)}",
        }
