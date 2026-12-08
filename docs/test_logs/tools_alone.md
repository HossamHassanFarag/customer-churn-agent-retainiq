# Tools alone

Each tool was called directly, without the agent. The input and the returned JSON are shown as produced.

## ML prediction tool

Input:
```json
{
  "customer": {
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
}
```

Output:
```json
{
  "success": true,
  "prediction": "Yes",
  "churn_probability": 0.7952,
  "risk_level": "High"
}
```

## Vector search tool

Input:
```json
{
  "query": "retention offers for high risk customers",
  "top_k": 3
}
```

Output:
```json
{
  "success": true,
  "query": "retention offers for high risk customers",
  "results": [
    {
      "id": "chunk_6",
      "document": "## High Risk Customers\n\nFor customers with high churn risk:\n\n1. Review the customer's current contract.\n2. Review internet and support services.\n3. Identify relevant eligible offers.\n4. Explain the value of the selected retention strategy.\n5. Avoid promising benefits that are not supported by the available offer information.\n\n## Medium Risk Customers\n\nFor medium-risk customers:\n\n1. Review available customer information.\n2. Identify relevant service opportunities.\n3. Consider targeted communication.\n4. Avoid unnecessarily aggressive retention offers.\n\n## Low Risk Customers\n\nFor low-risk customers:",
      "source": "service_guidelines.md",
      "distance": 0.4235
    },
    {
      "id": "chunk_4",
      "document": "The recommended approach is to identify the customer's main service characteristics and offer an appropriate incentive when eligibility requirements are satisfied.\n\n## Low Churn Risk\n\nCustomers with low churn risk generally do not require aggressive retention offers.\n\nThe recommended approach is to maintain normal customer service and monitor changes in customer behavior.\n\n## General Retention Principle\n\nRetention offers should be relevant to the customer's current plan and service situation.\n\nAn offer should not be recommended unless the available customer information and eligibility rules support it.\n\nCustomer communication should be clear, professional, and focused on customer value.",
      "source": "retention_policies.md",
      "distance": 0.4588
    },
    {
      "id": "chunk_3",
      "document": "# Customer Retention Policies\n\n## High Churn Risk\n\nCustomers with a high predicted churn probability should receive priority retention attention.\n\nThe retention team should review the customer's contract type, tenure, monthly charges, payment method, internet service, and available support services before selecting an offer.\n\nFor high-risk customers, the preferred strategy is to provide a relevant retention offer while addressing the customer's likely service concerns.\n\n## Medium Churn Risk\n\nCustomers with medium churn risk should be monitored and may receive targeted retention communication.",
      "source": "retention_policies.md",
      "distance": 0.5864
    }
  ]
}
```

## Graph query tool

Input:
```json
{
  "risk_level": "High",
  "contract": "Month-to-month",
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
}
```

Output:
```json
{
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
```
