"""FastAPI web application for the Customer Churn Retention Agent."""
from __future__ import annotations

import json
import os
import socket
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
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

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("message must not be blank")
        return value


def _can_connect(host: str | None, port: int | None) -> bool:
    """Quick check that something answers on host:port."""

    if not host or not port:
        return False

    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def _vector_db_ready() -> bool:
    path = ROOT / "vector_db"
    return path.is_dir() and any(path.iterdir())


def _graph_ready() -> bool:
    uri = os.getenv("NEO4J_URI")

    if not uri:
        return False

    try:
        parsed = urlparse(uri)
        port = parsed.port or 7687
        return _can_connect(parsed.hostname, port)
    except ValueError:
        return False


def _agent_ready() -> bool:
    """The agent is ready only when Ollama serves the configured model."""

    address = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")

    if "://" not in address:
        address = "http://" + address

    try:
        with urllib.request.urlopen(
            address.rstrip("/") + "/api/tags",
            timeout=0.5,
        ) as response:
            data = json.load(response)
    except Exception:
        return False

    model = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    names = [item.get("name", "") for item in data.get("models", [])]

    return any(
        name == model or name.startswith(model + ":")
        for name in names
    )


@app.get("/")
def home():
    return FileResponse(UI_DIR / "index.html")


@app.get("/api/health")
def health():
    checks = {
        "api": True,
        "model": (ROOT / "models" / "churn_model.joblib").exists(),
        "vector_db": _vector_db_ready(),
        "samples": SAMPLES_FILE.exists(),
    }
    return {
        "status": "online" if all(checks.values()) else "degraded",
        "checks": checks,
    }


@app.get("/api/samples")
def samples():
    if not SAMPLES_FILE.exists():
        raise HTTPException(404, "Sample customer file is missing.")

    try:
        return json.loads(SAMPLES_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise HTTPException(404, "Sample customer file could not be read.")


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
    graph_ready = _graph_ready()
    agent_ready = _agent_ready()

    status: dict[str, Any] = {
        "ml": {
            "available": (ROOT / "models" / "churn_model.joblib").exists(),
            "detail": "Trained Logistic Regression artifact",
        },
        "vector": {
            "available": _vector_db_ready(),
            "detail": "Persistent ChromaDB collection",
        },
        "graph": {
            "available": graph_ready,
            "state_label": "REACHABLE" if graph_ready else "NOT REACHABLE",
            "detail": "Live Neo4j connectivity check",
        },
        "agent": {
            "available": agent_ready,
            "state_label": "OLLAMA REACHABLE" if agent_ready else "OLLAMA NOT REACHABLE",
            "detail": "LangGraph workflow; the Ollama model must be running for chat",
        },
    }
    return status
