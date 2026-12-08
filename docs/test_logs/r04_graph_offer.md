# r04_graph_offer

Request:
```text
Which retention offers apply to this customer?
```

Customer:
```json
{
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
  "TotalCharges": 29.85
}
```

Wall time: 33.6 s

## Iteration log

```json
{
  "iteration": 0,
  "node": "decision",
  "action": "graph_query",
  "llm_proposed_action": "graph_query",
  "llm_reason": "to retrieve retention offers connected to the customer contract",
  "selected_action": "graph_query",
  "tool_input": {
    "contract": "Month-to-month"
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
    "contract": "Month-to-month"
  },
  "tool_output": {
    "success": true,
    "tool": "graph_query",
    "results": {
      "success": true,
      "query_type": "related_offers",
      "service": null,
      "contract": "Month-to-month",
      "contracts": [
        "Month-to-month"
      ],
      "results": [
        {
          "relationship": "REQUIRES_CONTRACT",
          "source": "Month-to-month",
          "offer": "Contract Upgrade Incentive",
          "description": "Encourage customers on month-to-month contracts to move to a longer-term contract."
        }
      ],
      "count": 1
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
  "llm_reason": "The customer is eligible for the Contract Upgrade Incentive offer.",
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
  "response_source": "facts+summary",
  "summary_kept": true,
  "evidence_items": 1
}
```

## Answer

RetainIQ - Customer Retention Analysis

Offers returned by the graph:
- Contract Upgrade Incentive (source: Month-to-month): Encourage customers on month-to-month contracts to move to a longer-term contract.

Model explanation (AI-generated; the facts above are authoritative):
This customer is eligible for the Contract Upgrade Incentive offer, which aims to encourage customers on month-to-month contracts to upgrade to a longer-term contract.

## Errors

[]
