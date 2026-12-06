from typing import Any, Literal, TypedDict
from operator import add

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from typing_extensions import Annotated


class AgentState(TypedDict, total=False):
    user_query: str
    customer_data: dict[str, Any]

    iteration: int

    messages: Annotated[list[AnyMessage], add_messages]

    selected_action: Literal[
        "ml_prediction",
        "vector_search",
        "graph_query",
        "final",
        "ask_user",
    ]

    tool_input: dict[str, Any]

    tool_results: Annotated[list[dict[str, Any]], add]

    errors: Annotated[list[str], add]

    final_answer: str

    logs: Annotated[list[dict[str, Any]], add]
