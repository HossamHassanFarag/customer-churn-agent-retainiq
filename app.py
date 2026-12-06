"""FastAPI web application for the Customer Churn Retention Agent."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

ROOT = Path(__file__).resolve().parent
UI_DIR = ROOT / "ui"
SAMPLES_FILE = ROOT / "data" / "sample_customers.json"
REQUIRED_FIELDS = [
    "gender", "SeniorCitizen", "Partner", "Dependents", "tenure",
    "PhoneService", "MultipleLines", "InternetService", "OnlineSecurity",
    "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV",
    "StreamingMovies", "Contract", "PaperlessBilling", "PaymentMethod",
    "MonthlyCharges", "TotalCharges",
]

app = FastAPI(title="RetainIQ", version="1.0.0", description="Customer Churn Intelligence")
app.mount("/static", StaticFiles(directory=UI_DIR), name="static")


class PredictionRequest(BaseModel):
    customer: dict[str, Any]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    customer: dict[str, Any] = Field(default_factory=dict)


@app.get("/")
def home():
    return FileResponse(UI_DIR / "index.html")


@app.get("/api/health")
def health():
    checks = {
        "api": True,
        "model": (ROOT / "models" / "churn_model.joblib").exists(),
        "vector_db": (ROOT / "vector_db").exists(),
        "samples": SAMPLES_FILE.exists(),
    }
    return {"status": "online" if checks["api"] else "offline", "checks": checks}


@app.get("/api/samples")
def samples():
    if not SAMPLES_FILE.exists():
        raise HTTPException(404, "Sample customer file is missing.")
    return json.loads(SAMPLES_FILE.read_text(encoding="utf-8"))


@app.get("/api/schema")
def schema():
    return {"required_fields": REQUIRED_FIELDS}


@app.post("/api/predict")
def predict(payload: PredictionRequest):
    try:
        from src.ml.predictor import ChurnPredictor
        result = ChurnPredictor().predict(payload.customer)
        if not result.get("success"):
            raise HTTPException(422, detail=result)
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(500, str(exc)) from exc


@app.post("/api/chat")
def chat(payload: ChatRequest):
    try:
        from src.agent.graph import run_agent
        result = run_agent(user_query=payload.message, customer_data=payload.customer)
        return result
    except Exception as exc:
        raise HTTPException(500, f"Agent execution failed: {exc}") from exc


@app.get("/api/tools/status")
def tools_status():
    status: dict[str, Any] = {
        "ml": {"available": (ROOT / "models" / "churn_model.joblib").exists(), "detail": "Trained Logistic Regression artifact"},
        "vector": {"available": (ROOT / "vector_db").exists(), "detail": "Persistent ChromaDB collection"},
        "graph": {"available": bool(__import__('os').getenv('NEO4J_URI')), "state_label": "CONFIGURED" if __import__('os').getenv('NEO4J_URI') else "NOT CONFIGURED", "detail": "Credentials found; live connectivity is verified when a graph query runs"},
        "agent": {"available": True, "state_label": "WORKFLOW READY", "detail": "LangGraph workflow is present; Ollama model must be running for chat requests"},
    }
    return status
