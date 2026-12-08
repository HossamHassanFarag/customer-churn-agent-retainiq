
"""Dynamic LangGraph workflow for the RetainIQ retention agent."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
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

CONTRACT_NAMES = ("Month-to-month", "One year", "Two year")


# ============================================================
# PROMPTS
# ============================================================



DECISION_SYSTEM_PROMPT = """
You are the decision planner for RetainIQ. Choose exactly ONE next
action from the user's request, the customer record and the previous
tool results. Return ONLY one JSON object:
{"action": "final", "reason": "why this action now", "tool_input": {}}

Actions and tool_input:
- ml_prediction: predict churn for the stored customer record.
  tool_input: {}
- vector_search: retrieve retention policies and service guidelines.
  tool_input: {"query": "short search query", "top_k": 3}
- graph_query: retrieve offers connected to a risk level, service or
  contract. tool_input: {"risk_level": "High"} or
  {"contract": "Month-to-month"} or {"service": "Technical Support"}.
- ask_user: ask for essential information that is missing.
  tool_input: {"question": "the question to ask"}
- final: answer from the evidence already collected.

Rules:
1. Read the request and the previous results first.
2. Run ml_prediction only with a complete customer record. A risk level
   for graph_query comes only from a successful ml_prediction.
3. Use vector_search for policy, guideline and communication questions.
4. For a stored customer, run ml_prediction first. Then graph_query
   uses the predicted risk level; the stored contract and services
   check eligibility.
5. Ask the user only when information is essential and still missing.
6. A greeting or a request unrelated to churn or retention needs no
   tool: choose final.
7. Never repeat the same tool call with the same input. A different
   input is allowed.
8. Choose final when the evidence is sufficient or no safe call remains.
9. Never invent customer data, risk levels, offers or policies. The
   code writes the facts; you choose the action and give a real reason.
"""

SUMMARY_SYSTEM_PROMPT = """
Add one short explanation, in one to three plain sentences, using only
the verified facts in the message. Do not repeat the facts as a list and
do not add numbers, risk levels, offers, discounts or approvals.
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

    content = re.sub(r"```(?:json)?|```", "", content.strip(), flags=re.I)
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
        elif char == "\\":
            escaped = True
        elif char == '"':
            in_string = not in_string
        elif not in_string and char == "{":
            depth += 1
        elif not in_string and char == "}":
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



def is_policy_question(user_query: str) -> bool:
    if not isinstance(user_query, str):
        return False

    query = user_query.lower()

    return any(
        term in query
        for term in (
            "policy",
            "policies",
            "guideline",
            "guidelines",
            "guidance",
            "how should",
            "how do i",
            "how can i",
            "best practice",
            "communicate",
            "communication",
        )
    )


def is_churn_analysis_request(user_query: str) -> bool:
    if not isinstance(user_query, str):
        return False

    query = user_query.lower()

    churn_terms = (
        "churn",
        "attrition",
        "risk of leaving",
        "about to leave",
        "likely to cancel",
    )

    return any(term in query for term in churn_terms) and not is_policy_question(query)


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
        "reduce churn",
        "prevent churn",
        "discount",
        "qualify",
        "communication",
        "email",
        "message",
        "strategy",
    )

    return any(keyword in query for keyword in keywords)


def is_off_topic(user_query: str) -> bool:
    """A greeting or unrelated request needs no churn or retention tool."""

    if not isinstance(user_query, str):
        return True

    query = user_query.lower()

    return not (
        is_retention_request(query)
        or is_churn_analysis_request(query)
        or "customer" in query
    )


def needs_customer_data(user_query: str) -> bool:
    """True when an answer depends on a customer record."""

    if not isinstance(user_query, str) or is_policy_question(user_query):
        return False

    query = user_query.lower()

    return (
        is_churn_analysis_request(query)
        or is_retention_request(query)
        or "customer" in query
    )


def contracts_in_query(user_query: str) -> list[str]:
    """Only an explicit contract name counts; 'monthly bill' is not one."""

    if not isinstance(user_query, str):
        return []

    query = user_query.lower()

    return [name for name in CONTRACT_NAMES if name.lower() in query]


def build_vector_query(
    customer_data: dict[str, Any],
    user_query: str,
    risk_level: str | None = None,
) -> str:
    parts = []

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

    # Only an explicit contract name in the request, or the stored
    # customer contract, is grounded. "Monthly charges" is not a contract.
    named_contracts = contracts_in_query(user_query)
    contract = (
        named_contracts[0]
        if named_contracts
        else customer_data.get("Contract")
    )

    if not isinstance(contract, str):
        contract = None

    service = proposed_input.get("service")

    if isinstance(service, str):
        service = service.strip()
    else:
        service = None

    if service not in GRAPH_SERVICES:
        service = None

    if service and (
        service.lower() not in user_query.lower()
        and service not in customer_data.values()
    ):
        service = None

    ml_prediction = get_successful_ml_prediction(tool_results)

    if ml_prediction and ml_prediction.get("risk_level"):
        graph_input = {"risk_level": ml_prediction["risk_level"]}

        if contract:
            graph_input["contract"] = contract

        return graph_input

    graph_input = {}

    if contract:
        graph_input["contract"] = contract

    if service:
        graph_input["service"] = service

    return graph_input or None


# ============================================================
# CALL FINGERPRINTS
# ============================================================

def call_key(action: str, tool_input: dict[str, Any]) -> tuple:
    """A small fingerprint of one tool call, used to spot a repeat."""

    if action == "ml_prediction":
        return ("ml_prediction",)

    if action == "vector_search":
        return (
            "vector_search",
            str(tool_input.get("query", "")).strip().lower(),
            tool_input.get("top_k", DEFAULT_TOP_K),
        )

    if action == "graph_query":
        return (
            "graph_query",
            tool_input.get("risk_level"),
            tool_input.get("service"),
            tool_input.get("contract"),
            tuple(tool_input.get("contracts") or ()),
        )

    return (action, json.dumps(tool_input, sort_keys=True, default=str))


def previous_call_keys(tool_results: list[dict[str, Any]]) -> set[tuple]:
    keys = set()

    for item in tool_results:
        if not isinstance(item, dict):
            continue

        action = item.get("action")

        if action not in TOOL_ACTIONS:
            continue

        tool_input = item.get("tool_input")

        if not isinstance(tool_input, dict):
            tool_input = {}

        keys.add(call_key(action, tool_input))

        if not tool_input and action in {"vector_search", "graph_query"}:
            keys.add((action, "unknown"))

    return keys


# ============================================================
# FALLBACK ACTION PLANNER
# ============================================================

def choose_fallback_action(
    state: AgentState,
) -> tuple[str, str, dict[str, Any]]:
    """A safe deterministic choice when the LLM is down or unusable."""

    customer_data = state.get("customer_data", {})
    user_query = state.get("user_query", "")
    tool_results = state.get("tool_results", [])

    if not isinstance(customer_data, dict):
        customer_data = {}

    if not isinstance(user_query, str):
        user_query = ""

    attempted = get_attempted_actions(tool_results)
    missing_fields = get_missing_ml_fields(customer_data)
    prediction = get_successful_ml_prediction(tool_results)
    risk_level = prediction.get("risk_level") if prediction else None

    if is_off_topic(user_query):
        return ("final", "The request has no churn or retention topic.", {})

    if is_churn_analysis_request(user_query) and "ml_prediction" not in attempted:
        if missing_fields:
            return ("ask_user", "Churn prediction needs missing fields.", {})

        return (
            "ml_prediction",
            "Churn analysis requested and the customer record is complete.",
            {"customer_data": customer_data},
        )

    if "vector_search" not in attempted:
        return (
            "vector_search",
            "Retrieving relevant retention guidance.",
            {
                "query": build_vector_query(customer_data, user_query, risk_level),
                "top_k": DEFAULT_TOP_K,
            },
        )

    if "graph_query" not in attempted:
        graph_input = build_graph_input(state)

        if graph_input:
            return (
                "graph_query",
                "Customer information supports a Graph query.",
                graph_input,
            )

    return ("final", "No safe and useful tool action is available.", {})


# ============================================================
# DECISION VALIDATION
# ============================================================

def validate_decision(
    state: AgentState,
    proposed_action: str,
    proposed_input: Any,
) -> tuple[str, str, dict[str, Any]]:
    """Keep the LLM's choice unless one of the safety checks fails."""

    customer_data = state.get("customer_data", {})
    user_query = state.get("user_query", "")
    tool_results = state.get("tool_results", [])

    if not isinstance(customer_data, dict):
        customer_data = {}

    if not isinstance(user_query, str):
        user_query = ""

    if not isinstance(proposed_input, dict):
        proposed_input = {}

    missing_fields = get_missing_ml_fields(customer_data)
    keys = previous_call_keys(tool_results)
    prediction = get_successful_ml_prediction(tool_results)
    risk_level = prediction.get("risk_level") if prediction else None

    if is_off_topic(user_query):
        return ("final", "The request has no churn topic.", {})

    if proposed_action not in VALID_ACTIONS:
        action, reason, tool_input = choose_fallback_action(state)
        return action, f"Invalid LLM action. {reason}", tool_input

    if proposed_action == "final":
        if not tool_results and not is_off_topic(user_query):
            if missing_fields and needs_customer_data(user_query):
                return ("ask_user", "Essential customer fields are missing.", {})
            action, reason, tool_input = choose_fallback_action(state)
            return action, f"No evidence yet. {reason}", tool_input
        return ("final", "The LLM decided that the evidence is sufficient.", {})

    if proposed_action == "ask_user":
        question = proposed_input.get("question")
        question = question.strip() if isinstance(question, str) else ""

        if tool_results or not needs_customer_data(user_query):
            action, reason, tool_input = choose_fallback_action(state)
            return action, f"No question is needed. {reason}", tool_input

        if not missing_fields and not question:
            action, reason, tool_input = choose_fallback_action(state)
            return action, f"The customer record is complete. {reason}", tool_input

        tool_input = {"question": question} if question else {}

        return ("ask_user", "The LLM asked for essential information.", tool_input)

    if proposed_action == "ml_prediction":
        if missing_fields:
            return ("ask_user", "ML needs missing customer fields.", {})

        tool_input = {"customer_data": customer_data}

        if call_key("ml_prediction", tool_input) in keys:
            action, reason, tool_input = choose_fallback_action(state)
            return action, f"ML already ran for this customer. {reason}", tool_input

        return ("ml_prediction", "LLM selected ML prediction.", tool_input)

    if proposed_action == "vector_search":
        query = proposed_input.get("query")

        if not isinstance(query, str) or not query.strip():
            query = build_vector_query(customer_data, user_query, risk_level)

        top_k = proposed_input.get("top_k", DEFAULT_TOP_K)

        try:
            top_k = int(float(top_k))
        except (TypeError, ValueError, OverflowError):
            top_k = DEFAULT_TOP_K

        top_k = max(1, min(top_k, MAX_TOP_K))
        tool_input = {"query": query.strip(), "top_k": top_k}

        if call_key("vector_search", tool_input) in keys:
            action, reason, tool_input = choose_fallback_action(state)
            return action, f"This vector search already ran. {reason}", tool_input

        return ("vector_search", "LLM selected semantic retrieval.", tool_input)

    if proposed_action == "graph_query":
        graph_input = build_graph_input(state, proposed_input)

        if not graph_input:
            action, reason, tool_input = choose_fallback_action(state)
            return (
                action,
                f"Graph query has insufficient grounded input. {reason}",
                tool_input,
            )

        if call_key("graph_query", graph_input) in keys:
            action, reason, tool_input = choose_fallback_action(state)
            return action, f"This graph query already ran. {reason}", tool_input

        return ("graph_query", "LLM selected Graph retrieval.", graph_input)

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

    history = state.get("messages", [])

    if not isinstance(history, list):
        history = []

    try:
        response = get_llm().invoke([
            SystemMessage(content=DECISION_SYSTEM_PROMPT),
            *history,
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
        "action": action,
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
        "messages": [
            AIMessage(
                content=json.dumps(
                    {"action": action, "reason": reason},
                    ensure_ascii=False,
                )
            )
        ],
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
            arguments = {
                "action": "graph_query",
                "risk_level": tool_input.get("risk_level"),
                "service": tool_input.get("service"),
                "contract": tool_input.get("contract"),
                "customer_data": customer_data,
            }

            if tool_input.get("contracts"):
                arguments["contracts"] = tool_input["contracts"]

            result = execute_tool(**arguments)

        if not isinstance(result, dict):
            result = {
                "success": False,
                "tool": action,
                "error": "Tool returned an invalid response.",
            }

        record = {
            "iteration": iteration,
            "action": action,
            "tool_input": tool_input,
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
            "messages": [
                HumanMessage(
                    content=json.dumps(
                        result, ensure_ascii=False, default=str
                    )
                )
            ],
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
                "tool_input": tool_input,
                "result": failure_result,
            }],
            "errors": [error],
            "iteration": iteration + 1,
            "messages": [
                HumanMessage(
                    content=json.dumps(
                        failure_result, ensure_ascii=False, default=str
                    )
                )
            ],
            "logs": [{
                "iteration": iteration,
                "node": "tool",
                "action": action,
                "tool_input": tool_input,
                "tool_output": failure_result,
                "status": "failed",
            }],
        }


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
) -> list[dict[str, Any]]:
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
            for value in values:
                if isinstance(value, dict) and value.get("name"):
                    offers.append(value)

        related = payload.get("results", [])

        if isinstance(related, list):
            for value in related:
                if isinstance(value, dict) and value.get("offer"):
                    offers.append({
                        "name": value["offer"],
                        "description": value.get("description"),
                        "source": value.get("source"),
                    })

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


def build_fallback_final_answer(state: AgentState) -> str:
    """Write the facts from the tool results, without an LLM."""

    customer_data = state.get("customer_data", {})
    tool_results = state.get("tool_results", [])
    user_query = state.get("user_query", "")

    if not isinstance(customer_data, dict):
        customer_data = {}

    if not isinstance(tool_results, list):
        tool_results = []

    if not isinstance(user_query, str):
        user_query = ""

    attempted = get_attempted_actions(tool_results)

    if not attempted:
        return (
            "RetainIQ can predict customer churn, retrieve retention "
            "policies, and look up retention offers. Load a customer and "
            "ask a question about a customer or a policy."
        )

    lines = ["RetainIQ - Customer Retention Analysis"]
    ml_prediction = get_successful_ml_prediction(tool_results)
    offers = _get_graph_offers(tool_results)
    documents = _get_vector_documents(tool_results)

    if is_churn_analysis_request(user_query) or "ml_prediction" in attempted:
        lines.extend(["", "Churn Assessment:"])

        if ml_prediction:
            lines.append(f"- Prediction: {ml_prediction.get('prediction')}")
            lines.append(
                "- Churn probability: "
                f"{_format_probability(ml_prediction.get('churn_probability'))} "
                f"({ml_prediction.get('churn_probability')})"
            )
            lines.append(f"- Risk level: {ml_prediction.get('risk_level')}")
            lines.extend([
                "",
                "Interpretation:",
                "- The ML probability is an estimate, not a guarantee.",
            ])
        else:
            lines.append("- No churn prediction was run.")

            for item in tool_results:
                if (
                    isinstance(item, dict)
                    and item.get("action") == "ml_prediction"
                    and not is_tool_result_successful(item)
                ):
                    payload = get_tool_payload(item)
                    invalid = payload.get("invalid_fields") or []

                    if invalid:
                        lines.append(
                            "- Invalid fields: " + ", ".join(invalid)
                        )

    if offers:
        lines.extend(["", "Offers returned by the graph:"])

        for offer in offers[:6]:
            line = f"- {offer.get('name')}"

            if offer.get("source"):
                line += f" (source: {offer['source']})"

            if offer.get("description"):
                line += f": {offer['description']}"

            lines.append(line)
    elif "graph_query" in attempted:
        lines.extend([
            "",
            "Offers returned by the graph:",
            "- No offers were returned by the graph.",
        ])

    if "vector_search" in attempted:
        lines.extend(["", "Retrieved Retention Guidance:"])

        if documents:
            for document in documents[:5]:
                content = (
                    document.get("document")
                    or document.get("content")
                    or document.get("text")
                )

                if content:
                    text = str(content).strip()

                    if len(text) > 350:
                        text = text[:350].rstrip() + "..."

                    lines.append(f"- {text}")

                if document.get("source"):
                    lines.append(f"  Source: {document['source']}")
        else:
            lines.append("- No supporting retention documents were retrieved.")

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
        found = sorted(get_successful_actions(tool_results))
        not_run = sorted(TOOL_ACTIONS - attempted)

        lines.extend([
            "",
            "Iteration limit reached:",
            "- Found: " + (", ".join(found) or "no successful tool evidence"),
            "- Failed or unavailable: " + (", ".join(sorted(failed)) or "none"),
            "- Tools not run: " + (", ".join(not_run) or "none"),
        ])

    return "\n".join(lines)


def should_summarize(state: AgentState) -> bool:
    tool_results = state.get("tool_results", [])

    if state.get("iteration", 0) >= MAX_ITERATIONS:
        return False

    if not get_successful_actions(tool_results):
        return False

    return not any(
        isinstance(item, dict)
        and item.get("action") == "ml_prediction"
        and not is_tool_result_successful(item)
        for item in tool_results
    )


def summary_problem(
    text: str,
    facts: str,
    prediction: dict[str, Any] | None,
) -> str | None:
    """Return why an LLM explanation is not grounded, or None."""

    if not isinstance(text, str) or not text.strip():
        return "it is empty"

    text = text.strip().strip('"').strip()

    if text[:1] in {"{", "["}:
        return "it is not a sentence"

    number_pattern = re.compile(r"-?\d+(?:\.\d+)?%?")
    numbers = [
        float(value.rstrip("%"))
        for value in number_pattern.findall(facts)
    ]
    known = set(numbers)

    for value in numbers:
        if 0 <= value <= 1:
            known.add(value * 100)
        elif 0 <= value <= 100:
            known.add(value / 100)

    for value in number_pattern.findall(text):
        if float(value.rstrip("%")) not in known:
            return "a number is not in the facts"

    risk = (
        str(prediction.get("risk_level", "")).lower()
        if prediction
        else ""
    )
    risk_pattern = re.compile(
        r"\b(high|medium|low)(?:[\s-]+\w+){0,2}[\s-]+risk\b"
        r"|\brisk(?: level)?(?: is|:)?\s+(high|medium|low)\b"
        r"|\b(high|medium|low)[\s-]+churn\b",
        re.IGNORECASE,
    )

    for match in risk_pattern.finditer(text):
        claimed = (
            match.group(1) or match.group(2) or match.group(3)
        ).lower()

        if not risk or claimed != risk:
            return "the risk level does not match the prediction"

    if not prediction and re.search(
        r"\b(at risk|risk of churn|likely to churn|unlikely to churn)\b",
        text,
        re.IGNORECASE,
    ):
        return "a churn risk is stated but no prediction ran"

    offer_pattern = re.compile(
        r"(?i:\boffers?\s+(?:the\s+|a\s+|an\s+)?)"
        r"([A-Z][\w'-]*(?:\s+[A-Z][\w'-]*){0,3})"
    )

    for name in offer_pattern.findall(text):
        if name.lower() not in facts.lower():
            return "an offer name was not returned"

    if re.search(
        r"\b(discount\w*|free|guarantee\w*|approv\w*)\b",
        text,
        re.IGNORECASE,
    ):
        return "it promises a discount, free item, guarantee or approval"

    return None


# ============================================================
# FINAL NODE
# ============================================================

def final_node(state: AgentState) -> dict[str, Any]:
    """Write the facts, then optionally add one checked LLM explanation."""

    answer = build_fallback_final_answer(state)
    prediction = get_successful_ml_prediction(
        state.get("tool_results", [])
    )
    final_source = "facts"
    summary = ""
    llm_error = None

    if should_summarize(state):
        try:
            response = get_llm().invoke([
                SystemMessage(content=SUMMARY_SYSTEM_PROMPT),
                HumanMessage(
                    content=(
                        f"Question:\n{state.get('user_query', '')}\n\n"
                        f"Verified facts:\n{answer}"
                    )
                ),
            ])
            candidate = normalize_response_content(response)
            problem = summary_problem(candidate, answer, prediction)

            if problem is None:
                summary = candidate
                final_source = "facts+summary"
            elif candidate:
                print(
                    f"\nExplanation rejected ({problem}): {candidate}",
                    flush=True,
                )

        except Exception as exc:
            llm_error = str(exc)

    if summary:
        answer += (
            "\n\nModel explanation (AI-generated; the facts above are "
            "authoritative):\n" + summary
        )

    print("\n========== FINAL RESPONSE ==========", flush=True)
    print(f"Response source: {final_source}", flush=True)
    print(answer, flush=True)
    print("====================================\n", flush=True)

    log = {
        "iteration": state.get("iteration", 0),
        "node": "final",
        "action": "final",
        "status": "success",
        "response_source": final_source,
        "summary_kept": bool(summary),
        "evidence_items": len(state.get("tool_results", [])),
    }

    if llm_error:
        log["llm_error"] = llm_error

    return {
        "final_answer": answer,
        "logs": [log],
    }


# ============================================================
# ASK USER NODE
# ============================================================

def ask_user_node(state: AgentState) -> dict[str, Any]:
    missing_fields = get_missing_ml_fields(
        state.get("customer_data", {})
    )

    tool_input = state.get("tool_input", {})
    question = ""

    if isinstance(tool_input, dict):
        question = tool_input.get("question", "")

    if isinstance(question, str) and question.strip():
        answer = question.strip()
    elif missing_fields:
        answer = (
            "I need the following customer information "
            "to complete the churn prediction:\n"
            + "\n".join(f"- {field}" for field in missing_fields)
            + "\n\nLoad the record in the Customer 360 page, or with "
            "/sample or /customer in the CLI."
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
        "messages": [HumanMessage(content=user_query.strip())],
        "selected_action": "final",
        "tool_input": {},
        "tool_results": [],
        "errors": [],
        "final_answer": "",
        "logs": [],
    }

    return agent.invoke(initial_state)
