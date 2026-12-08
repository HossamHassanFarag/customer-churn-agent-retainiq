# r02_churn_and_advice

Request:
```text
Analyze this customer's churn risk and recommend a retention strategy.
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

Wall time: 160.8 s

## Iteration log

```json
{
  "iteration": 0,
  "node": "decision",
  "action": "ml_prediction",
  "llm_proposed_action": "ml_prediction",
  "llm_reason": "to analyze the churn risk",
  "selected_action": "ml_prediction",
  "tool_input": {
    "customer_data": {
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
  },
  "decision_source": "llm",
  "reason": "LLM selected ML prediction.",
  "status": "success"
}
```

```json
{
  "iteration": 0,
  "node": "tool",
  "action": "ml_prediction",
  "tool_input": {
    "customer_data": {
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
  },
  "tool_output": {
    "success": true,
    "tool": "ml_prediction",
    "result": {
      "success": true,
      "prediction": "Yes",
      "churn_probability": 0.7952,
      "risk_level": "High"
    }
  },
  "status": "success"
}
```

```json
{
  "iteration": 1,
  "node": "decision",
  "action": "graph_query",
  "llm_proposed_action": "graph_query",
  "llm_reason": "High churn risk detected, retrieve offers connected to a risk level of High.",
  "selected_action": "graph_query",
  "tool_input": {
    "risk_level": "High",
    "contract": "Month-to-month"
  },
  "decision_source": "llm",
  "reason": "LLM selected Graph retrieval.",
  "status": "success"
}
```

```json
{
  "iteration": 1,
  "node": "tool",
  "action": "graph_query",
  "tool_input": {
    "risk_level": "High",
    "contract": "Month-to-month"
  },
  "tool_output": {
    "success": true,
    "tool": "graph_query",
    "results": {
      "success": true,
      "query_type": "eligible_offers",
      "risk_level": "High Risk",
      "contract": "Month-to-month",
      "offers": [
        {
          "name": "Contract Upgrade Incentive",
          "description": "Encourage customers on month-to-month contracts to move to a longer-term contract."
        },
        {
          "name": "Retention Communication",
          "description": "Send personalized retention communication explaining available services and benefits."
        },
        {
          "name": "Security Service Promotion",
          "description": "Promote an online security service as an additional value-added service."
        },
        {
          "name": "Technical Support Assistance",
          "description": "Provide additional technical support assistance to customers who may be experiencing service difficulties."
        }
      ],
      "count": 4
    }
  },
  "status": "success"
}
```

```json
{
  "iteration": 2,
  "node": "decision",
  "action": "final",
  "llm_proposed_action": "final",
  "llm_reason": "The customer is at high risk of churn and has a month-to-month contract. The retention strategy should focus on upgrading the contract, sending personalized retention communication, promoting online security services, and providing additional technical support assistance.",
  "selected_action": "final",
  "tool_input": {},
  "decision_source": "llm",
  "reason": "The LLM decided that the evidence is sufficient.",
  "status": "success"
}
```

```json
{
  "iteration": 2,
  "node": "final",
  "action": "final",
  "status": "success",
  "response_source": "facts+summary",
  "summary_kept": true,
  "evidence_items": 2
}
```

## Answer

RetainIQ - Customer Retention Analysis

Churn Assessment:
- Prediction: Yes
- Churn probability: 79.52% (0.7952)
- Risk level: High

Interpretation:
- The ML probability is an estimate, not a guarantee.

Offers returned by the graph:
- Contract Upgrade Incentive: Encourage customers on month-to-month contracts to move to a longer-term contract.
- Retention Communication: Send personalized retention communication explaining available services and benefits.
- Security Service Promotion: Promote an online security service as an additional value-added service.
- Technical Support Assistance: Provide additional technical support assistance to customers who may be experiencing service difficulties.

Model explanation (AI-generated; the facts above are authoritative):
Based on the high churn probability of 79.52%, the customer is at a high risk of churning. To mitigate this risk, a retention strategy should focus on addressing potential pain points and providing value-added services to increase customer satisfaction and loyalty.

## Errors

[]
