"""
UPI FraudShield - Random Forest model for simulated UPI fraud monitoring.
"""

import os
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

import joblib
import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "upi_fraud_detection_model.pkl")
DATASET_PATH = os.path.join(BASE_DIR, "upi_fraud_dataset.csv")
UPI_TRANSACTION_TYPES = [
    "P2P_TRANSFER",
    "MERCHANT_PAYMENT",
    "BILL_PAYMENT",
    "REQUEST_PAYMENT",
    "AUTOPAY",
]
TYPE_MAPPING = {
    "P2P_TRANSFER": 0,
    "MERCHANT_PAYMENT": 1,
    "BILL_PAYMENT": 2,
    "REQUEST_PAYMENT": 3,
    "AUTOPAY": 4,
}


class FraudDetector:
    def __init__(self):
        self.model: Optional[RandomForestClassifier] = None
        self.features = [
            "amount",
            "type_encoded",
            "oldbalanceOrg",
            "newbalanceOrg",
            "oldbalanceDest",
            "newbalanceDest",
            "balance_change_Org",
            "balance_change_Dest",
            "transaction_ratio",
        ]
        self.model_metrics: Dict[str, Any] = {}
        self.load_model()

    def load_model(self):
        if os.path.exists(MODEL_PATH):
            try:
                payload = joblib.load(MODEL_PATH)
                if (
                    isinstance(payload, dict)
                    and payload.get("model") is not None
                    and payload.get("type_mapping") == TYPE_MAPPING
                ):
                    self.model = payload["model"]
                    self.model_metrics = payload.get("metrics", {})
                    return
            except Exception:
                pass

        self.train_model()

    def generate_synthetic_data(self, n_samples=6000):
        rng = np.random.default_rng(42)
        records = []
        now = datetime.utcnow()

        profiles = {
            "P2P_TRANSFER": {
                "weight": 0.30,
                "amount": (500, 45000),
                "base_fraud_prob": 0.18,
                "recipient_balance": (0, 25000),
                "high_amount": 120000,
            },
            "MERCHANT_PAYMENT": {
                "weight": 0.28,
                "amount": (100, 18000),
                "base_fraud_prob": 0.04,
                "recipient_balance": (5000, 200000),
                "high_amount": 90000,
            },
            "BILL_PAYMENT": {
                "weight": 0.16,
                "amount": (300, 15000),
                "base_fraud_prob": 0.02,
                "recipient_balance": (10000, 250000),
                "high_amount": 85000,
            },
            "REQUEST_PAYMENT": {
                "weight": 0.16,
                "amount": (1000, 75000),
                "base_fraud_prob": 0.14,
                "recipient_balance": (0, 18000),
                "high_amount": 150000,
            },
            "AUTOPAY": {
                "weight": 0.10,
                "amount": (250, 12000),
                "base_fraud_prob": 0.01,
                "recipient_balance": (10000, 180000),
                "high_amount": 70000,
            },
        }

        transaction_types = list(profiles.keys())
        weights = [profiles[transaction_type]["weight"] for transaction_type in transaction_types]

        for index in range(n_samples):
            transaction_type = rng.choice(transaction_types, p=weights)
            profile = profiles[transaction_type]

            amount_min, amount_max = profile["amount"]
            amount = float(rng.triangular(amount_min, amount_min * 1.8, amount_max))
            if rng.random() < 0.12:
                amount = float(min(amount * rng.uniform(3.5, 9.0), 850000))

            if rng.random() < 0.22:
                oldbalance_org = float(amount * rng.uniform(1.02, 1.25))
            else:
                oldbalance_org = float(amount + rng.uniform(5000, 180000))

            newbalance_org = max(oldbalance_org - amount, 0.0)
            recipient_min, recipient_max = profile["recipient_balance"]
            oldbalance_dest = float(rng.uniform(recipient_min, recipient_max))
            if rng.random() < 0.18:
                oldbalance_dest = float(rng.uniform(0, 900))
            newbalance_dest = oldbalance_dest + amount

            transaction_ratio = amount / (oldbalance_org + 1)
            fraud_prob = profile["base_fraud_prob"]

            if amount >= profile["high_amount"]:
                fraud_prob += 0.20
            if oldbalance_dest <= 1500:
                fraud_prob += 0.12
            if transaction_ratio >= 0.9:
                fraud_prob += 0.18
            elif transaction_ratio >= 0.55:
                fraud_prob += 0.08

            fraud_prob = float(np.clip(fraud_prob, 0.01, 0.95))
            is_fraud = int(rng.random() < fraud_prob)

            if is_fraud:
                if rng.random() < 0.55:
                    amount = float(rng.uniform(max(profile["high_amount"], 85000), 950000))
                if rng.random() < 0.60:
                    oldbalance_dest = float(rng.uniform(0, 700))
                if rng.random() < 0.50:
                    oldbalance_org = float(amount * rng.uniform(1.0, 1.18))
                newbalance_org = max(oldbalance_org - amount, 0.0)
                newbalance_dest = oldbalance_dest + amount

            records.append(
                {
                    "transaction_id": f"SIM-{index + 1:06d}",
                    "amount": round(amount, 2),
                    "transaction_type": transaction_type,
                    "oldbalanceOrg": round(oldbalance_org, 2),
                    "newbalanceOrg": round(newbalance_org, 2),
                    "oldbalanceDest": round(oldbalance_dest, 2),
                    "newbalanceDest": round(newbalance_dest, 2),
                    "timestamp": (now - timedelta(seconds=int(rng.integers(0, 604800)))).isoformat() + "Z",
                    "isFraud": is_fraud,
                }
            )

        return pd.DataFrame(records)

    def preprocess_data(self, df):
        df_processed = df.copy()

        if "transaction_type" not in df_processed.columns and "type" in df_processed.columns:
            df_processed["transaction_type"] = df_processed["type"]

        df_processed["type_encoded"] = df_processed["transaction_type"].map(TYPE_MAPPING).fillna(
            TYPE_MAPPING["MERCHANT_PAYMENT"]
        )
        df_processed["balance_change_Org"] = df_processed["oldbalanceOrg"] - df_processed["newbalanceOrg"]
        df_processed["balance_change_Dest"] = df_processed["newbalanceDest"] - df_processed["oldbalanceDest"]
        df_processed["transaction_ratio"] = df_processed["amount"] / (df_processed["oldbalanceOrg"] + 1)

        df_processed = df_processed.replace([np.inf, -np.inf], 0).fillna(0)
        return df_processed

    def train_model(self):
        dataset = self.generate_synthetic_data()
        processed = self.preprocess_data(dataset)

        X = processed[self.features]
        y = processed["isFraud"]

        X_train, X_test, y_train, y_test = train_test_split(
            X,
            y,
            test_size=0.2,
            random_state=42,
            stratify=y,
        )

        smote = SMOTE(random_state=42)
        X_train_resampled, y_train_resampled = smote.fit_resample(X_train, y_train)  # type: ignore[assignment]

        self.model = RandomForestClassifier(
            n_estimators=150,
            max_depth=12,
            min_samples_split=5,
            min_samples_leaf=2,
            random_state=42,
            n_jobs=1,
            class_weight="balanced",
        )
        self.model.fit(X_train_resampled, y_train_resampled)

        y_pred = self.model.predict(X_test)
        y_prob = self.model.predict_proba(X_test)[:, 1]
        self.model_metrics = {
            "accuracy": accuracy_score(y_test, y_pred) * 100,
            "precision": precision_score(y_test, y_pred) * 100,
            "recall": recall_score(y_test, y_pred) * 100,
            "f1": f1_score(y_test, y_pred) * 100,
            "auc": roc_auc_score(y_test, y_prob) * 100,
            "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
        }

        joblib.dump(
            {
                "model": self.model,
                "metrics": self.model_metrics,
                "type_mapping": TYPE_MAPPING,
            },
            MODEL_PATH,
        )
        dataset.to_csv(DATASET_PATH, index=False)

    def predict(self, df):
        if self.model is None:
            raise RuntimeError("Model is not available.")

        processed = self.preprocess_data(df)
        for feature in self.features:
            if feature not in processed.columns:
                processed[feature] = 0

        X = processed[self.features]
        predictions = self.model.predict(X)
        probabilities = self.model.predict_proba(X)[:, 1]
        return {"predictions": predictions, "probabilities": probabilities}

    def get_model_info(self) -> Dict[str, Any]:
        if self.model is None:
            return {"metrics": {}, "top_features": []}

        importance = dict(zip(self.features, self.model.feature_importances_))
        sorted_features = sorted(importance.items(), key=lambda item: item[1], reverse=True)
        return {
            "metrics": self.model_metrics,
            "all_features": importance,
            "top_features": sorted_features[:5],
        }
