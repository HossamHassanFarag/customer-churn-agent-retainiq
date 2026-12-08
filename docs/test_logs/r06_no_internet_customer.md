# r06_no_internet_customer

Request:
```text
What retention offers fit this customer with no internet service?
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
  "MultipleLines": "No phone service",
  "InternetService": "No",
  "OnlineSecurity": "No internet service",
  "OnlineBackup": "No internet service",
  "DeviceProtection": "No internet service",
  "TechSupport": "No internet service",
  "StreamingTV": "No internet service",
  "StreamingMovies": "No internet service",
  "Contract": "Month-to-month",
  "PaperlessBilling": "Yes",
  "PaymentMethod": "Electronic check",
  "MonthlyCharges": 29.85,
  "TotalCharges": 29.85
}
```

Wall time: 45.8 s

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
  "llm_reason": "The customer has no internet service, and the evidence collected does not provide a clear retention offer. The customer is on a month-to-month contract, and the only offer related to this contract is the Contract Upgrade Incentive, which encourages customers to move to a longer-term contract. However, this offer does not provide a clear retention incentive for customers with no internet service. Therefore, the final answer is that there is no clear retention offer for this customer.",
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
This customer may be eligible for a Contract Upgrade Incentive, which aims to encourage customers on month-to-month contracts to switch to a longer-term contract, potentially offering a more stable and cost-effective internet service.

## Errors

[]
