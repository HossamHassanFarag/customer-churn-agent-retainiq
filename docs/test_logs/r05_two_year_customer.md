# r05_two_year_customer

Request:
```text
This customer has been with us for two years. Which retention offers apply?
```

Customer:
```json
{
  "gender": "Male",
  "SeniorCitizen": 0,
  "Partner": "Yes",
  "Dependents": "No",
  "tenure": 24,
  "PhoneService": "Yes",
  "MultipleLines": "No",
  "InternetService": "DSL",
  "OnlineSecurity": "Yes",
  "OnlineBackup": "Yes",
  "DeviceProtection": "No",
  "TechSupport": "Yes",
  "StreamingTV": "No",
  "StreamingMovies": "No",
  "Contract": "Two year",
  "PaperlessBilling": "Yes",
  "PaymentMethod": "Electronic check",
  "MonthlyCharges": 65.0,
  "TotalCharges": 1560.0
}
```

Wall time: 31.1 s

## Iteration log

```json
{
  "iteration": 0,
  "node": "decision",
  "action": "graph_query",
  "llm_proposed_action": "graph_query",
  "llm_reason": "to retrieve offers connected to a risk level, service or contract",
  "selected_action": "graph_query",
  "tool_input": {
    "contract": "Two year"
  },
  "decision_source": "llm",
  "reason": "LLM selected Graph retrieval.",
  "status": "success"
}
```

```json
{
  "iteration": 0,
  "node": "tool",
  "action": "graph_query",
  "tool_input": {
    "contract": "Two year"
  },
  "tool_output": {
    "success": true,
    "tool": "graph_query",
    "results": {
      "success": true,
      "query_type": "related_offers",
      "service": null,
      "contract": "Two year",
      "contracts": [
        "Two year"
      ],
      "results": [],
      "count": 0
    }
  },
  "status": "success"
}
```

```json
{
  "iteration": 1,
  "node": "decision",
  "action": "final",
  "llm_proposed_action": "final",
  "llm_reason": "No safe call remains, evidence is sufficient.",
  "selected_action": "final",
  "tool_input": {},
  "decision_source": "llm",
  "reason": "The LLM decided that the evidence is sufficient.",
  "status": "success"
}
```

```json
{
  "iteration": 1,
  "node": "final",
  "action": "final",
  "status": "success",
  "response_source": "facts",
  "summary_kept": false,
  "evidence_items": 1
}
```

## Answer

RetainIQ - Customer Retention Analysis

Offers returned by the graph:
- No offers were returned by the graph.

## Errors

[]
