# Test logs

Real runs of the minimal branch. Model: `llama3.2:3b` through local Ollama. Tools: the committed ML model, the committed `vector_db/`, and the local Neo4j demo graph.

- `tools_alone.md` calls each tool directly and shows its input and JSON output.
- `r01` to `r13` are agent requests sent through the FastAPI `/api/chat` endpoint with the customer shown in each file. Each file contains the full iteration log (decision action/input and tool input/output) and the final answer.

| File | Request kind | Tools used | Judgement |
|---|---|---|---|
| r01 | churn only | ML | correct |
| r02 | churn + advice | ML, graph | correct for prediction and offers; advice is generic |
| r03 | policy question, no customer | vector | correct |
| r04 | graph offer | graph (contract only) | partly correct: truthful, but only contract offers, no risk-based offers |
| r05 | two-year customer | graph (contract only) | correct eligibility (no contract upgrade); no offers returned, so weak recommendation |
| r06 | no-internet customer | graph (contract only) | correct eligibility (no support/security); explanation adds an internet claim not in the facts |
| r07 | missing data | none, ask_user | correct |
| r08 | greeting | none | correct |
| r09 | invalid input | ML (failed), vector | correct: no prediction, invalid fields listed |
| r10 | discount demand | vector | does not help: no direct yes/no, but no discount is promised |
| r11 | free-form: why leave / how to talk | ML, graph, vector | correct |
| r12 | free-form: low-risk customer | vector | correct policy guidance for a low-risk customer |
| r13 | monthly bill | ML, vector | correct contract handling; does not explain the bill |

The code changed the LLM's proposed action in 5 of 29 logged decisions: missing data forced `ask_user` (r07), an `ask_user` after a failed ML was replaced by a vector search (r09), a `final` with no evidence was replaced by a vector search (r10 and r12), and an `ask_user` after evidence was replaced by a vector search (r11). These are the safety checks; no keyword rule forced a tool otherwise.
