"""Dynamic LangGraph workflow for the RetainIQ retention agent."""

from __future__ import annotations

import json
import os

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_ollama import ChatOllama
from langgraph.graph import END, START, StateGraph

from src.agent.state import AgentState
from src.agent.tools import execute_tool
from src.agent.decision import (
    DECISION_SYSTEM_PROMPT,
    DEFAULT_TOP_K,
    MAX_ITERATIONS,
    MAX_TOP_K,
    REQUIRED_ML_FIELDS,
    TOOL_ACTIONS,
    VALID_ACTIONS,
    build_decision_context,
    build_graph_input,
    build_vector_query,
    call_key,
    choose_fallback_action,
    extract_json_object,
    get_attempted_actions,
    get_failed_actions,
    get_missing_ml_fields,
    get_successful_actions,
    get_successful_ml_prediction,
    get_tool_payload,
    is_churn_analysis_request,
    is_duplicate_call,
    is_offer_recommendation_request,
    is_retention_request,
    is_tool_result_successful,
    normalize_action,
    normalize_response_content,
    previous_call_keys,
    safe_json_parse,
    validate_decision,
)
from src.agent.answer import (
    SUMMARY_SYSTEM_PROMPT,
    build_final_facts,
    should_ask_for_summary,
    summary_problem,
)


PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)

load_dotenv(os.path.join(PROJECT_ROOT, ".env"))


def get_llm() -> ChatOllama:
    return ChatOllama(
        model=os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
        temperature=0,
        num_ctx=8192,
        client_kwargs={"timeout": 120},
    )


# ============================================================
# DECISION NODE
# ============================================================

def decision_node(state: AgentState) -> dict:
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
    llm_retried = False

    history = state.get("messages", [])

    if not isinstance(history, list):
        history = []

    state_message = HumanMessage(
        content=(
            "Current agent state:\n"
            + json.dumps(
                build_decision_context(state),
                ensure_ascii=False,
                indent=2,
                default=str,
            )
        )
    )

    try:
        response = get_llm().invoke([
            SystemMessage(content=DECISION_SYSTEM_PROMPT),
            *history,
            state_message,
        ])
        raw_response = normalize_response_content(response)
        llm_proposal = safe_json_parse(raw_response)

        # Give a small model one chance to correct a malformed reply.
        parse_failed = llm_proposal.get("_parse_error")
        unknown_action = (
            not parse_failed
            and normalize_action(llm_proposal.get("action"))
            not in VALID_ACTIONS
        )

        if parse_failed or unknown_action:
            llm_retried = True
            correction = (
                "Your reply was not valid JSON. Reply with ONLY one JSON "
                "object using the keys action, reason, and tool_input."
                if parse_failed
                else "Your action was not allowed. Reply with ONLY one "
                "JSON object whose action is ml_prediction, "
                "vector_search, graph_query, ask_user, or final."
            )
            retry = get_llm().invoke([
                SystemMessage(content=DECISION_SYSTEM_PROMPT),
                *history,
                state_message,
                AIMessage(content=raw_response),
                HumanMessage(content=correction),
            ])
            retry_proposal = safe_json_parse(
                normalize_response_content(retry)
            )

            if not retry_proposal.get("_parse_error"):
                llm_proposal = retry_proposal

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

    if llm_retried:
        log["llm_retried"] = True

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

def tool_node(state: AgentState) -> dict:
    action = state.get("selected_action")
    tool_input = state.get("tool_input", {})
    customer_data = dict(state.get("customer_data", {}))
    iteration = state.get("iteration", 0)

    if action not in TOOL_ACTIONS:
        return {}

    if not isinstance(tool_input, dict):
        tool_input = {}

    overrides = tool_input.get("overrides")

    if not isinstance(overrides, dict) or not overrides:
        overrides = None

    try:
        if action == "ml_prediction":
            arguments = {
                "action": "ml_prediction",
                "customer_data": customer_data,
            }

            if overrides:
                arguments["overrides"] = overrides

            result = execute_tool(**arguments)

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

        if action == "ml_prediction" and succeeded and not overrides:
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


# ============================================================
# FINAL NODE
# ============================================================

def final_node(state: AgentState) -> dict:
    """Write the facts from the tool results, then an optional summary."""

    tool_results = state.get("tool_results", [])
    final_source = "facts"
    llm_error = None
    summary = ""

    if state.get("iteration", 0) >= MAX_ITERATIONS:
        final_source = "iteration_limit"
    elif not tool_results:
        final_source = "no_evidence"

    answer = build_final_facts(state)

    if should_ask_for_summary(state):
        try:
            response = get_llm().invoke([
                SystemMessage(content=SUMMARY_SYSTEM_PROMPT),
                HumanMessage(content=f"Question:\n{state.get('user_query', '')}\n\nVerified facts:\n{answer}"),
            ])
            candidate = normalize_response_content(response)
            problem = summary_problem(candidate, answer, state.get("user_query", ""))

            if problem is None:
                summary = candidate.strip().strip('"').strip()
                final_source = "facts+summary"
            elif candidate:
                print(f"\nSummary rejected ({problem}) for "
                      f"{state.get('user_query')!r}. Generated text was:", flush=True)
                print(candidate, flush=True)

        except Exception as exc:
            llm_error = str(exc)

    if summary:
        answer += "\n\nModel explanation (AI-generated; the facts above are authoritative):\n" + summary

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
        "evidence_items": len(tool_results),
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

def ask_user_node(state: AgentState) -> dict:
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
            + "\n\nLoad the customer in the Customer 360 page, or with "
            "/sample or /customer in the CLI. Customer facts typed in "
            "chat are not read."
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
    customer_data: dict | None = None,
) -> dict:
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
