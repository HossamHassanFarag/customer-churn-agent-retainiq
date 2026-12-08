"""Build the final answer from tool results.

The code writes every fact. The LLM may add a short explanation, which
is checked against those facts before it is shown.
"""

from __future__ import annotations

import re
from typing import Any

from src.agent.decision import (
    TOOL_ACTIONS,
    get_attempted_actions,
    get_failed_actions,
    get_scenario_prediction,
    get_successful_actions,
    get_successful_ml_prediction,
    is_churn_analysis_request,
    is_offer_recommendation_request,
    is_policy_question,
    is_retention_request,
    is_tool_result_successful,
    is_what_if_request,
    get_tool_payload,
)
from src.graph.offer_data import OFFERS


HELP_MESSAGE = (
    "RetainIQ can predict customer churn, retrieve retention policies, "
    "and look up retention offers. Please ask a question about a "
    "customer or a policy."
)

FINAL_NOTICE = (
    "Discounts, approvals or offers not listed above are not confirmed "
    "by the system data."
)

SUMMARY_SYSTEM_PROMPT = """
You answer the user's question using only the verified facts in the message.

Answer directly in one to three plain sentences, without a list or Markdown.
Use only values, risk levels and offer names in the facts. If the facts do
not answer the question, say so plainly.
"""

FACT_NUMBER = re.compile(r"-?\d+(?:\.\d+)?%?")
RISK_CLAIM = re.compile(
    r"\b(high|medium|low)(?:[\s-]+\w+){0,2}[\s-]+risk\b"
    r"|\brisk(?: level)?(?: is|:)?\s+(high|medium|low)\b", re.I)
NEGATED_RISK = re.compile(r"\b(?:not|never|isn't|aren't|no longer)\b[^.]{0,40}?\b(?:high|medium|low)[\s-]+risk\b", re.I)
POLICY_WORDS = re.compile(r"\b(polic(?:y|ies)|documents?|guidelines?)\b", re.I)
UNSAFE_WORDS = re.compile(r"\b(discount\w*|free|promis\w*|guarantee\w*|approv\w*)\b", re.I)
ELIGIBLE_CLAIM = re.compile(r"\b(?:is|are|was|were|be|becomes?)\s+(?!not\b)(?:eligible|entitled)\b|(?<!not )\beligible\b(?=\s+for\b)|(?<!not )\bqualif(?:y|ies|ied)\b", re.I)
OFFER_CLAIM = re.compile(r"(?i:\boffers?\s+(?:the\s+|a\s+|an\s+)?)([A-Z][\w'-]*(?:\s+[A-Z][\w'-]*){0,3})")
NO_OFFERS = re.compile(r"\bno\b[^.]{0,40}\boffers?\b", re.I)
CHURN_CLAIM = re.compile(
    r"\b(?:will|would|is likely to|are likely to|going to|about to|"
    r"predicted to)\b[^.]{0,40}\b(?:churn|cancel|leave|stay|walk)\b", re.I)
NOT_CHURNING = re.compile(r"\b(?:not|never|won't|will not)\b[^.]{0,20}\bchurn\b", re.I)


def _format_probability(value: Any) -> str:
    try:
        number = float(value)

        if 0 <= number <= 1:
            return f"{number * 100:.2f}%"

        return f"{number:.2f}%"

    except (TypeError, ValueError):
        return "Unavailable"


def _format_number(value: Any) -> str:
    try:
        return f"{float(value):.4f}".rstrip("0").rstrip(".")
    except (TypeError, ValueError):
        return str(value)


def _churn_lines(state: dict[str, Any]) -> list[str]:
    tool_results = state.get("tool_results", [])
    user_query = state.get("user_query", "")
    customer_data = state.get("customer_data", {})
    attempted = get_attempted_actions(tool_results)

    if (
        "ml_prediction" not in attempted
        and not is_churn_analysis_request(user_query)
    ):
        return []

    lines = ["", "Churn Assessment:"]
    current = get_successful_ml_prediction(tool_results)
    scenario = get_scenario_prediction(tool_results)

    if current:
        lines.append(f"- Prediction: {current.get('prediction')}")
        lines.append(
            f"- Churn probability: "
            f"{_format_probability(current.get('churn_probability'))} "
            f"({_format_number(current.get('churn_probability'))})"
        )
        lines.append(f"- Risk level: {current.get('risk_level')}")
    else:
        lines.append("- No churn prediction was run.")

    if scenario:
        overrides = scenario.get("overrides", {})

        for field, value in overrides.items():
            old = customer_data.get(field)
            lines.append(
                f"- Changed value: {field} = {value} "
                f"(current: {old})"
            )

        if scenario.get("success"):
            payload = scenario.get("payload", {})
            lines.append(
                f"- Scenario prediction: {payload.get('prediction')}"
            )
            lines.append(
                f"- Scenario churn probability: "
                f"{_format_probability(payload.get('churn_probability'))} "
                f"({_format_number(payload.get('churn_probability'))})"
            )
            lines.append(
                f"- Scenario risk level: {payload.get('risk_level')}"
            )
        else:
            lines.append(
                "- The requested scenario change could not be applied."
            )
    elif is_what_if_request(user_query) and current:
        lines.append(
            "- The requested scenario change could not be applied to the "
            "customer record."
        )

    return lines


def _offer_entries(
    tool_results: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    entries = []
    seen = set()

    for item in tool_results:
        if (
            not isinstance(item, dict)
            or item.get("action") != "graph_query"
            or not is_tool_result_successful(item)
        ):
            continue

        payload = get_tool_payload(item)
        values = payload.get("offers")

        if not isinstance(values, list):
            values = payload.get("results", [])

        if not isinstance(values, list):
            continue

        for value in values:
            if isinstance(value, dict):
                name = value.get("name") or value.get("offer")
                description = value.get("description", "")
                source = value.get("source")
            else:
                name = value
                description = ""
                source = None

            if not name:
                continue

            key = (name, source or "")

            if key in seen:
                continue

            seen.add(key)
            entries.append(
                {
                    "name": name,
                    "description": description,
                    "source": source,
                }
            )

    return entries


def _excerpt(text: str, limit: int = 220) -> str:
    text = re.sub(r"\s+", " ", str(text)).strip()
    text = re.sub(r"#+\s*", "", text)
    sentences = re.split(r"(?<=[.!?])\s+", text)
    parts = []
    length = 0

    for sentence in sentences:
        if parts and length + len(sentence) > limit:
            break

        parts.append(sentence)
        length += len(sentence) + 1

    excerpt = " ".join(parts)

    if len(excerpt) > limit:
        excerpt = excerpt[:limit].rstrip() + "..."

    return excerpt


def _policy_entries(
    tool_results: list[dict[str, Any]],
) -> list[dict[str, str]]:
    entries = []
    seen = set()

    for item in tool_results:
        if (
            not isinstance(item, dict)
            or item.get("action") != "vector_search"
            or not is_tool_result_successful(item)
        ):
            continue

        payload = get_tool_payload(item)
        values = payload.get("results", [])

        if not isinstance(values, list):
            continue

        for document in values:
            if not isinstance(document, dict):
                continue

            text = (
                document.get("document")
                or document.get("content")
                or document.get("text")
            )

            if not text:
                continue

            excerpt = _excerpt(text)
            source = str(document.get("source") or "unknown")
            key = (excerpt, source)

            if key in seen:
                continue

            seen.add(key)
            entries.append({"excerpt": excerpt, "source": source})

    return entries


def _comparison_contracts(
    tool_results: list[dict[str, Any]],
) -> list[str]:
    """Contract types named in a comparison graph query."""

    contracts = []

    for item in tool_results:
        if (
            not isinstance(item, dict)
            or item.get("action") != "graph_query"
            or not is_tool_result_successful(item)
        ):
            continue

        tool_input = item.get("tool_input", {})

        if not isinstance(tool_input, dict):
            continue

        for contract in tool_input.get("contracts") or []:
            if contract not in contracts:
                contracts.append(contract)

    return contracts


def _failure_lines(
    tool_results: list[dict[str, Any]],
) -> list[str]:
    lines = []

    for item in tool_results:
        if not isinstance(item, dict):
            continue

        action = item.get("action")

        if action not in TOOL_ACTIONS or is_tool_result_successful(item):
            continue

        payload = get_tool_payload(item)
        result = item.get("result", {})
        error = (
            (result.get("error") if isinstance(result, dict) else None)
            or payload.get("error")
            or "did not return a successful result."
        )
        invalid = payload.get("invalid_fields") or []

        line = f"- {action}: {error}"

        if invalid:
            line += " Invalid fields: " + ", ".join(
                str(field) for field in invalid
            ) + "."

        lines.append(line)

    return lines


def _cap_lines(state: dict[str, Any]) -> list[str]:
    tool_results = state.get("tool_results", [])
    attempted = get_attempted_actions(tool_results)
    failed = get_failed_actions(tool_results)
    found = sorted(
        action
        for action in get_successful_actions(tool_results)
    )
    not_run = sorted(TOOL_ACTIONS - attempted)

    return [
        "",
        "Iteration limit reached:",
        "- Found: " + (
            ", ".join(found) if found else "no successful tool evidence"
        ),
        "- Failed or unavailable: " + (
            ", ".join(sorted(failed)) if failed else "none"
        ),
        "- Tools not run: " + (
            ", ".join(not_run) if not_run else "none"
        ),
    ]


def build_final_facts(state: dict[str, Any]) -> str:
    tool_results = state.get("tool_results", [])
    user_query = state.get("user_query", "")
    attempted = get_attempted_actions(tool_results)

    if not attempted:
        return HELP_MESSAGE

    lines = ["RetainIQ - Customer Retention Analysis"]

    lines.extend(_churn_lines(state))

    if "graph_query" in attempted:
        offers = _offer_entries(tool_results)
        lines.extend(["", "Offers returned by the graph:"])

        if offers:
            for offer in offers:
                line = f"- {offer['name']}"

                if offer["source"]:
                    line += f" (source: {offer['source']})"

                if offer["description"]:
                    line += f": {offer['description']}"

                lines.append(line)
        else:
            lines.append("- No offers were returned by the graph.")

        contracts = _comparison_contracts(tool_results)

        if contracts:
            lines.extend(["", "Comparison by contract:"])

            for contract in contracts:
                names = [
                    offer["name"]
                    for offer in offers
                    if offer["source"] == contract
                ]
                lines.append(
                    f"- {contract}: "
                    + (", ".join(names) if names else "no offers returned.")
                )

    if "vector_search" in attempted:
        policies = _policy_entries(tool_results)
        lines.extend(["", "Policy excerpts:"])

        if policies:
            for policy in policies:
                lines.append(
                    f'- "{policy["excerpt"]}" '
                    f"(source: {policy['source']})"
                )
        else:
            lines.append("- No policy excerpts were retrieved.")

    failures = _failure_lines(tool_results)

    if failures:
        lines.extend(["", "Unavailable Components:", *failures])

    # Say what did not run when the request needed that evidence.
    missing = []

    if (
        "ml_prediction" not in get_successful_actions(tool_results)
        and (
            "ml_prediction" in attempted
            or is_churn_analysis_request(user_query)
        )
    ):
        missing.append("No churn prediction was run.")

    if (
        "graph_query" not in get_successful_actions(tool_results)
        and (
            "graph_query" in attempted
            or is_offer_recommendation_request(user_query)
        )
    ):
        missing.append("No offers were retrieved from the graph.")

    if (
        "vector_search" not in get_successful_actions(tool_results)
        and (
            "vector_search" in attempted
            or is_retention_request(user_query)
            or is_policy_question(user_query)
        )
    ):
        missing.append("No policy excerpts were retrieved.")

    if missing:
        lines.extend(["", "Not done:", *[f"- {item}" for item in missing]])

    if state.get("iteration", 0) >= 5:
        lines.extend(_cap_lines(state))

    lines.extend(["", FINAL_NOTICE])

    return "\n".join(lines)


def summary_problem(
    text: Any, facts: str, question: str = ""
) -> str | None:
    """Return why an LLM answer is unsafe, or None when it is grounded."""
    if not isinstance(text, str) or not text.strip():
        return "the answer is not text"
    text = text.strip().strip('"').strip()
    if len(text) > 600 or text[0] in "{[":
        return "the answer is empty, too long or JSON"
    def numbers(source: str) -> list[float]:
        return [float(value.rstrip("%")) for value in FACT_NUMBER.findall(source)]
    typed = set(numbers(question))
    known = {value for value in numbers(facts) if value not in typed}
    known |= {value / 100 for value in known if 0 <= value <= 100}
    known |= {value * 100 for value in known if 0 <= value <= 1}
    if any(value not in known for value in numbers(text)):
        return "a number is not in the facts"
    lower, facts_lower = text.lower(), facts.lower()
    prediction = re.search(r"(?im)^-\s+(?:Scenario )?prediction:\s*(\w+)", facts)
    allowed = {value.lower() for value in re.findall(
        r"(?im)^-\s+(?:Scenario )?risk level:\s*(High|Medium|Low)", facts)}
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        sentence = NEGATED_RISK.sub("", sentence)
        if POLICY_WORDS.search(sentence):
            continue
        claimed = {(a or b).lower() for a, b in RISK_CLAIM.findall(sentence)}
        if claimed and any(value in facts.split("Policy excerpts:", 1)[-1].lower() for value in claimed) and not re.search(r"\b(?:the|this) customer\b", sentence.lower()):
            continue
        if claimed and not prediction:
            return "a risk level is stated but no prediction ran"
        if claimed and not claimed <= allowed:
            return "the risk level does not match the prediction"
        if not prediction and CHURN_CLAIM.search(sentence):
            return "a churn outcome is stated but no prediction ran"
    if prediction:
        churning = prediction.group(1).lower().startswith("y")
        if (NOT_CHURNING if churning else CHURN_CLAIM).search(lower):
            return "the answer says the opposite of the prediction"
    for name in list(OFFERS) + OFFER_CLAIM.findall(text):
        if name.lower() in lower and name.lower() not in facts_lower:
            return f"the offer {name} was not returned"
    has_offers = ("Offers returned by the graph:" in facts
                  and "No offers were returned by the graph." not in facts)
    if NO_OFFERS.search(text) and has_offers:
        return "the answer says no offers although the graph returned some"
    if UNSAFE_WORDS.search(text):
        return "discount, free item, promise, guarantee or approval wording"
    if not has_offers and ELIGIBLE_CLAIM.search(text):
        return "eligibility is claimed but no offers were returned"
    return None


def should_ask_for_summary(state: dict[str, Any]) -> bool:
    tool_results = state.get("tool_results", [])

    if state.get("iteration", 0) >= 5:
        return False

    if not get_successful_actions(tool_results):
        return False

    if any(
        isinstance(item, dict)
        and item.get("action") == "ml_prediction"
        and not is_tool_result_successful(item)
        for item in tool_results
    ):
        return False

    return True
