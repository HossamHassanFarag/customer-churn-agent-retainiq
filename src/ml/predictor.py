from pathlib import Path
from typing import Any

import joblib
import math
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = PROJECT_ROOT / "models" / "churn_model.joblib"

# Values the encoder was trained on. Anything else would be silently
# ignored by the encoder, so it is rejected here instead.
ALLOWED_CATEGORIES = {
    "gender": {"Female", "Male"},
    "Partner": {"Yes", "No"},
    "Dependents": {"Yes", "No"},
    "PhoneService": {"Yes", "No"},
    "MultipleLines": {"No", "Yes", "No phone service"},
    "InternetService": {"DSL", "Fiber optic", "No"},
    "OnlineSecurity": {"Yes", "No", "No internet service"},
    "OnlineBackup": {"Yes", "No", "No internet service"},
    "DeviceProtection": {"Yes", "No", "No internet service"},
    "TechSupport": {"Yes", "No", "No internet service"},
    "StreamingTV": {"Yes", "No", "No internet service"},
    "StreamingMovies": {"Yes", "No", "No internet service"},
    "Contract": {"Month-to-month", "One year", "Two year"},
    "PaperlessBilling": {"Yes", "No"},
    "PaymentMethod": {
        "Electronic check",
        "Mailed check",
        "Bank transfer (automatic)",
        "Credit card (automatic)",
    },
}

NUMERIC_RANGES = {
    "SeniorCitizen": (0, 1),
    "tenure": (0, 120),
    "MonthlyCharges": (0, 10000),
    "TotalCharges": (0, 1000000),
}

REQUIRED_COLUMNS = [
    "gender",
    "SeniorCitizen",
    "Partner",
    "Dependents",
    "tenure",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
    "MonthlyCharges",
    "TotalCharges",
]


def apply_overrides(
    customer: dict[str, Any],
    overrides: dict[str, Any] | None,
) -> tuple[dict[str, Any], list[str]]:
    """Return a changed copy of the record and any unknown field names."""

    merged = dict(customer) if isinstance(customer, dict) else {}

    if overrides is None:
        return merged, []

    if not isinstance(overrides, dict):
        return merged, ["overrides"]

    unknown = []

    for field, value in overrides.items():
        if field not in REQUIRED_COLUMNS:
            unknown.append(str(field))
        else:
            merged[field] = value

    return merged, sorted(unknown)


class ChurnPredictor:
    """Independent customer churn prediction tool."""

    def __init__(self, model_path: Path = MODEL_PATH):
        self.model_path = model_path
        self.model = None

    def load_model(self):
        """Load the trained model if it is not already loaded."""
        if self.model is None:
            if not self.model_path.exists():
                raise FileNotFoundError(
                    f"Model not found: {self.model_path}"
                )

            self.model = joblib.load(self.model_path)

        return self.model

    def predict(self, customer: dict[str, Any]) -> dict[str, Any]:
        """
        Predict churn for one customer.

        Returns a JSON-serializable dictionary.
        """

        try:
            model = self.load_model()

            df = pd.DataFrame([customer])

            # The trained model expects these columns.
            required_columns = REQUIRED_COLUMNS

            missing_columns = [
                column
                for column in required_columns
                if column not in df.columns
            ]

            if missing_columns:
                return {
                    "success": False,
                    "error": "Missing required customer fields.",
                    "missing_fields": missing_columns,
                }

            # Keep only the columns used during training
            df = df[required_columns]

            # Convert numeric fields
            numeric_columns = [
                "SeniorCitizen",
                "tenure",
                "MonthlyCharges",
                "TotalCharges",
            ]

            for column in numeric_columns:
                df[column] = pd.to_numeric(
                    df[column],
                    errors="coerce",
                )

            # Check for invalid numeric values
            if df[numeric_columns].isna().any().any():
                invalid_columns = (
                    df[numeric_columns]
                    .columns[
                        df[numeric_columns].isna().any()
                    ]
                    .tolist()
                )

                return {
                    "success": False,
                    "error": "Invalid numeric customer data.",
                    "invalid_fields": invalid_columns,
                }

            # Values must be known categories and inside the training
            # range; otherwise the encoder would hide the mistake.
            invalid_fields = []

            for column, allowed in ALLOWED_CATEGORIES.items():
                value = df.at[0, column]
                if not isinstance(value, str) or value not in allowed:
                    invalid_fields.append(column)

            for column, (low, high) in NUMERIC_RANGES.items():
                value = float(df.at[0, column])

                if (
                    not math.isfinite(value)
                    or value < low
                    or value > high
                ):
                    invalid_fields.append(column)

            if invalid_fields:
                return {
                    "success": False,
                    "error": "Invalid customer values.",
                    "invalid_fields": sorted(invalid_fields),
                }

            prediction = int(model.predict(df)[0])

            probability = round(
                float(model.predict_proba(df)[0][1]),
                4,
            )

            # Compare the rounded value that the user sees, so the
            # displayed probability and the risk band always agree.
            if probability >= 0.70:
                risk_level = "High"
            elif probability >= 0.40:
                risk_level = "Medium"
            else:
                risk_level = "Low"

            churn_prediction = (
                "Yes" if prediction == 1 else "No"
            )

            return {
                "success": True,
                "prediction": churn_prediction,
                "churn_probability": probability,
                "risk_level": risk_level,
            }

        except Exception as exc:
            return {
                "success": False,
                "error": str(exc),
            }


if __name__ == "__main__":
    predictor = ChurnPredictor()

    sample_customer = {
        "gender": "Male",
        "SeniorCitizen": 0,
        "Partner": "No",
        "Dependents": "No",
        "tenure": 2,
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
        "MonthlyCharges": 53.85,
        "TotalCharges": 108.15,
    }

    result = predictor.predict(sample_customer)

    print("\n========== CHURN PREDICTION ==========")
    print(result)
