# r03_policy_question

Request:
```text
What retention policy should we follow for high risk customers?
```

Customer:
```json
{}
```

Wall time: 25.1 s

## Iteration log

```json
{
  "iteration": 0,
  "node": "decision",
  "action": "vector_search",
  "llm_proposed_action": "vector_search",
  "llm_reason": "to find relevant retention policies and service guidelines for high risk customers",
  "selected_action": "vector_search",
  "tool_input": {
    "query": "retention policy for high risk customers",
    "top_k": 3
  },
  "decision_source": "llm",
  "reason": "LLM selected semantic retrieval.",
  "status": "success"
}
```

```json
{
  "iteration": 0,
  "node": "tool",
  "action": "vector_search",
  "tool_input": {
    "query": "retention policy for high risk customers",
    "top_k": 3
  },
  "tool_output": {
    "success": true,
    "tool": "vector_search",
    "result": {
      "success": true,
      "query": "retention policy for high risk customers",
      "results": [
        {
          "id": "chunk_4",
          "document": "The recommended approach is to identify the customer's main service characteristics and offer an appropriate incentive when eligibility requirements are satisfied.\n\n## Low Churn Risk\n\nCustomers with low churn risk generally do not require aggressive retention offers.\n\nThe recommended approach is to maintain normal customer service and monitor changes in customer behavior.\n\n## General Retention Principle\n\nRetention offers should be relevant to the customer's current plan and service situation.\n\nAn offer should not be recommended unless the available customer information and eligibility rules support it.\n\nCustomer communication should be clear, professional, and focused on customer value.",
          "source": "retention_policies.md",
          "distance": 0.4437
        },
        {
          "id": "chunk_6",
          "document": "## High Risk Customers\n\nFor customers with high churn risk:\n\n1. Review the customer's current contract.\n2. Review internet and support services.\n3. Identify relevant eligible offers.\n4. Explain the value of the selected retention strategy.\n5. Avoid promising benefits that are not supported by the available offer information.\n\n## Medium Risk Customers\n\nFor medium-risk customers:\n\n1. Review available customer information.\n2. Identify relevant service opportunities.\n3. Consider targeted communication.\n4. Avoid unnecessarily aggressive retention offers.\n\n## Low Risk Customers\n\nFor low-risk customers:",
          "source": "service_guidelines.md",
          "distance": 0.5155
        },
        {
          "id": "chunk_3",
          "document": "# Customer Retention Policies\n\n## High Churn Risk\n\nCustomers with a high predicted churn probability should receive priority retention attention.\n\nThe retention team should review the customer's contract type, tenure, monthly charges, payment method, internet service, and available support services before selecting an offer.\n\nFor high-risk customers, the preferred strategy is to provide a relevant retention offer while addressing the customer's likely service concerns.\n\n## Medium Churn Risk\n\nCustomers with medium churn risk should be monitored and may receive targeted retention communication.",
          "source": "retention_policies.md",
          "distance": 0.5538
        }
      ]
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
  "llm_reason": "The evidence is sufficient to answer the question. The retention policy for high risk customers is to review the customer's current contract, review internet and support services, identify relevant eligible offers, explain the value of the selected retention strategy, and avoid promising benefits that are not supported by the available offer information.",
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

Retrieved Retention Guidance:
- The recommended approach is to identify the customer's main service characteristics and offer an appropriate incentive when eligibility requirements are satisfied.

## Low Churn Risk

Customers with low churn risk generally do not require aggressive retention offers.

The recommended approach is to maintain normal customer service and monitor chang...
  Source: retention_policies.md
- ## High Risk Customers

For customers with high churn risk:

1. Review the customer's current contract.
2. Review internet and support services.
3. Identify relevant eligible offers.
4. Explain the value of the selected retention strategy.
5. Avoid promising benefits that are not supported by the available offer information.

## Medium Risk Custome...
  Source: service_guidelines.md
- # Customer Retention Policies

## High Churn Risk

Customers with a high predicted churn probability should receive priority retention attention.

The retention team should review the customer's contract type, tenure, monthly charges, payment method, internet service, and available support services before selecting an offer.

For high-risk customer...
  Source: retention_policies.md

## Errors

[]
