from pathlib import Path
from typing import Any

import joblib
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = PROJECT_ROOT / "models" / "churn_model.joblib"

# The trained model expects these columns.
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

CATEGORY_VALUES = {
    "gender": {"Female", "Male"},
    "Partner": {"Yes", "No"},
    "Dependents": {"Yes", "No"},
    "PhoneService": {"Yes", "No"},
    "MultipleLines": {"Yes", "No", "No phone service"},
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
    "tenure": (0, 100),
    "MonthlyCharges": (0, 1000),
    "TotalCharges": (0, 100000),
}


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

            missing_columns = [
                column
                for column in REQUIRED_COLUMNS
                if column not in df.columns
            ]

            if missing_columns:
                return {
                    "success": False,
                    "error": "Missing required customer fields.",
                    "missing_fields": missing_columns,
                }

            # Keep only the columns used during training
            df = df[REQUIRED_COLUMNS].copy()

            invalid_columns = [
                column
                for column, allowed in CATEGORY_VALUES.items()
                if df[column].iloc[0] not in allowed
            ]

            for column, (lowest, highest) in NUMERIC_RANGES.items():
                df[column] = pd.to_numeric(
                    df[column],
                    errors="coerce",
                )
                value = df[column].iloc[0]

                if (
                    pd.isna(value)
                    or value != value
                    or value in (float("inf"), float("-inf"))
                    or not lowest <= value <= highest
                ):
                    invalid_columns.append(column)

            if invalid_columns:
                invalid_columns = sorted(set(invalid_columns))

                return {
                    "success": False,
                    "error": (
                        "Invalid customer values: "
                        + ", ".join(invalid_columns)
                        + "."
                    ),
                    "invalid_fields": invalid_columns,
                }

            prediction = int(model.predict(df)[0])

            probability = round(
                float(model.predict_proba(df)[0][1]),
                4,
            )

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
