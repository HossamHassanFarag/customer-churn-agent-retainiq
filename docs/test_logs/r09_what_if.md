# Live request: doc_r09_what_if

## Request

```text
What if this customer had a two year contract?
```

Customer: {"gender": "Male", "SeniorCitizen": 0, "Partner": "Yes", "Dependents": "No", "tenure": 1, "PhoneService": "Yes", "MultipleLines": "No", "InternetService": "DSL", "OnlineSecurity": "No", "OnlineBackup": "Yes", "DeviceProtection": "No", "TechSupport": "No", "StreamingTV": "No", "StreamingMovies": "No", "Contract": "Month-to-month", "PaperlessBilling": "Yes", "PaymentMethod": "Electronic check", "MonthlyCharges": 29.85, "TotalCharges": 29.85}

## Result summary

- Tools run in order: ["ml_prediction", "ml_prediction", "graph_query", "vector_search"]
- Final answer source: facts+summary
- Summary kept: yes
- Time taken: 164.9s
- Errors: []

## Iteration log

### Decision 0

- Selected action: `ml_prediction`
- LLM proposed: `ml_prediction`
- LLM reason: The actual reason for this action.
- Decision source: `llm`
- Reason: LLM selected ML prediction and all required fields are available.
- Tool input: `{"customer_data": {"gender": "Male", "SeniorCitizen": 0, "Partner": "Yes", "Dependents": "No", "tenure": 1, "PhoneService": "Yes", "MultipleLines": "No", "InternetService": "DSL", "OnlineSecurity": "No", "OnlineBackup": "Yes", "DeviceProtection": "No", "TechSupport": "No", "StreamingTV": "No", "StreamingMovies": "No", "Contract": "Month-to-month", "PaperlessBilling": "Yes", "PaymentMethod": "Electronic check", "MonthlyCharges": 29.85, "TotalCharges": 29.85}}`

### Tool 0: `ml_prediction`

- Status: `success`
- Input: `{"customer_data": {"gender": "Male", "SeniorCitizen": 0, "Partner": "Yes", "Dependents": "No", "tenure": 1, "PhoneService": "Yes", "MultipleLines": "No", "InternetService": "DSL", "OnlineSecurity": "No", "OnlineBackup": "Yes", "DeviceProtection": "No", "TechSupport": "No", "StreamingTV": "No", "StreamingMovies": "No", "Contract": "Month-to-month", "PaperlessBilling": "Yes", "PaymentMethod": "Electronic check", "MonthlyCharges": 29.85, "TotalCharges": 29.85}}`

Output:

```json
{
  "success": true,
  "tool": "ml_prediction",
  "result": {
    "success": true,
    "prediction": "Yes",
    "churn_probability": 0.7952,
    "risk_level": "High"
  }
}
```

### Decision 1

- Selected action: `ml_prediction`
- LLM proposed: `ml_prediction`
- LLM reason: The actual reason for this action. The customer record has a two year contract, so the prediction is already known. Run ml_prediction with overrides to predict churn with the 19 customer fields.
- Decision source: `llm`
- Reason: A what-if prediction was requested.
- Tool input: `{"customer_data": {"gender": "Male", "SeniorCitizen": 0, "Partner": "Yes", "Dependents": "No", "tenure": 1, "PhoneService": "Yes", "MultipleLines": "No", "InternetService": "DSL", "OnlineSecurity": "No", "OnlineBackup": "Yes", "DeviceProtection": "No", "TechSupport": "No", "StreamingTV": "No", "StreamingMovies": "No", "Contract": "Month-to-month", "PaperlessBilling": "Yes", "PaymentMethod": "Electronic check", "MonthlyCharges": 29.85, "TotalCharges": 29.85, "prediction": "Yes", "churn_probability": 0.7952, "risk_level": "High"}, "overrides": {"Contract": "Two year"}}`

### Tool 1: `ml_prediction`

- Status: `success`
- Input: `{"customer_data": {"gender": "Male", "SeniorCitizen": 0, "Partner": "Yes", "Dependents": "No", "tenure": 1, "PhoneService": "Yes", "MultipleLines": "No", "InternetService": "DSL", "OnlineSecurity": "No", "OnlineBackup": "Yes", "DeviceProtection": "No", "TechSupport": "No", "StreamingTV": "No", "StreamingMovies": "No", "Contract": "Month-to-month", "PaperlessBilling": "Yes", "PaymentMethod": "Electronic check", "MonthlyCharges": 29.85, "TotalCharges": 29.85, "prediction": "Yes", "churn_probability": 0.7952, "risk_level": "High"}, "overrides": {"Contract": "Two year"}}`

Output:

```json
{
  "success": true,
  "tool": "ml_prediction",
  "result": {
    "success": true,
    "prediction": "No",
    "churn_probability": 0.478,
    "risk_level": "Medium"
  }
}
```

### Decision 2

- Selected action: `graph_query`
- LLM proposed: `graph_query`
- LLM reason: The customer has a two year contract, so a graph query is needed to find offers connected to this contract type.
- Decision source: `llm`
- Reason: LLM selected Graph retrieval and its input was validated.
- Tool input: `{"risk_level": "High", "contract": "Two year"}`

### Tool 2: `graph_query`

- Status: `success`
- Input: `{"risk_level": "High", "contract": "Two year"}`

Output:

```json
{
  "success": true,
  "tool": "graph_query",
  "results": {
    "success": true,
    "query_type": "eligible_offers",
    "risk_level": "High Risk",
    "contract": "Two year",
    "offers": [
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
    "count": 3
  },
  "error": null
}
```

### Decision 3

- Selected action: `vector_search`
- LLM proposed: `vector_search`
- LLM reason: LLM selected Vector Search and its input was validated.
- Decision source: `llm`
- Reason: LLM selected semantic retrieval.
- Tool input: `{"query": "High churn risk retention guidance Month-to-month contract retention DSL internet service retention What if this customer had a two year contract?", "top_k": 3}`

### Tool 3: `vector_search`

- Status: `success`
- Input: `{"query": "High churn risk retention guidance Month-to-month contract retention DSL internet service retention What if this customer had a two year contract?", "top_k": 3}`

Output:

```json
{
  "success": true,
  "tool": "vector_search",
  "result": {
    "success": true,
    "query": "High churn risk retention guidance Month-to-month contract retention DSL internet service retention What if this customer had a two year contract?",
    "results": [
      {
        "id": "chunk_0",
        "document": "# Customer Retention Offers\n\n## Offer A - Contract Upgrade Incentive\n\nDescription:\nEncourage customers on month-to-month contracts to move to a longer-term contract.\n\nRecommended for:\nCustomers with month-to-month contracts who show meaningful churn risk.\n\nPotential benefit:\nA longer contract can improve customer retention and reduce short-term churn risk.\n\nEligibility:\nThe customer must currently have a month-to-month contract.\n\n## Offer B - Technical Support Assistance\n\nDescription:\nProvide additional technical support assistance to customers who may be experiencing service difficulties.",
        "source": "retention_offers.md",
        "distance": 0.6446
      },
      {
        "id": "chunk_4",
        "document": "The recommended approach is to identify the customer's main service characteristics and offer an appropriate incentive when eligibility requirements are satisfied.\n\n## Low Churn Risk\n\nCustomers with low churn risk generally do not require aggressive retention offers.\n\nThe recommended approach is to maintain normal customer service and monitor changes in customer behavior.\n\n## General Retention Principle\n\nRetention offers should be relevant to the customer's current plan and service situation.\n\nAn offer should not be recommended unless the available customer information and eligibility rules support it.\n\nCustomer communication should be clear, professional, and focused on customer value.",
        "source": "retention_policies.md",
        "distance": 0.6548
      },
      {
        "id": "chunk_6",
        "document": "## High Risk Customers\n\nFor customers with high churn risk:\n\n1. Review the customer's current contract.\n2. Review internet and support services.\n3. Identify relevant eligible offers.\n4. Explain the value of the selected retention strategy.\n5. Avoid promising benefits that are not supported by the available offer information.\n\n## Medium Risk Customers\n\nFor medium-risk customers:\n\n1. Review available customer information.\n2. Identify relevant service opportunities.\n3. Consider targeted communication.\n4. Avoid unnecessarily aggressive retention offers.\n\n## Low Risk Customers\n\nFor low-risk customers:",
        "source": "service_guidelines.md",
        "distance": 0.6606
      }
    ]
  }
}
```

### Decision 4

- Selected action: `final`
- LLM proposed: `ask_user`
- LLM reason: The user query is incomplete and requires additional information to provide a safe and effective response.
- Decision source: `validated_fallback`
- Reason: Evidence is available; the answer is written from it. No additional safe and useful tool action is available.
- Tool input: `{}`

## Final answer

```text
RetainIQ - Customer Retention Analysis

Churn Assessment:
- Prediction: Yes
- Churn probability: 79.52% (0.7952)
- Risk level: High
- Changed value: Contract = Two year (current: Month-to-month)
- Scenario prediction: No
- Scenario churn probability: 47.80% (0.478)
- Scenario risk level: Medium

Offers returned by the graph:
- Retention Communication: Send personalized retention communication explaining available services and benefits.
- Security Service Promotion: Promote an online security service as an additional value-added service.
- Technical Support Assistance: Provide additional technical support assistance to customers who may be experiencing service difficulties.

Policy excerpts:
- "Customer Retention Offers Offer A - Contract Upgrade Incentive Description: Encourage customers on month-to-month contracts to move to a longer-term contract." (source: retention_offers.md)
- "The recommended approach is to identify the customer's main service characteristics and offer an appropriate incentive when eligibility requirements are satisfied." (source: retention_policies.md)
- "High Risk Customers For customers with high churn risk: 1. Review the customer's current contract. 2. Review internet and support services. 3. Identify relevant eligible offers. 4." (source: service_guidelines.md)

Discounts, approvals or offers not listed above are not confirmed by the system data.

Model explanation (AI-generated; the facts above are authoritative):
If the customer had a two year contract, the churn probability would decrease to 47.80% (0.478), which is a lower risk level of Medium, compared to the current month-to-month contract with a high churn probability of 79.52% (0.7952).
```
