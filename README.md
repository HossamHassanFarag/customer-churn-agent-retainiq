# RetainIQ — Customer Churn Retention Agent

An AI-powered customer churn analysis and retention recommendation system that combines Machine Learning, semantic retrieval, knowledge graphs, and a locally hosted LLM through a dynamic LangGraph agent.

RetainIQ goes beyond predicting whether a customer is likely to churn. It coordinates multiple tools to analyze customer risk, retrieve relevant retention knowledge, explore related retention strategies, and generate evidence-grounded recommendations.

---

## Overview

Customer churn prediction is only one part of customer retention. Businesses also need to understand customer risk and identify appropriate actions.

RetainIQ addresses this problem through an integrated AI workflow:

1. Predicts customer churn probability using a trained Machine Learning model.
2. Classifies customers into High, Medium, and Low risk levels.
3. Retrieves relevant retention policies and service guidelines using semantic search.
4. Queries a Neo4j knowledge graph for relevant retention strategies.
5. Uses a local LLM to dynamically select tools through LangGraph.
6. Combines tool results into a final response.

## Key Features

- **Customer Churn Prediction:** Logistic Regression model trained on the Telco Customer Churn dataset.
- **Risk Classification:** Converts churn probability into actionable risk categories.
- **Dynamic AI Agent:** Selects tools according to the user's request and the current agent state.
- **Semantic Knowledge Retrieval:** Retrieves relevant information from local retention documents using ChromaDB.
- **Knowledge Graph:** Explores relationships between customer segments, services, contracts, and retention offers.
- **Local LLM Execution:** Uses Ollama without requiring a cloud LLM API.
- **Execution Trace:** Displays agent decisions, selected tools, and execution results.
- **Web Interface:** Responsive dashboard built with HTML, CSS, JavaScript, and FastAPI.
- **Error Handling:** Handles incomplete customer information and invalid tool inputs.
- **Local Deployment:** Core components can run locally after the required models and services have been prepared.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| API | FastAPI |
| Machine Learning | Scikit-learn |
| Data Processing | Pandas, NumPy |
| Agent Framework | LangGraph |
| LLM Integration | LangChain, ChatOllama |
| Local LLM | Ollama — llama3.2:3b |
| Vector Database | ChromaDB |
| Embedding Model | all-MiniLM-L6-v2 |
| Knowledge Graph | Neo4j |
| Frontend | HTML, CSS, JavaScript |
| Model Persistence | Joblib |
| Testing | Python test modules |

---

## System Architecture

RetainIQ follows a tool-based agent architecture.

![RetainIQ System Architecture](docs/architecture_diagram.png)

The agent does not follow a fixed sequence of tools. It evaluates the current state and selects the next appropriate action.

The main workflow connects the FastAPI application, ML prediction component, LangGraph agent, local LLM, semantic retrieval system, and Neo4j knowledge graph.

---

## Project Structure

```text
customer-churn-agent-retainiq/
|
|-- Main.py
|-- app.py
|-- requirements.txt
|-- README.md
|-- .env.example
|-- .gitignore
|
|-- data/
|   |-- sample_customers.json
|   |-- raw/
|       |-- Telco-Customer-Churn-Public.csv
|
|-- docs/
|   |-- architecture_diagram.png
|
|-- documents/
|   |-- retention_offers.md
|   |-- retention_policies.md
|   |-- service_guidelines.md
|
|-- models/
|   |-- churn_model.joblib
|   |-- model_metadata.json
|
|-- src/
|   |-- __init__.py
|   |
|   |-- ml/
|   |   |-- __init__.py
|   |   |-- predictor.py
|   |   |-- train.py
|   |
|   |-- vector/
|   |   |-- __init__.py
|   |   |-- ingest.py
|   |   |-- retriever.py
|   |
|   |-- graph/
|   |   |-- __init__.py
|   |   |-- setup.py
|   |   |-- queries.py
|   |
|   |-- agent/
|       |-- __init__.py
|       |-- state.py
|       |-- tools.py
|       |-- graph.py
|
|-- tests/
|   |-- conftest.py
|   |-- test_agent.py
|   |-- test_decision_logic.py
|   |-- test_error_handling.py
|   |-- test_tools.py
|
|-- docs/
|   |-- architecture_diagram.png
|   |-- test_logs/
|
|-- vector_db/
|   |-- chroma.sqlite3
|   |-- <collection>/
|
|-- ui/
    |-- index.html
    |-- styles.css
    |-- app.js
    |-- assets/
        |-- fonts/
        |-- SVG icons
```

**Note:** the trained `models/churn_model.joblib` and the built `vector_db/` are committed artifacts, so the application can start without retraining or re-ingesting. The original dataset containing customer identifiers is excluded. The repository includes the public dataset version without the `customerID` column.

---

## Machine Learning Component

The ML component uses the IBM Telco Customer Churn dataset.

### Dataset

- 7,043 customer records.
- 21 columns in the original dataset.
- 20 columns in the public dataset included in this repository.
- Target variable: `Churn`.
- The `customerID` column is excluded from the public dataset and model training.

The public dataset is stored at:

```text
data/raw/Telco-Customer-Churn-Public.csv
```

Target encoding:

| Original Value | Encoded Value |
|---|---:|
| No | 0 |
| Yes | 1 |

### Preprocessing

The training pipeline includes:

- Numeric conversion of `TotalCharges`.
- Missing-value handling.
- Median imputation for numerical features.
- Most-frequent imputation for categorical features.
- Standard scaling for numerical features.
- One-hot encoding for categorical features.
- Stratified train/test split.

### Model

The project uses Logistic Regression with:

```python
LogisticRegression(
    max_iter=1000,
    class_weight="balanced",
    random_state=42
)
```

### Recorded Evaluation Results

| Metric | Result |
|---|---:|
| Accuracy | 0.7381 |
| Precision | 0.5043 |
| Recall | 0.7834 |
| F1 Score | 0.6136 |
| ROC-AUC | 0.8413 |

These are the recorded evaluation results from the project's training run.

The trained artifact is stored at:

```text
models/churn_model.joblib
```

Model metadata is stored at:

```text
models/model_metadata.json
```

### Retraining the Model

The training script reads the public dataset included in the repository.

Run:

```powershell
python -m src.ml.train
```

The script trains the model, evaluates it, and saves the updated model artifact and metadata in the `models/` directory.

---

## Churn Risk Classification

The prediction component converts the estimated churn probability into a risk category.

| Churn Probability | Risk Level |
|---|---|
| 0.70 or higher | High |
| 0.40 to below 0.70 | Medium |
| Below 0.40 | Low |

Example:

```text
Prediction: Yes
Churn Probability: 0.7952
Risk Level: High
```

The prediction result is used by the agent and other components when selecting retention strategies.

---

## ChromaDB — Semantic Retrieval

The vector component provides semantic search over local retention knowledge.

Source documents:

```text
documents/
├── retention_policies.md
├── retention_offers.md
└── service_guidelines.md
```

The documents are split into chunks and embedded using:

```text
sentence-transformers/all-MiniLM-L6-v2
```

The ChromaDB collection is:

```text
retention_knowledge
```

The database is persisted locally in:

```text
vector_db/
```

### Build the Knowledge Base

```powershell
python -m src.vector.ingest
```

The ingestion process loads the source documents, creates embeddings, and stores them in the local vector database.

The first embedding-model download requires internet access. Once downloaded and cached, the model can be reused locally.

### Retrieval Results

The retrieval component returns relevant chunks with information such as:

- Document content.
- Source document.
- Similarity distance.
- Chunk identifier.

---

## Neo4j — Knowledge Graph

Neo4j represents relationships between customer segments, services, contracts, and retention strategies.

The graph includes entities such as:

```text
CustomerSegment
Service
Contract
Offer
```

Example relationships:

```text
High Risk
    |
    +--> Retention Offer
    +--> Contract Upgrade Incentive
    +--> Security Service Promotion
    +--> Technical Support Assistance
```

The graph query component supports filtering based on:

- Customer risk level.
- Service.
- Contract.

Eligibility is stored as graph relationships: `CustomerSegment`, `Service` and `Contract` connect to an `Offer` with `ELIGIBLE_FOR`, `RELATED_TO` and `REQUIRES_CONTRACT`, and a `NOT_FOR` edge points to a `Condition` such as `InternetService = No`. The Cypher query filters on these relationships, so an offer that requires a month-to-month contract is not returned for a two-year customer.

### Initialize the Graph

Start your local Neo4j instance and configure the connection settings in `.env`.

Then run:

```powershell
python -m src.graph.setup
```

**Important:** The current setup script clears existing graph nodes before seeding its demo data. Use a dedicated project database. Do not run it against a database containing unrelated data.

Graph recommendations represent relationships defined in the project's demonstration knowledge graph. They do not establish real-world customer eligibility.

---

## Local LLM

RetainIQ uses Ollama to run its LLM locally.

Configured model:

```text
llama3.2:3b
```

Check installed models:

```powershell
ollama list
```

Download the model if it is not installed:

```powershell
ollama pull llama3.2:3b
```

Start the Ollama service if necessary:

```powershell
ollama serve
```

The agent communicates with the local model through LangChain's `ChatOllama` integration.

No cloud LLM API is required for the agent's model inference.

---

## LangGraph Agent

The agent is implemented as a dynamic LangGraph workflow.

Its state contains information such as:

```text
user_query
customer_data
iteration
messages
selected_action
tool_input
tool_results
errors
final_answer
logs
```

### Available Actions

| Action | Purpose |
|---|---|
| `ml_prediction` | Predict customer churn risk |
| `vector_search` | Retrieve relevant retention knowledge |
| `graph_query` | Query retention relationships |
| `final` | Generate the final response |
| `ask_user` | Request missing information |

### Dynamic Tool Selection

At each iteration, the local LLM analyzes the user request, customer data, and previous tool results to propose the next action.

The workflow includes a few safety checks, not a fixed plan:

- The LLM chooses each action from the request and the previous tool results.
- The same tool may run again with a different input; an identical call is refused.
- ML does not run with missing or invalid customer fields; the agent asks for the essential information instead.
- A graph risk level must come from a successful ML prediction.
- A greeting or unrelated request needs no tool.
- The workflow has a maximum of five iterations.

A policy-related question can use vector retrieval without running an unnecessary prediction. A complete customer retention request can involve multiple tools.

The code writes the final answer from the tool results. Then one LLM call may add a short explanation, labelled "Model explanation (AI-generated; the facts above are authoritative):". The explanation is dropped if it contains a number not in the facts, a different risk level, an unknown offer, or words such as discount, free or guarantee. No explanation is requested when ML failed or there is no evidence.

---

## Web Interface

RetainIQ includes a responsive web interface built with FastAPI, HTML, CSS, and JavaScript.

The frontend does not require a separate Node.js build process.

The interface uses locally stored fonts, SVG icons, and frontend assets rather than relying on external font CDNs.

### Overview

Displays project information, architecture, and system components.

### Customer 360

- Load sample customer profiles.
- Edit customer information.
- Submit the 19 model features.
- Run churn prediction.
- View churn probability and risk level.

### AI Assistant

- Submit natural-language requests.
- Interact with the LangGraph agent.
- Inspect execution decisions and tool traces.
- Review the generated response.

### Retention Studio

Displays the retention strategy examples represented in the project's knowledge graph.

### System Health

Displays the availability/configuration status of:

- ML model.
- ChromaDB.
- Neo4j.
- LangGraph agent.

The health indicators describe local artifact and configuration checks; they should not be interpreted as a guarantee that every external service is currently reachable.

---

## Installation and Setup

### Prerequisites

Install the following:

- Python 3.12.
- Git.
- Ollama.
- Neo4j Desktop or another compatible Neo4j instance.

### 1. Clone the Repository

```powershell
git clone https://github.com/HossamHassanFarag/customer-churn-agent-retainiq.git
cd customer-churn-agent-retainiq
```

### 2. Create a Virtual Environment

```powershell
py -3.12 -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy the example configuration:

```powershell
Copy-Item .env.example .env
```

Update `.env` with your own Neo4j credentials:

```env
NEO4J_URI=neo4j://127.0.0.1:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_password_here
```

Never commit the real `.env` file or expose database credentials.

### 5. Prepare the Vector Database

```powershell
python -m src.vector.ingest
```

### 6. Initialize Neo4j

Start your Neo4j database, then run:

```powershell
python -m src.graph.setup
```

See the Neo4j section for the database-reset warning.

### 7. Verify Ollama

```powershell
ollama list
```

Make sure `llama3.2:3b` is installed and the Ollama service is running.

The trained model artifact is included in the repository, so retraining is not required for ordinary prediction.

---

## Running the Application

### Web Interface

From the project root:

```powershell
python -m uvicorn app:app --reload
```

Open:

```text
http://127.0.0.1:8000
```

### Command-Line Interface

Start an interactive session:

```powershell
python Main.py
```

Start with a sample customer:

```powershell
python Main.py --sample high
```

Other sample options:

```powershell
python Main.py --sample medium
python Main.py --sample low
```

Run a predefined query:

```powershell
python Main.py --sample high --query "Which retention offers fit this customer?"
```

Load a customer from a JSON file:

```powershell
python Main.py --customer my_customer.json
```

Interactive commands:

| Command | Description |
|---|---|
| `/sample high` | Load high-risk sample |
| `/sample medium` | Load medium-risk sample |
| `/sample low` | Load low-risk sample |
| `/customer file.json` | Load customer JSON |
| `/show` | Display current customer |
| `/clear` | Clear current customer |
| `/help` | Display help |
| `/quit` | Exit |

---

## API Endpoints

The FastAPI application exposes the following endpoints:

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Web interface |
| GET | `/api/health` | Application health checks |
| GET | `/api/samples` | Sample customer profiles |
| GET | `/api/schema` | Required customer fields |
| POST | `/api/predict` | Customer churn prediction |
| POST | `/api/chat` | LangGraph agent interaction |
| GET | `/api/tools/status` | Tool availability and configuration |

Interactive API documentation is available at:

```text
http://127.0.0.1:8000/docs
```

---

## Testing

The project uses pytest. From the project root:

```powershell
python -m pytest tests -q
```

| Test module | What it checks |
|---|---|
| `tests/test_decision_logic.py` | LLM action choices, repeat blocking, missing data, contract grounding |
| `tests/test_agent.py` | A complete agent run with a scripted LLM and fake tool results |
| `tests/test_error_handling.py` | Invalid tool inputs and missing customer data |
| `tests/test_tools.py` | Each tool alone: one successful call and one failure |

The ML and ChromaDB tests use the real model and vector store. The Neo4j test uses the configured database and is skipped with a reason when it is unreachable. The agent tests use a scripted LLM, so the suite does not need a live model.

Recorded run: 31 tests passed (the Neo4j case ran against the local database). Real tool and agent transcripts are in `docs/test_logs/`, with an index in its `README.md`.

Integration tests require the relevant local services and artifacts to be available. Decision-logic tests use a scripted LLM for controlled workflow testing.

---

## Example Customer Scenarios

The following are recorded demonstration results from the project's sample customer scenarios.

### High Risk

```text
Prediction: Yes
Churn Probability: 0.7952
Risk Level: High
```

The graph returned four demonstration retention offers, while ChromaDB retrieved supporting retention knowledge.

### Medium Risk

```text
Prediction: Yes
Churn Probability: 0.6462
Risk Level: Medium
```

The graph returned four demonstration offers associated with the medium-risk segment.

### Low Risk

```text
Prediction: No
Churn Probability: 0.0167
Risk Level: Low
```

The graph returned a retention communication example, and vector retrieval provided relevant service guidance.

These values are sample outputs, not guaranteed results for other customers.

---

## Offline Execution

RetainIQ is designed to run locally after its dependencies and required assets have been prepared.

| Component | Offline Requirement |
|---|---|
| Web frontend | Local HTML, CSS, JavaScript, SVGs, and fonts |
| ML prediction | Saved local model artifact |
| Vector retrieval | Cached embedding model and populated ChromaDB |
| Agent LLM | Installed Ollama model |
| Knowledge graph | Running local Neo4j database |
| API | Local FastAPI server |

The first installation and model downloads require internet access. Once the required packages, models, and data have been prepared, the application can operate without cloud inference services.

---

## Limitations

- The classifier is trained on one telecom dataset; results on other customer populations are uncertain.
- The vector store covers only the three project documents.
- Neo4j offers are demonstration records, not verified commercial offers or individual eligibility.
- The 3B local model may choose a poor action; the safety checks and the fact-based answer limit the effect.
- The system is an academic demonstration, not a production retention platform.

---

## Future Improvements

Potential future development includes:

- Expanding the retention knowledge base.
- Adding more customer segments and graph relationships.
- Evaluating alternative churn classification models.
- Improving explainability of individual predictions.
- Adding richer monitoring and agent execution analytics.
- Introducing more comprehensive automated API and UI tests.

---

## Conclusion

RetainIQ demonstrates how Machine Learning, semantic retrieval, knowledge graphs, local LLMs, and agentic workflows can work together in a customer-retention application.

Rather than stopping at churn prediction, the system combines multiple sources of evidence to support structured retention recommendations through a dynamic AI agent.

**RetainIQ — From Churn Prediction to Intelligent Retention.**

---

**Project Type:** Academic AI / Data Science Project
**Primary Focus:** Machine Learning, Generative AI, Agentic Systems, and Knowledge Graphs
**Execution:** Local Deployment
