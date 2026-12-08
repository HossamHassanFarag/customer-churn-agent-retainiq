# Live request: doc_r07_missing_data

## Request

```text
Predict churn for this customer.
```

Customer: {"gender": "Female", "tenure": 2, "Contract": "Month-to-month"}

## Result summary

- Tools run in order: []
- Final answer source: unknown
- Summary kept: no
- Time taken: 8.8s
- Errors: []

## Iteration log

### Decision 0

- Selected action: `ask_user`
- LLM proposed: `ml_prediction`
- LLM reason: The actual reason for this action.
- Decision source: `validated_fallback`
- Reason: Cannot run ML because required customer fields are missing.
- Tool input: `{}`

## Final answer

```text
I need the following customer information to complete the churn prediction:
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

Load the customer in the Customer 360 page, or with /sample or /customer in the CLI. Customer facts typed in chat are not read.
```
