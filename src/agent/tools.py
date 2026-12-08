from typing import Any

from src.ml.predictor import ChurnPredictor
from src.vector.retriever import RetentionRetriever
from src.graph.queries import GraphQueryTool


# ============================================================
# TOOL INSTANCES
# ============================================================

ml_predictor = ChurnPredictor()
vector_retriever = RetentionRetriever()

# The Neo4j connection is opened on first use (not at import time), so
# importing this module never fails when Neo4j is stopped or .env is
# missing. The ML and vector tools stay usable on their own.
graph_tool: GraphQueryTool | None = None


def _get_graph_tool() -> GraphQueryTool:
    global graph_tool

    if graph_tool is None:
        graph_tool = GraphQueryTool()

    return graph_tool


# ============================================================
# ML TOOL
# ============================================================

def run_ml_tool(customer_data: dict[str, Any]) -> dict[str, Any]:
    try:
        if not isinstance(customer_data, dict):
            return {
                "success": False,
                "tool": "ml_prediction",
                "error": "customer_data must be a dictionary.",
            }

        result = ml_predictor.predict(customer_data)

        return {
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

        if risk_level:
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
) -> dict[str, Any]:

    try:

        # ----------------------------------------------------
        # Normalize inputs
        # ----------------------------------------------------

        if tool_input is None:
            tool_input = {}

        # ----------------------------------------------------
        # ML prediction
        # ----------------------------------------------------

        if action == "ml_prediction":

            if customer_data is None:
                customer_data = tool_input.get("customer_data")

            if not isinstance(customer_data, dict):
                return {
                    "success": False,
                    "tool": "ml_prediction",
                    "error": (
                        "customer_data must be provided "
                        "as a dictionary."
                    ),
                }

            return run_ml_tool(customer_data)

        # ----------------------------------------------------
        # Vector search
        # ----------------------------------------------------

        elif action == "vector_search":

            if query is None:
                query = tool_input.get("query")

            if "top_k" in tool_input:
                top_k = tool_input.get("top_k", top_k)

            if not isinstance(top_k, int) or isinstance(top_k, bool):
                return {
                    "success": False,
                    "tool": "vector_search",
                    "error": "top_k must be an integer.",
                }

            if not isinstance(query, str):
                return {
                    "success": False,
                    "tool": "vector_search",
                    "error": (
                        "Vector search requires a "
                        "string query."
                    ),
                }

            return run_vector_tool(
                query=query,
                top_k=top_k,
            )

        # ----------------------------------------------------
        # Graph query
        # ----------------------------------------------------

        elif action == "graph_query":

            if risk_level is None:
                risk_level = tool_input.get("risk_level")

            if service is None:
                service = tool_input.get("service")

            if contract is None:
                contract = tool_input.get("contract")

            if contracts is None:
                contracts = tool_input.get("contracts")

            return run_graph_tool(
                risk_level=risk_level,
                service=service,
                contract=contract,
                contracts=contracts,
                customer_data=customer_data,
            )

        # ----------------------------------------------------
        # Unknown action
        # ----------------------------------------------------

        else:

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
