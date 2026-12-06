
"""Dynamic LangGraph workflow for the RetainIQ retention agent."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama
from langgraph.graph import END, START, StateGraph

from src.agent.state import AgentState
from src.agent.tools import execute_tool


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

MAX_ITERATIONS = 5
DEFAULT_TOP_K = 3
MAX_TOP_K = 5

REQUIRED_ML_FIELDS = {
    "gender", "SeniorCitizen", "Partner", "Dependents", "tenure",
    "PhoneService", "MultipleLines", "InternetService", "OnlineSecurity",
    "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV",
    "StreamingMovies", "Contract", "PaperlessBilling", "PaymentMethod",
    "MonthlyCharges", "TotalCharges",
}

VALID_ACTIONS = {
    "ml_prediction", "vector_search", "graph_query", "final", "ask_user"
}

TOOL_ACTIONS = {"ml_prediction", "vector_search", "graph_query"}

GRAPH_SERVICES = {
    "Internet Service",
    "Technical Support",
    "Online Security",
}


# ============================================================
# PROMPTS
# ============================================================



DECISION_SYSTEM_PROMPT = """
You are the decision planner for RetainIQ.

Your task is to select exactly ONE next action based on the user's
request, available customer data, and previous tool results.

Return ONLY valid JSON using this structure:

{
  "action": "ml_prediction",
  "reason": "The actual reason for selecting this action.",
  "tool_input": {}
}

Available actions:
- ml_prediction: Predict churn using all 19 required customer fields.
- vector_search: Retrieve retention policies and service guidelines.
- graph_query: Retrieve offers associated with a risk segment, service, or contract.
- ask_user: Request essential missing information.
- final: Finish the workflow.

DECISION RULES:

1. General decision process:
   - Read the user's actual request carefully.
   - Inspect customer_data, attempted_tools, successful_tools,
     failed_tools, previous_tool_results, and previous_errors.
   - Select only an action that provides useful additional evidence.
   - Never select an action just because it is available.

2. ML prediction:
   - Use when churn prediction or customer risk analysis is requested.
   - Requires all 19 required customer fields.
   - Never invent, estimate, or assume missing customer fields.
   - If required fields are missing, use ask_user only when
     churn prediction is essential to fulfilling the request.
   - Do not run ML for general retention policy questions.

3. Vector search:
   - Use for retention policies, service guidelines,
     retention recommendations, and general churn reduction guidance.
   - Does not require customer data or an ML prediction.
   - If vector_search was already attempted, never call it again.
   - A successful vector search is normally sufficient for
     general policy and guideline requests.
   - After successful retrieval for a general policy request,
     choose final unless another explicitly requested task
     requires additional evidence.

4. Graph query:
   - Use ONLY when at least one valid graph input is grounded
     in available information:
       a. risk_level from a successful ML prediction.
       b. service explicitly provided by the user or customer data.
       c. contract explicitly provided by the user or customer data.
   - Never invent a risk level, service, or contract.
   - Never propose graph_query based only on a general request
     about retention policies or churn reduction.
   - If graph_query was already attempted, never call it again.
   - Prefer risk_level from a successful ML prediction when available.
   - Do not claim graph results confirm real-world commercial
     availability or individual customer eligibility.

5. Ask user:
   - Request missing information only when it is essential
     for the requested operation.
   - Do not request customer fields for general vector searches.
   - Ask only for the information actually needed.

6. Final:
   - Choose final when the user's request has been sufficiently
     addressed by the available evidence.
   - Choose final when all useful actions have already been attempted.
   - Choose final when no remaining action has sufficient grounded input.
   - A successful vector search can be sufficient for general
     retention policy questions.
   - Do not call additional tools without a clear reason.
   - If the maximum iteration limit is reached, stop and summarize
     the available findings and unresolved points.

7. Tool execution and evidence:
   - Never repeat an attempted tool, whether it succeeded or failed.
   - Never treat a failed tool result as successful.
   - Read previous tool outputs before deciding the next action.
   - Never invent customer data, risk levels, offers, or policies.
   - Base every decision on the available evidence.
   - If a tool fails, consider another useful action only if
     its required inputs are available.

8. Response format:
   - Return exactly one action as valid JSON.
   - The reason must explain the actual decision in this iteration.
   - Never use placeholder reasons such as "A short explanation."
   - Keep the reason concise and specific.
   - Use an empty object for tool_input when no input is required.
   - Do not include Markdown, comments, or text outside the JSON.
"""


# ============================================================
# LLM
# ============================================================

def get_llm() -> ChatOllama:
    return ChatOllama(
        model=os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
        temperature=0,
        client_kwargs={"timeout": 120},
    )


# ============================================================
# JSON HELPERS
# ============================================================

def extract_json_object(content: str) -> str | None:
    if not isinstance(content, str) or not content.strip():
        return None

    content = re.sub(
        r"```(?:json)?|```",
        "",
        content.strip(),
        flags=re.IGNORECASE,
    )

    start = content.find("{")
    if start == -1:
        return None

    depth = 0
    in_string = False
    escaped = False

    for index in range(start, len(content)):
        char = content[index]

        if escaped:
            escaped = False
            continue

        if char == "\\":
            escaped = True
            continue

        if char == '"':
            in_string = not in_string
            continue

        if in_string:
            continue

        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return content[start:index + 1]

    return None


def safe_json_parse(content: Any) -> dict[str, Any]:
    if not isinstance(content, str) or not content.strip():
        return {"_parse_error": True}

    try:
        parsed = json.loads(content)
        if isinstance(parsed, dict):
            return parsed
    except (json.JSONDecodeError, TypeError):
        pass

    extracted = extract_json_object(content)

    if extracted:
        try:
            parsed = json.loads(extracted)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    return {"_parse_error": True}


def normalize_action(action: Any) -> str:
    if not isinstance(action, str):
        return ""

    action = action.strip().lower()

    aliases = {
        "ml": "ml_prediction",
        "predict": "ml_prediction",
        "prediction": "ml_prediction",
        "churn_prediction": "ml_prediction",
        "vector": "vector_search",
        "search": "vector_search",
        "rag": "vector_search",
        "semantic_search": "vector_search",
        "graph": "graph_query",
        "neo4j": "graph_query",
        "answer": "final",
        "finish": "final",
        "done": "final",
        "ask": "ask_user",
        "question": "ask_user",
    }

    return aliases.get(action, action)


def normalize_response_content(response: Any) -> str:
    content = getattr(response, "content", "")

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts = [
            item["text"]
            for item in content
            if isinstance(item, dict)
            and isinstance(item.get("text"), str)
        ]
        return "\n".join(parts).strip()

    return str(content).strip() if content else ""


# ============================================================
# TOOL RESULT HELPERS
# ============================================================

def get_tool_payload(item: dict[str, Any]) -> dict[str, Any]:
    action = item.get("action")
    result = item.get("result", {})

    if not isinstance(result, dict):
        return {}

    if action == "graph_query":
        payload = result.get("results", {})
    elif action in {"ml_prediction", "vector_search"}:
        payload = result.get("result", {})
    else:
        payload = result

    return payload if isinstance(payload, dict) else {}


def is_tool_result_successful(item: dict[str, Any]) -> bool:
    result = item.get("result", {})

    if not isinstance(result, dict):
        return False

    if result.get("success") is not True:
        return False

    payload = get_tool_payload(item)

    return payload.get("success") is not False


def get_attempted_actions(
    tool_results: list[dict[str, Any]],
) -> set[str]:
    return {
        item["action"]
        for item in tool_results
        if isinstance(item, dict)
        and item.get("action") in TOOL_ACTIONS
    }


def get_successful_actions(
    tool_results: list[dict[str, Any]],
) -> set[str]:
    return {
        item["action"]
        for item in tool_results
        if isinstance(item, dict)
        and item.get("action") in TOOL_ACTIONS
        and is_tool_result_successful(item)
    }


def get_failed_actions(
    tool_results: list[dict[str, Any]],
) -> set[str]:
    return get_attempted_actions(tool_results) - get_successful_actions(
        tool_results
    )


def get_successful_ml_prediction(
    tool_results: list[dict[str, Any]],
) -> dict[str, Any] | None:
    for item in tool_results:
        if (
            isinstance(item, dict)
            and item.get("action") == "ml_prediction"
            and is_tool_result_successful(item)
        ):
            payload = get_tool_payload(item)
            if payload:
                return payload

    return None


# ============================================================
# CUSTOMER DATA HELPERS
# ============================================================

def get_missing_ml_fields(
    customer_data: dict[str, Any],
) -> list[str]:
    if not isinstance(customer_data, dict):
        return sorted(REQUIRED_ML_FIELDS)

    return sorted(
        field
        for field in REQUIRED_ML_FIELDS
        if field not in customer_data
        or customer_data[field] is None
        or customer_data[field] == ""
    )



def is_churn_analysis_request(user_query: str) -> bool:
    if not isinstance(user_query, str):
        return False

    query = user_query.lower().strip()

    keywords = (
        "churn prediction",
        "predict churn",
        "predicting churn",
        "churn analysis",
        "analyze churn",
        "analyse churn",
        "churn probability",
        "churn risk",
        "risk level",
        "risk assessment",
        "customer risk",
        "analyze this customer",
        "analyse this customer",
    )

    if any(keyword in query for keyword in keywords):
        return True

    prediction_terms = (
        "predict",
        "prediction",
        "forecast",
        "estimate",
    )

    churn_terms = (
        "churn",
        "customer attrition",
        "customer leaving",
        "customer cancellation",
    )

    return (
        any(term in query for term in prediction_terms)
        and any(term in query for term in churn_terms)
    )



def is_retention_request(user_query: str) -> bool:
    query = user_query.lower()

    keywords = (
        "retention",
        "retain",
        "offer",
        "offers",
        "policy",
        "policies",
        "guideline",
        "guidelines",
        "recommend",
        "recommendation",
        "reduce churn",
        "prevent churn",
    )

    return any(keyword in query for keyword in keywords)


def build_vector_query(
    customer_data: dict[str, Any],
    user_query: str,
) -> str:
    parts = []

    risk_level = customer_data.get("risk_level")
    contract = customer_data.get("Contract")
    internet_service = customer_data.get("InternetService")

    if risk_level:
        parts.append(f"{risk_level} churn risk retention guidance")

    if contract:
        parts.append(f"{contract} contract retention")

    if internet_service and internet_service != "No":
        parts.append(f"{internet_service} internet service retention")

    if user_query:
        parts.append(user_query.strip())

    return " ".join(parts) or "Customer churn retention policies and guidance"


# ============================================================
# GRAPH INPUT VALIDATION
# ============================================================

def build_graph_input(
    state: AgentState,
    proposed_input: dict[str, Any] | None = None,
) -> dict[str, Any] | None:

    proposed_input = (
        proposed_input if isinstance(proposed_input, dict) else {}
    )

    customer_data = state.get("customer_data", {})
    user_query = state.get("user_query", "")
    tool_results = state.get("tool_results", [])

    if not isinstance(customer_data, dict):
        customer_data = {}

    if not isinstance(user_query, str):
        user_query = ""

    ml_prediction = get_successful_ml_prediction(tool_results)

    # Risk level must originate from a successful ML prediction.
    if ml_prediction:
        risk_level = ml_prediction.get("risk_level")
        if risk_level:
            return {"risk_level": risk_level}

    contract = proposed_input.get("contract") or customer_data.get("Contract")

    if isinstance(contract, str):
        contract = contract.strip()
    else:
        contract = None

    service = proposed_input.get("service")

    if isinstance(service, str):
        service = service.strip()
    else:
        service = None

    if service not in GRAPH_SERVICES:
        service = None

    if service and service.lower() not in user_query.lower():
        if service not in customer_data.values():
            service = None

    # Preserve both values when both are grounded.
    graph_input = {}

    if contract:
        graph_input["contract"] = contract

    if service:
        graph_input["service"] = service

    return graph_input or None


# ============================================================
# FALLBACK ACTION PLANNER
# ============================================================


def choose_fallback_action(
    state: AgentState,
) -> tuple[str, str, dict[str, Any]]:

    customer_data = state.get("customer_data", {})
    user_query = state.get("user_query", "")
    tool_results = state.get("tool_results", [])

    if not isinstance(customer_data, dict):
        customer_data = {}

    if not isinstance(user_query, str):
        user_query = ""

    attempted = get_attempted_actions(tool_results)
    missing_fields = get_missing_ml_fields(customer_data)

    churn_requested = is_churn_analysis_request(user_query)
    retention_requested = is_retention_request(user_query)

    # Prioritize ML for an explicit churn analysis request.
    if churn_requested and "ml_prediction" not in attempted:
        if not missing_fields:
            return (
                "ml_prediction",
                "Churn analysis requested and all required customer fields are available.",
                {"customer_data": customer_data},
            )

        return (
            "ask_user",
            "Churn prediction requested but required customer fields are missing.",
            {},
        )

    # Retrieve retention guidance when explicitly requested.
    if retention_requested and "vector_search" not in attempted:
        return (
            "vector_search",
            "Retrieving relevant retention policies and guidance.",
            {
                "query": build_vector_query(customer_data, user_query),
                "top_k": DEFAULT_TOP_K,
            },
        )

    # A standalone churn prediction does not require additional tools.
    standalone_churn_prediction = (
        churn_requested
        and "ml_prediction" in attempted
        and not retention_requested
    )

    if standalone_churn_prediction:
        return (
            "final",
            "The standalone churn prediction is complete. No additional evidence source is required.",
            {},
        )

    # Run Graph when grounded customer information is available.
    if "graph_query" not in attempted:
        graph_input = build_graph_input(state)

        if graph_input:
            return (
                "graph_query",
                "Available customer information supports a Graph query.",
                graph_input,
            )

    # Use Vector as a general supporting evidence source.
    if "vector_search" not in attempted:
        return (
            "vector_search",
            "Retrieving relevant supporting documents.",
            {
                "query": build_vector_query(customer_data, user_query),
                "top_k": DEFAULT_TOP_K,
            },
        )

    return (
        "final",
        "No additional safe and useful tool action is available.",
        {},
    )



# ============================================================
# DECISION VALIDATION
# ============================================================

def validate_decision(
    state: AgentState,
    proposed_action: str,
    proposed_input: Any,
) -> tuple[str, str, dict[str, Any]]:

    customer_data = state.get("customer_data", {})
    user_query = state.get("user_query", "")
    tool_results = state.get("tool_results", [])

    if not isinstance(customer_data, dict):
        customer_data = {}

    if not isinstance(user_query, str):
        user_query = ""

    if not isinstance(proposed_input, dict):
        proposed_input = {}

    attempted = get_attempted_actions(tool_results)
    missing_fields = get_missing_ml_fields(customer_data)

    # Enforce ML-first for explicit churn analyses with complete data.
    if (
        is_churn_analysis_request(user_query)
        and "ml_prediction" not in attempted
    ):
        if missing_fields:
            return (
                "ask_user",
                "Churn prediction requires missing customer fields.",
                {},
            )

        return (
            "ml_prediction",
            "Churn analysis requires an ML prediction first. Customer data is complete.",
            {"customer_data": customer_data},
        )

    if proposed_action not in VALID_ACTIONS:
        action, reason, tool_input = choose_fallback_action(state)
        return action, f"Invalid LLM action. {reason}", tool_input

    if proposed_action == "final":
        action, reason, tool_input = choose_fallback_action(state)

        if action != "final":
            return (
                action,
                f"Final answer was requested, but more evidence is required. {reason}",
                tool_input,
            )

        return (
            "final",
            "The required evidence sources have been attempted. The LLM determined that the available evidence is sufficient.",
            {},
        )

    if proposed_action == "ask_user":
        if is_churn_analysis_request(user_query) and missing_fields:
            return (
                "ask_user",
                "Churn prediction requires missing customer fields.",
                {},
            )

        action, reason, tool_input = choose_fallback_action(state)

        return (
            action,
            f"User information is not required for the available actions. {reason}",
            tool_input,
        )

    if proposed_action in attempted:
        action, reason, tool_input = choose_fallback_action(state)
        return action, f"{proposed_action} was already attempted. {reason}", tool_input

    if proposed_action == "ml_prediction":
        if missing_fields:
            if is_churn_analysis_request(user_query):
                return (
                    "ask_user",
                    "Cannot run ML because required customer fields are missing.",
                    {},
                )

            action, reason, tool_input = choose_fallback_action(state)
            return action, f"ML input is incomplete. {reason}", tool_input

        return (
            "ml_prediction",
            "LLM selected ML prediction and all required fields are available.",
            {"customer_data": customer_data},
        )

    if proposed_action == "vector_search":
        query = proposed_input.get("query")

        if not isinstance(query, str) or not query.strip():
            query = build_vector_query(customer_data, user_query)

        top_k = proposed_input.get("top_k", DEFAULT_TOP_K)

        try:
            top_k = int(top_k)
        except (TypeError, ValueError):
            top_k = DEFAULT_TOP_K

        top_k = max(1, min(top_k, MAX_TOP_K))

        return (
            "vector_search",
            "LLM selected semantic retrieval.",
            {"query": query.strip(), "top_k": top_k},
        )

    if proposed_action == "graph_query":
        graph_input = build_graph_input(state, proposed_input)

        if not graph_input:
            action, reason, tool_input = choose_fallback_action(state)
            return (
                action,
                f"Graph query has insufficient grounded input. {reason}",
                tool_input,
            )

        return (
            "graph_query",
            "LLM selected Graph retrieval and its input was validated.",
            graph_input,
        )

    action, reason, tool_input = choose_fallback_action(state)
    return action, reason, tool_input


# ============================================================
# LLM CONTEXT
# ============================================================

def build_decision_context(state: AgentState) -> dict[str, Any]:
    tool_results = state.get("tool_results", [])

    if not isinstance(tool_results, list):
        tool_results = []

    return {
        "user_query": state.get("user_query", ""),
        "customer_data": state.get("customer_data", {}),
        "iteration": state.get("iteration", 0),
        "max_iterations": MAX_ITERATIONS,
        "attempted_tools": sorted(get_attempted_actions(tool_results)),
        "successful_tools": sorted(get_successful_actions(tool_results)),
        "failed_tools": sorted(get_failed_actions(tool_results)),
        "previous_tool_results": tool_results,
        "previous_errors": state.get("errors", []),
    }


# ============================================================
# DECISION NODE
# ============================================================

def decision_node(state: AgentState) -> dict[str, Any]:
    iteration = state.get("iteration", 0)

    if iteration >= MAX_ITERATIONS:
        return {
            "selected_action": "final",
            "tool_input": {},
            "logs": [{
                "iteration": iteration,
                "node": "decision",
                "action": "final",
                "reason": "Maximum tool iteration limit reached.",
                "status": "limit_reached",
            }],
        }

    llm_proposal = {}
    llm_error = None

    try:
        response = get_llm().invoke([
            SystemMessage(content=DECISION_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    "Current agent state:\n"
                    + json.dumps(
                        build_decision_context(state),
                        ensure_ascii=False,
                        indent=2,
                        default=str,
                    )
                )
            ),
        ])

        llm_proposal = safe_json_parse(
            normalize_response_content(response)
        )

    except Exception as exc:
        llm_error = str(exc)

    proposed_action = normalize_action(llm_proposal.get("action"))
    proposed_reason = llm_proposal.get("reason", "")

    if not isinstance(proposed_reason, str):
        proposed_reason = ""

    proposed_input = llm_proposal.get("tool_input", {})

    if llm_error or llm_proposal.get("_parse_error"):
        action, reason, tool_input = choose_fallback_action(state)

        if llm_error:
            reason = f"LLM unavailable: {llm_error}. {reason}"
        else:
            reason = f"LLM returned invalid JSON. {reason}"

        decision_source = "fallback"

    else:
        action, reason, tool_input = validate_decision(
            state,
            proposed_action,
            proposed_input,
        )

        decision_source = (
            "llm" if action == proposed_action else "validated_fallback"
        )

    print("\n========== AGENT DECISION ==========", flush=True)
    print(f"Iteration: {iteration}", flush=True)
    print(f"LLM proposed action: {proposed_action or 'Unavailable'}", flush=True)

    if proposed_reason:
        print(f"LLM reason: {proposed_reason}", flush=True)

    print(f"Selected action: {action}", flush=True)
    print(f"Decision source: {decision_source}", flush=True)
    print(f"Decision reason: {reason}", flush=True)
    print("====================================\n", flush=True)

    log = {
        "iteration": iteration,
        "node": "decision",
        "llm_proposed_action": proposed_action or None,
        "llm_reason": proposed_reason or None,
        "selected_action": action,
        "tool_input": tool_input,
        "decision_source": decision_source,
        "reason": reason,
        "status": "success",
    }

    if llm_error:
        log["llm_error"] = llm_error

    return {
        "selected_action": action,
        "tool_input": tool_input,
        "logs": [log],
    }


# ============================================================
# TOOL NODE
# ============================================================

def tool_node(state: AgentState) -> dict[str, Any]:
    action = state.get("selected_action")
    tool_input = state.get("tool_input", {})
    customer_data = dict(state.get("customer_data", {}))
    iteration = state.get("iteration", 0)

    if action not in TOOL_ACTIONS:
        return {}

    if not isinstance(tool_input, dict):
        tool_input = {}

    try:
        if action == "ml_prediction":
            result = execute_tool(
                action="ml_prediction",
                customer_data=customer_data,
            )

        elif action == "vector_search":
            result = execute_tool(
                action="vector_search",
                query=tool_input.get("query"),
                top_k=tool_input.get("top_k", DEFAULT_TOP_K),
            )

        else:
            result = execute_tool(
                action="graph_query",
                risk_level=tool_input.get("risk_level"),
                service=tool_input.get("service"),
                contract=tool_input.get("contract"),
            )

        if not isinstance(result, dict):
            result = {
                "success": False,
                "tool": action,
                "error": "Tool returned an invalid response.",
            }

        record = {
            "iteration": iteration,
            "action": action,
            "result": result,
        }

        succeeded = is_tool_result_successful(record)

        if action == "ml_prediction" and succeeded:
            prediction = get_tool_payload(record)

            for key in ("prediction", "churn_probability", "risk_level"):
                if key in prediction:
                    customer_data[key] = prediction[key]

        print("\n========== TOOL EXECUTION ==========", flush=True)
        print(f"Tool: {action}", flush=True)
        print(f"Status: {'SUCCESS' if succeeded else 'FAILED'}", flush=True)
        print(
            json.dumps(result, ensure_ascii=False, indent=2, default=str),
            flush=True,
        )
        print("====================================\n", flush=True)

        updates = {
            "customer_data": customer_data,
            "tool_results": [record],
            "iteration": iteration + 1,
            "logs": [{
                "iteration": iteration,
                "node": "tool",
                "action": action,
                "tool_input": tool_input,
                "tool_output": result,
                "status": "success" if succeeded else "failed",
            }],
        }

        if not succeeded:
            payload = get_tool_payload(record)
            error = (
                result.get("error")
                or payload.get("error")
                or f"{action} did not return a successful result."
            )
            updates["errors"] = [str(error)]

        return updates

    except Exception as exc:
        error = f"{action} execution error: {exc}"

        failure_result = {
            "success": False,
            "tool": action,
            "error": error,
        }

        return {
            "customer_data": customer_data,
            "tool_results": [{
                "iteration": iteration,
                "action": action,
                "result": failure_result,
            }],
            "errors": [error],
            "iteration": iteration + 1,
            "logs": [{
                "iteration": iteration,
                "node": "tool",
                "action": action,
                "tool_input": tool_input,
                "tool_output": failure_result,
                "status": "failed",
            }],
        }


# ============================================================
# FINAL EVIDENCE
# ============================================================

def build_final_evidence(state: AgentState) -> str:
    evidence = {
        "user_query": state.get("user_query", ""),
        "customer_data": state.get("customer_data", {}),
        "tool_results": state.get("tool_results", []),
        "errors": state.get("errors", []),
        "iterations_used": state.get("iteration", 0),
        "maximum_iterations": MAX_ITERATIONS,
    }

    return json.dumps(
        evidence,
        ensure_ascii=False,
        indent=2,
        default=str,
    )


# ============================================================
# FINAL RESPONSE HELPERS
# ============================================================

def _format_probability(value: Any) -> str:
    try:
        number = float(value)

        if 0 <= number <= 1:
            return f"{number * 100:.2f}%"

        return f"{number:.2f}%"

    except (TypeError, ValueError):
        return "Unavailable"


def _get_graph_offers(
    tool_results: list[dict[str, Any]],
) -> list[Any]:
    offers = []

    for item in tool_results:
        if (
            not isinstance(item, dict)
            or item.get("action") != "graph_query"
            or not is_tool_result_successful(item)
        ):
            continue

        payload = get_tool_payload(item)
        values = payload.get("offers", [])

        if isinstance(values, list):
            offers.extend(values)

    return offers


def _get_vector_documents(
    tool_results: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    documents = []

    for item in tool_results:
        if (
            not isinstance(item, dict)
            or item.get("action") != "vector_search"
            or not is_tool_result_successful(item)
        ):
            continue

        payload = get_tool_payload(item)
        values = payload.get("results", [])

        if isinstance(values, list):
            documents.extend(
                document
                for document in values
                if isinstance(document, dict)
            )

    return documents


# ============================================================
# DETERMINISTIC FINAL ANSWER
# ============================================================


def build_fallback_final_answer(state: AgentState) -> str:
    customer_data = state.get("customer_data", {})
    tool_results = state.get("tool_results", [])
    user_query = state.get("user_query", "")

    if not isinstance(customer_data, dict):
        customer_data = {}

    if not isinstance(tool_results, list):
        tool_results = []

    if not isinstance(user_query, str):
        user_query = ""

    lines = ["RetainIQ - Customer Retention Analysis"]

    attempted = get_attempted_actions(tool_results)
    ml_prediction = get_successful_ml_prediction(tool_results)
    offers = _get_graph_offers(tool_results)
    documents = _get_vector_documents(tool_results)

    # --------------------------------------------------------
    # 1. CHURN ASSESSMENT
    # Show only when ML was requested or attempted.
    # --------------------------------------------------------

    ml_was_requested = (
        is_churn_analysis_request(user_query)
        or "ml_prediction" in attempted
    )

    if ml_was_requested:
        lines.extend(["", "Churn Assessment:"])

        if ml_prediction:
            prediction = ml_prediction.get("prediction")
            probability = ml_prediction.get("churn_probability")
            risk_level = ml_prediction.get("risk_level")

            if prediction is not None:
                lines.append(f"- Prediction: {prediction}")

            if probability is not None:
                lines.append(
                    f"- Churn probability: "
                    f"{_format_probability(probability)}"
                )

            if risk_level:
                lines.append(f"- Risk level: {risk_level}")

            lines.extend([
                "",
                "Interpretation:",
                "- The ML probability is an estimate, not a guarantee.",
                "- Customer attributes are observations, not proven causes of churn.",
            ])

        else:
            lines.append(
                "- No successful ML prediction is available."
            )

    # --------------------------------------------------------
    # 2. OBSERVED CUSTOMER ATTRIBUTES
    # Show only when customer-specific analysis was performed.
    # --------------------------------------------------------

    show_customer_context = (
        ml_prediction is not None
        or "graph_query" in attempted
    )

    if show_customer_context:
        observed = []

        for field, label in (
            ("gender", "Gender"),
            ("SeniorCitizen", "Senior citizen indicator"),
            ("Partner", "Partner"),
            ("Dependents", "Dependents"),
            ("Contract", "Contract"),
            ("tenure", "Tenure (months)"),
            ("InternetService", "Internet service"),
            ("PaymentMethod", "Payment method"),
            ("MonthlyCharges", "Monthly charges"),
            ("PhoneService", "Phone service"),
        ):
            if (
                field in customer_data
                and customer_data[field] is not None
            ):
                observed.append(
                    f"{label}: {customer_data[field]}"
                )

        if observed:
            lines.extend([
                "",
                "Observed Customer Attributes:",
                *[f"- {value}" for value in observed],
            ])

    # --------------------------------------------------------
    # 3. GRAPH FINDINGS
    # Show only when Graph was actually attempted.
    # --------------------------------------------------------

    if "graph_query" in attempted:
        lines.extend(["", "Graph Findings:"])

        if offers:
            lines.append(
                "The following offers are listed in the "
                "Neo4j demonstration graph:"
            )

            for offer in offers[:5]:
                if isinstance(offer, dict):
                    name = offer.get("name")

                    if name:
                        lines.append(f"- {name}")

                    description = offer.get("description")

                    if description:
                        lines.append(
                            f"  Description: {description}"
                        )
                else:
                    lines.append(f"- {offer}")

            lines.append(
                "Important: These are demonstration records. "
                "Their presence does not confirm commercial "
                "availability or this customer's individual eligibility."
            )

        else:
            lines.append(
                "- No offers were successfully retrieved from the Graph."
            )

    # --------------------------------------------------------
    # 4. VECTOR SEARCH FINDINGS
    # Show only when Vector Search was actually attempted.
    # --------------------------------------------------------

    if "vector_search" in attempted:
        lines.extend(["", "Retrieved Retention Guidance:"])

        if documents:
            for document in documents[:5]:
                content = (
                    document.get("document")
                    or document.get("content")
                    or document.get("text")
                )

                source = document.get("source")

                if content:
                    text = str(content).strip()

                    if len(text) > 350:
                        text = text[:350].rstrip() + "..."

                    lines.append(f"- {text}")

                if source:
                    lines.append(f"  Source: {source}")

        else:
            lines.append(
                "- No supporting retention documents were retrieved."
            )

    # --------------------------------------------------------
    # 5. EVIDENCE-BASED NEXT STEPS
    # Only show for customer-specific analysis or Graph offers.
    # --------------------------------------------------------

    if ml_prediction or offers:
        lines.extend([
            "",
            "Evidence-Based Next Steps:",
            "- Review the customer's current contract.",
            "- Review the available internet and support services.",
            "- Check actual business eligibility before offering any incentive.",
            "- Use clear, personalized communication based on verified information.",
            "",
            "These are suggested review actions, not actions already performed.",
        ])

    # --------------------------------------------------------
    # 6. FAILURES AND EXECUTION LIMITATIONS
    # --------------------------------------------------------

    failed = get_failed_actions(tool_results)

    if failed:
        lines.extend([
            "",
            "Unavailable Components:",
            *[f"- {action}" for action in sorted(failed)],
        ])

    errors = state.get("errors", [])

    if errors:
        lines.extend([
            "",
            "Execution Notes:",
            *[f"- {error}" for error in errors],
        ])

    if state.get("iteration", 0) >= MAX_ITERATIONS:
        lines.extend([
            "",
            "The maximum tool iteration limit was reached. "
            "Some additional analysis may remain unresolved.",
        ])

    return "\n".join(lines)


# ============================================================
# FINAL NODE
# ============================================================

def final_node(state: AgentState) -> dict[str, Any]:
    """
    Produce the final answer deterministically.

    The final answer is built directly from tool outputs and
    customer data. The LLM is deliberately not allowed to rewrite
    factual evidence, preventing unsupported attributes or offers.
    """

    answer = build_fallback_final_answer(state)
    final_source = "deterministic_evidence"

    print("\n========== FINAL RESPONSE ==========", flush=True)
    print(f"Response source: {final_source}", flush=True)
    print(answer, flush=True)
    print("====================================\n", flush=True)

    return {
        "final_answer": answer,
        "logs": [{
            "iteration": state.get("iteration", 0),
            "node": "final",
            "action": "final",
            "status": "success",
            "response_source": final_source,
            "evidence_items": len(state.get("tool_results", [])),
        }],
    }


# ============================================================
# ASK USER NODE
# ============================================================

def ask_user_node(state: AgentState) -> dict[str, Any]:
    missing_fields = get_missing_ml_fields(
        state.get("customer_data", {})
    )

    if missing_fields:
        answer = (
            "I need the following customer information "
            "to complete the churn prediction:\n"
            + "\n".join(f"- {field}" for field in missing_fields)
        )
    else:
        answer = (
            "The requested analysis needs additional information "
            "before it can continue."
        )

    return {
        "final_answer": answer,
        "logs": [{
            "iteration": state.get("iteration", 0),
            "node": "ask_user",
            "action": "ask_user",
            "missing_fields": missing_fields,
            "status": "waiting_for_information",
        }],
    }


# ============================================================
# ROUTING
# ============================================================

def route_after_decision(state: AgentState) -> str:
    action = state.get("selected_action", "final")

    if action in TOOL_ACTIONS:
        return "tool"

    if action == "ask_user":
        return "ask_user"

    return "final"


def route_after_tool(state: AgentState) -> str:
    if state.get("iteration", 0) >= MAX_ITERATIONS:
        return "final"

    return "decision"


# ============================================================
# BUILD AGENT
# ============================================================

def build_agent():
    workflow = StateGraph(AgentState)

    workflow.add_node("decision", decision_node)
    workflow.add_node("tool", tool_node)
    workflow.add_node("final", final_node)
    workflow.add_node("ask_user", ask_user_node)

    workflow.add_edge(START, "decision")

    workflow.add_conditional_edges(
        "decision",
        route_after_decision,
        {
            "tool": "tool",
            "final": "final",
            "ask_user": "ask_user",
        },
    )

    workflow.add_conditional_edges(
        "tool",
        route_after_tool,
        {
            "decision": "decision",
            "final": "final",
        },
    )

    workflow.add_edge("final", END)
    workflow.add_edge("ask_user", END)

    return workflow.compile()


# ============================================================
# RUN AGENT
# ============================================================

def run_agent(
    user_query: str,
    customer_data: dict[str, Any] | None = None,
) -> dict[str, Any]:

    if not isinstance(user_query, str) or not user_query.strip():
        raise ValueError("user_query must be a non-empty string.")

    if customer_data is None:
        customer_data = {}

    if not isinstance(customer_data, dict):
        raise ValueError("customer_data must be a dictionary.")

    agent = build_agent()

    initial_state: AgentState = {
        "user_query": user_query.strip(),
        "customer_data": customer_data.copy(),
        "iteration": 0,
        "messages": [],
        "selected_action": "final",
        "tool_input": {},
        "tool_results": [],
        "errors": [],
        "final_answer": "",
        "logs": [],
    }

    return agent.invoke(initial_state)


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    customer = {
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

    result = run_agent(
        user_query=(
            "Analyze this customer churn risk, explain the "
            "available evidence, and recommend an appropriate "
            "retention strategy."
        ),
        customer_data=customer,
    )

    print("\n========== FINAL ANSWER ==========")
    print(result.get("final_answer", ""))

    print("\n========== ITERATION LOG ==========")

    for log in result.get("logs", []):
        print(
            json.dumps(
                log,
                ensure_ascii=False,
                indent=2,
                default=str,
            )
        )

    print("\n========== ERRORS ==========")

    for error in result.get("errors", []):
        print(f"- {error}")

    if not result.get("errors"):
        print("No execution errors.")
