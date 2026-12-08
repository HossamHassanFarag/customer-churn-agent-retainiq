# r07_missing_data

Request:
```text
Predict churn risk for this customer.
```

Customer:
```json
{}
```

Wall time: 5.9 s

## Iteration log

```json
{
  "iteration": 0,
  "node": "decision",
  "action": "ask_user",
  "llm_proposed_action": "ml_prediction",
  "llm_reason": "No previous results to build upon, predicting churn risk is the next logical step.",
  "selected_action": "ask_user",
  "tool_input": {},
  "decision_source": "validated_fallback",
  "reason": "ML needs missing customer fields.",
  "status": "success"
}
```

```json
{
  "iteration": 0,
  "node": "ask_user",
  "action": "ask_user",
  "missing_fields": [
    "Contract",
    "Dependents",
    "DeviceProtection",
    "InternetService",
    "MonthlyCharges",
    "MultipleLines",
    "OnlineBackup",
    "OnlineSecurity",
    "PaperlessBilling",
    "Partner",
    "PaymentMethod",
    "PhoneService",
    "SeniorCitizen",
    "StreamingMovies",
    "StreamingTV",
    "TechSupport",
    "TotalCharges",
    "gender",
    "tenure"
  ],
  "status": "waiting_for_information"
}
```

## Answer

I need the following customer information to complete the churn prediction:
- Contract
- Dependents
- DeviceProtection
- InternetService
- MonthlyCharges
- MultipleLines
- OnlineBackup
- OnlineSecurity
- PaperlessBilling
- Partner
- PaymentMethod
- PhoneService
- SeniorCitizen
- StreamingMovies
- StreamingTV
- TechSupport
- TotalCharges
- gender
- tenure

Load the record in the Customer 360 page, or with /sample or /customer in the CLI.

## Errors

[]
