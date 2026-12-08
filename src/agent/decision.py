"""Decision helpers for the RetainIQ agent.

The LLM proposes one action; these functions check it, keep the safe
choices, and provide a deterministic fallback when the model is down or
returns something unusable.
"""

from __future__ import annotations

import json
import re
from typing import Any

from src.agent.state import AgentState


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

SERVICE_ALIASES = {
    "internet service": "Internet Service",
    "internet": "Internet Service",
    "technical support": "Technical Support",
    "tech support": "Technical Support",
    "online security": "Online Security",
    "security service": "Online Security",
}


DECISION_SYSTEM_PROMPT = """
You are the decision planner for RetainIQ.

Select exactly ONE next action from the user's request, the customer
record, and the previous tool results. Return ONLY one JSON object:

{
  "action": "ml_prediction",
  "reason": "The actual reason for this action.",
  "tool_input": {}
}

Actions and tool_input:
- ml_prediction: predict churn with the 19 customer fields.
  tool_input: {"overrides": {"Contract": "Two year"}}
  Use "overrides" only for a "what if" question, after the current
  prediction has already run. Copy the field name exactly as in the
  customer record and use a valid value. A scenario is applied to a
  copy of the record; it never changes the stored customer.
- vector_search: retrieve retention policies and service guidelines.
  tool_input: {"query": "short search query", "top_k": 3}
- graph_query: retrieve offers connected to a risk level, service or
  contract.
  tool_input: {"risk_level": "High"}
  tool_input: {"contract": "Month-to-month"}
  tool_input: {"service": "Technical Support"}
  tool_input: {"contracts": ["Month-to-month", "Two year"]}
  "tech support" means Technical Support. When the request compares
  several contract types, put them all in "contracts".
- ask_user: ask for essential missing information.
  tool_input: {"question": "the exact question to ask"}
- final: finish and answer from the evidence.
  tool_input: {}

RULES

1. Read the actual request and the previous results before choosing.
2. For a churn prediction request with a complete customer record, run
   ml_prediction first.
3. A "what if" or "if the customer moved to ..." request needs the
   current prediction first, then ml_prediction with overrides. Never
   describe the unchanged prediction as the scenario.
4. Use vector_search for policy, guideline and communication questions.
5. graph_query needs a grounded risk level, service or contract. A risk
   level only comes from a successful ML prediction. The customer's own
   contract wins over a proposed contract.
6. If the request is unrelated to churn or retention, choose final
   immediately. Do not ask for customer data.
7. Never repeat the same tool call with the same input. A different
   input is allowed.
8. Do not run ML when required customer fields are missing; ask the user
   instead.
9. Choose final when the request has enough evidence, or when no safe
   tool call remains.
10. Never invent customer data, risk levels, offers, discounts, or
    approvals. The code writes the facts; you only choose the action.
"""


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
    """Return the current (no overrides) successful prediction."""

    for item in tool_results:
        if (
            isinstance(item, dict)
            and item.get("action") == "ml_prediction"
            and is_tool_result_successful(item)
        ):
            tool_input = item.get("tool_input", {})

            if isinstance(tool_input, dict) and tool_input.get("overrides"):
                continue

            payload = get_tool_payload(item)

            if payload:
                return payload

    return None


def get_scenario_prediction(
    tool_results: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Return the most recent ML result that used overrides."""

    found = None

    for item in tool_results:
        if (
            not isinstance(item, dict)
            or item.get("action") != "ml_prediction"
        ):
            continue

        tool_input = item.get("tool_input", {})

        if not isinstance(tool_input, dict) or not tool_input.get("overrides"):
            continue

        payload = get_tool_payload(item)
        found = {
            "success": is_tool_result_successful(item),
            "payload": payload,
            "overrides": tool_input.get("overrides") or {},
        }

    return found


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


def contracts_in_query(user_query: str) -> list[str]:
    if not isinstance(user_query, str):
        return []

    query = user_query.lower()
    found = []

    if "month-to-month" in query or "month to month" in query or "monthly" in query:
        found.append("Month-to-month")

    if "two year" in query or "two-year" in query or "2 year" in query:
        found.append("Two year")

    if "one year" in query or "one-year" in query or "1 year" in query:
        found.append("One year")

    return found


def service_in_query(user_query: str) -> str | None:
    if not isinstance(user_query, str):
        return None

    query = user_query.lower()

    for alias, service in SERVICE_ALIASES.items():
        if alias in query:
            return service

    return None


def normalize_service(value: Any, user_query: str) -> str | None:
    if isinstance(value, str):
        text = value.strip().lower()

        for alias, service in SERVICE_ALIASES.items():
            if text == alias or text == service.lower():
                return service

        if value.strip() in GRAPH_SERVICES:
            return value.strip()

    return service_in_query(user_query)


# ============================================================
# INTENT DETECTION
# ============================================================

def _has(query: str, terms: tuple[str, ...]) -> bool:
    return any(term in query for term in terms)


def is_policy_question(user_query: str) -> bool:
    if not isinstance(user_query, str):
        return False

    query = user_query.lower()

    return _has(
        query,
        (
            "policy",
            "policies",
            "guideline",
            "guidelines",
            "guidance",
            "how should",
            "how do i",
            "how can i",
            "what should we say",
            "best way",
            "best practice",
            "advice",
            "talk to",
            "communicate",
            "communication",
            "conversation",
            "sounding",
        ),
    )


def is_churn_analysis_request(user_query: str) -> bool:
    if not isinstance(user_query, str):
        return False

    query = user_query.lower()

    churn_terms = (
        "churn",
        "attrition",
        "walk away",
        "about to leave",
        "risk of leaving",
        "likely to cancel",
        "will cancel",
        "stop using",
    )

    if not _has(query, churn_terms):
        return False

    if is_policy_question(query):
        return False

    return True


def is_retention_request(user_query: str) -> bool:
    if not isinstance(user_query, str):
        return False

    query = user_query.lower()

    return _has(
        query,
        (
            "retention",
            "retain",
            "offer",
            "offers",
            "policy",
            "policies",
            "guideline",
            "guidelines",
            "guidance",
            "recommend",
            "reduce churn",
            "prevent churn",
            "discount",
            "give",
            "qualify",
            "qualif",
            "approval",
            "approve",
            "promise",
            "communicat",
            "email",
            "message",
            "benefit",
            "strategy",
            "talk to",
        ),
    )


def is_offer_recommendation_request(user_query: str) -> bool:
    if not isinstance(user_query, str):
        return False

    query = user_query.lower()

    return _has(
        query,
        (
            "offer",
            "recommend",
            "give",
            "discount",
            "qualify",
            "qualif",
            "what can we",
            "retention strategy",
        ),
    )


def is_off_topic(
    user_query: str,
    customer_data: dict[str, Any],
) -> bool:
    if customer_data:
        return False

    return not (
        is_churn_analysis_request(user_query)
        or is_retention_request(user_query)
        or is_policy_question(user_query)
    )


TEXT_CUSTOMER_QUESTION = (
    "I cannot read customer facts typed in chat. Load the record in the "
    "Customer 360 page, or with /sample or /customer in the CLI, then "
    "ask again."
)


def describes_customer_in_text(
    user_query: str,
    customer_data: dict[str, Any],
) -> bool:
    """True when the message describes a record that the agent cannot read."""

    if customer_data or not isinstance(user_query, str):
        return False

    query = user_query.lower()

    has_values = re.search(
        r"\b(has been (with us|a customer)|pays?|dollars?|"
        r"per month|monthly)\b",
        query,
    )

    return bool(
        has_values
        and (
            is_churn_analysis_request(user_query)
            or is_retention_request(user_query)
        )
    )


def is_what_if_request(user_query: str) -> bool:
    if not isinstance(user_query, str):
        return False

    query = user_query.lower()

    return _has(
        query,
        (
            "what if",
            "what would",
            "if she",
            "if he",
            "if they",
            "if the customer",
            "if this customer",
            "were to",
            "moved to",
            "switched to",
            "changed to",
            "would be",
        ),
    )


def extract_overrides(
    user_query: str,
    customer_data: dict[str, Any],
) -> dict[str, Any]:
    """Read simple scenario values (contract, internet, support) from text."""

    if not isinstance(user_query, str) or not is_what_if_request(user_query):
        return {}

    query = user_query.lower()
    overrides = {}

    contracts = contracts_in_query(query)
    if contracts:
        overrides["Contract"] = contracts[-1]

    if "internet" in query:
        if "fiber" in query:
            overrides["InternetService"] = "Fiber optic"
        elif re.search(r"\bno internet\b", query):
            overrides["InternetService"] = "No"
        elif re.search(r"\bdsl\b", query):
            overrides["InternetService"] = "DSL"

    if "tech support" in query or "technical support" in query:
        if re.search(r"(no|without|remove|drop)\s+(tech|technical)\s+support", query):
            overrides["TechSupport"] = "No"
        elif re.search(r"(with|add|has|have|enable)\s+(tech|technical)\s+support", query):
            overrides["TechSupport"] = "Yes"

    return {
        field: value
        for field, value in overrides.items()
        if customer_data.get(field) != value
    }


def build_vector_query(
    customer_data: dict[str, Any],
    user_query: str,
    risk_level: str | None = None,
) -> str:
    parts = []

    contract = customer_data.get("Contract")
    internet_service = customer_data.get("InternetService")

    # Only a risk level produced by the ML tool is evidence.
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

    named_contracts = contracts_in_query(user_query)

    # A comparison needs one query per named contract type.
    if len(named_contracts) >= 2:
        return {"contracts": named_contracts}

    ml_prediction = get_successful_ml_prediction(tool_results)

    if ml_prediction:
        risk_level = ml_prediction.get("risk_level")

        if risk_level:
            contract = (
                named_contracts[0]
                if named_contracts
                else customer_data.get("Contract")
            )

            if isinstance(contract, str) and contract.strip():
                return {
                    "risk_level": risk_level,
                    "contract": contract.strip(),
                }

            return {"risk_level": risk_level}

    contract = customer_data.get("Contract") or proposed_input.get("contract")

    if not contract and named_contracts:
        contract = named_contracts[0]

    if isinstance(contract, str):
        contract = contract.strip()
    else:
        contract = None

    service = normalize_service(
        proposed_input.get("service"),
        user_query,
    )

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
    ml_prediction = get_successful_ml_prediction(tool_results)
    risk_level = ml_prediction.get("risk_level") if ml_prediction else None

    if is_off_topic(user_query, customer_data):
        return (
            "final",
            "The request has no churn or retention topic.",
            {},
        )

    if describes_customer_in_text(user_query, customer_data):
        return (
            "ask_user",
            "The customer record is described in the message, not loaded.",
            {"question": TEXT_CUSTOMER_QUESTION},
        )

    churn_requested = is_churn_analysis_request(user_query)
    retention_requested = is_retention_request(user_query)

    if churn_requested and "ml_prediction" not in attempted:
        if not missing_fields:
            return (
                "ml_prediction",
                "Churn analysis requested and all required fields are available.",
                {"customer_data": customer_data},
            )

        return (
            "ask_user",
            "Churn prediction requested but required customer fields are missing.",
            {},
        )

    # A what-if question needs the changed prediction after the current one.
    if ml_prediction and is_what_if_request(user_query):
        overrides = extract_overrides(user_query, customer_data)
        scenario = get_scenario_prediction(tool_results)

        if overrides and not scenario:
            return (
                "ml_prediction",
                "A changed customer value was requested.",
                {"customer_data": customer_data, "overrides": overrides},
            )

    # A complete customer with an offer request needs the risk level before
    # customer-specific offers can be selected.
    if (
        is_offer_recommendation_request(user_query)
        and customer_data
        and not missing_fields
        and "ml_prediction" not in attempted
    ):
        return (
            "ml_prediction",
            "Predict the customer's churn risk before selecting offers.",
            {"customer_data": customer_data},
        )

    if is_offer_recommendation_request(user_query) and "graph_query" not in attempted:
        graph_input = build_graph_input(state)

        if graph_input:
            return (
                "graph_query",
                "The request asks for offers and grounded graph input is available.",
                graph_input,
            )

    if retention_requested and "vector_search" not in attempted:
        return (
            "vector_search",
            "Retrieving relevant retention policies and guidance.",
            {
                "query": build_vector_query(
                    customer_data, user_query, risk_level
                ),
                "top_k": DEFAULT_TOP_K,
            },
        )

    standalone_churn_prediction = (
        churn_requested
        and "ml_prediction" in attempted
        and not retention_requested
    )

    if standalone_churn_prediction:
        return (
            "final",
            "The standalone churn prediction is complete.",
            {},
        )

    if "graph_query" not in attempted:
        graph_input = build_graph_input(state)

        if graph_input:
            return (
                "graph_query",
                "Available customer information supports a Graph query.",
                graph_input,
            )

    if "vector_search" not in attempted:
        return (
            "vector_search",
            "Retrieving relevant supporting documents.",
            {
                "query": build_vector_query(
                    customer_data, user_query, risk_level
                ),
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

def call_key(action: str, tool_input: dict[str, Any]) -> tuple:
    """A compact fingerprint of one tool call, used to spot repeats."""

    if action == "ml_prediction":
        overrides = tool_input.get("overrides")

        if isinstance(overrides, dict) and overrides:
            return (
                "ml_prediction",
                json.dumps(overrides, sort_keys=True, default=str),
            )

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

        # Older records did not store the input. Treat a missing input
        # as "unknown" so the same tool is not blindly run again.
        if not tool_input and action in {"vector_search", "graph_query"}:
            keys.add((action, "unknown"))

    return keys


def is_duplicate_call(key: tuple, keys: set[tuple]) -> bool:
    return key in keys or (key[0], "unknown") in keys


def _ask_for_fields(reason: str) -> tuple[str, str, dict[str, Any]]:
    return ("ask_user", reason, {})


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

    missing_fields = get_missing_ml_fields(customer_data)
    keys = previous_call_keys(tool_results)
    current_prediction = get_successful_ml_prediction(tool_results)

    if is_off_topic(user_query, customer_data):
        return (
            "final",
            "The request has no churn or retention topic.",
            {},
        )

    if describes_customer_in_text(user_query, customer_data):
        return (
            "ask_user",
            "The customer record is described in the message, not loaded.",
            {"question": TEXT_CUSTOMER_QUESTION},
        )

    # Only unsafe choices are rejected. Everything else is the LLM's.
    if proposed_action not in VALID_ACTIONS:
        action, reason, tool_input = choose_fallback_action(state)
        return action, f"Invalid LLM action. {reason}", tool_input

    if proposed_action == "final":
        if (
            not tool_results
            and is_churn_analysis_request(user_query)
            and missing_fields
        ):
            return _ask_for_fields(
                "Churn prediction needs customer fields that are missing."
            )

        if customer_data and not missing_fields:
            attempted = get_attempted_actions(tool_results)

            if (
                is_offer_recommendation_request(user_query)
                and "ml_prediction" not in attempted
            ):
                return (
                    "ml_prediction",
                    "Predict the customer's churn risk before selecting offers.",
                    {"customer_data": customer_data},
                )

            if (
                is_offer_recommendation_request(user_query)
                and "ml_prediction" in get_successful_actions(tool_results)
                and "graph_query" not in attempted
            ):
                graph_input = build_graph_input(state)

                if graph_input:
                    return (
                        "graph_query",
                        "The request asks for offers; retrieve them from the graph.",
                        graph_input,
                    )

        return (
            "final",
            "The LLM decided that the available evidence is sufficient.",
            {},
        )

    if proposed_action == "ask_user":
        question = proposed_input.get("question")
        question_text = (
            question.strip() if isinstance(question, str) else ""
        )

        # A plain policy question is answered from the documents.
        if not tool_results and is_policy_question(user_query):
            return (
                "vector_search",
                "A policy question is answered from the retention documents.",
                {
                    "query": build_vector_query(customer_data, user_query),
                    "top_k": DEFAULT_TOP_K,
                },
            )

        # Once a tool has returned evidence, answer from it instead of
        # asking a question the user cannot follow up on.
        if tool_results:
            action, reason, tool_input = choose_fallback_action(state)
            return (
                action,
                "Evidence is available; the answer is written from it. "
                + reason,
                tool_input,
            )

        # A complete record does not need another customer field.
        if customer_data and not missing_fields:
            action, reason, tool_input = choose_fallback_action(state)
            return (
                action,
                "The customer record is complete; no question is needed. "
                + reason,
                tool_input,
            )

        # An ask with no question is not useful. When evidence is
        # available, or the request is unrelated, finish instead.
        if not question_text and (
            tool_results
            or not (
                is_churn_analysis_request(user_query)
                or is_retention_request(user_query)
            )
        ):
            return (
                "final",
                "The LLM asked without a concrete question; finishing with the available evidence.",
                {},
            )

        tool_input = {"question": question_text} if question_text else {}

        return (
            "ask_user",
            "The LLM asked the user for more information.",
            tool_input,
        )

    if proposed_action == "ml_prediction":
        if missing_fields:
            return _ask_for_fields(
                "Cannot run ML because required customer fields are missing."
            )

        overrides = proposed_input.get("overrides")

        if not isinstance(overrides, dict) or not overrides:
            overrides = None

        # Overrides are only valid for an explicit what-if question.
        if overrides and not is_what_if_request(user_query):
            overrides = None

        if overrides and current_prediction is None:
            overrides = None

        if (
            overrides is None
            and current_prediction is not None
            and is_what_if_request(user_query)
        ):
            overrides = extract_overrides(user_query, customer_data) or None

        tool_input = {"customer_data": customer_data}

        if overrides:
            tool_input["overrides"] = overrides

        if is_duplicate_call(call_key("ml_prediction", tool_input), keys):
            action, reason, tool_input = choose_fallback_action(state)
            return action, f"ML already ran for this customer. {reason}", tool_input

        reason = "LLM selected ML prediction and all required fields are available."

        if overrides:
            reason = "A what-if prediction was requested."

        return "ml_prediction", reason, tool_input

    # A complete customer with an explicit offer request needs the risk
    # level before a customer-specific graph query.

    if proposed_action == "vector_search":
        query = proposed_input.get("query")

        if not isinstance(query, str) or not query.strip():
            risk_level = (
                current_prediction.get("risk_level")
                if current_prediction
                else None
            )
            query = build_vector_query(customer_data, user_query, risk_level)

        top_k = proposed_input.get("top_k", DEFAULT_TOP_K)

        try:
            top_k = int(float(top_k))
        except (TypeError, ValueError, OverflowError):
            top_k = DEFAULT_TOP_K

        top_k = max(1, min(top_k, MAX_TOP_K))

        tool_input = {"query": query.strip(), "top_k": top_k}

        if is_duplicate_call(call_key("vector_search", tool_input), keys):
            action, reason, tool_input = choose_fallback_action(state)
            return action, f"This vector search already ran. {reason}", tool_input

        return (
            "vector_search",
            "LLM selected semantic retrieval.",
            tool_input,
        )

    if proposed_action == "graph_query":
        if (
            customer_data
            and not missing_fields
            and "ml_prediction" not in get_attempted_actions(tool_results)
            and is_offer_recommendation_request(user_query)
            and re.search(
                r"\b(this customer|the customer|analy[sz]e|her|his|their)\b",
                user_query.lower(),
            )
        ):
            return (
                "ml_prediction",
                "Predict this customer's churn risk before selecting offers.",
                {"customer_data": customer_data},
            )

        graph_input = build_graph_input(state, proposed_input)

        if not graph_input:
            action, reason, tool_input = choose_fallback_action(state)
            return (
                action,
                f"Graph query has insufficient grounded input. {reason}",
                tool_input,
            )

        if is_duplicate_call(call_key("graph_query", graph_input), keys):
            action, reason, tool_input = choose_fallback_action(state)
            return action, f"This graph query already ran. {reason}", tool_input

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
