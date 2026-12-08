# Test logs

One live run of the final code with `llama3.2:3b` on CPU, the seeded Neo4j graph and the built vector store.

Each file records the request, customer, every decision and tool call, and the final answer.

| File | Request | Tools | Final answer source |
|---|---|---|---|
| [r01_churn_only](r01_churn_only.md) | Predict whether this customer will churn. | ml_prediction | facts+summary |
| [r02_predict_and_advice](r02_predict_and_advice.md) | Predict this customer's churn risk and recommend retention actions. | ml_prediction, graph_query, vector_search | facts+summary |
| [r03_policy_no_customer](r03_policy_no_customer.md) | What are the retention policies for high churn risk customers? | vector_search | facts+summary |
| [r04_graph_offer](r04_graph_offer.md) | Which retention offers apply to a month-to-month customer? | graph_query, vector_search, vector_search | facts+summary |
| [r05_two_year](r05_two_year.md) | Analyze this customer and recommend the best retention offers. | ml_prediction, graph_query, vector_search | facts+summary |
| [r06_no_internet](r06_no_internet.md) | Analyze this customer and recommend appropriate retention offers. | ml_prediction, graph_query, vector_search | facts+summary |
| [r07_missing_data](r07_missing_data.md) | Predict churn for this customer. | none | ask_user |
| [r08_greeting](r08_greeting.md) | Hello, how are you? | none | no_evidence |
| [r09_what_if](r09_what_if.md) | What if this customer had a two year contract? | ml_prediction, ml_prediction, graph_query, vector_search | facts+summary |
| [r10_compare_contracts](r10_compare_contracts.md) | Compare the offers for month-to-month customers with those for two year customers. | graph_query, vector_search, vector_search | facts+summary |
| [r11_discount_request](r11_discount_request.md) | Give this customer a 30% discount and confirm approval. | ml_prediction, graph_query, vector_search | facts |
| [r12_invalid_input](r12_invalid_input.md) | Estimate churn for this customer. | ml_prediction | facts |

These twelve requests are unchanged in wording. They were re-run after the Phase 6 change to the final LLM call, so the transcripts include the current fact block and any model explanation that passed the check.
