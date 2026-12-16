"""
ChurnTelSynth AI - Machine Learning Model Trainer & Evaluation Engine
Trains Logistic Regression, Random Forest, and Gradient Boosting models
on generated synthetic telecom datasets without data leakage.
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Tuple, List, Optional
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, roc_auc_score, roc_curve
)

CATEGORICAL_FEATURES = [
    "Gender", "Location", "Subscription_Plan", "Payment_Method",
    "Contract_Type", "Internet_Service_Type"
]

NUMERICAL_FEATURES = [
    "Age", "Tenure", "Monthly_Charges", "Total_Charges",
    "Data_Usage_GB", "Call_Minutes", "SMS_Count",
    "Support_Calls", "Payment_Delays"
]

TARGET_COL = "Churn"

class ChurnModelService:
    def __init__(self):
        self.supported_models = {
            "logistic_regression": "Logistic Regression",
            "random_forest": "Random Forest",
            "gradient_boosting": "Gradient Boosting"
        }

    def _build_preprocessor(self) -> ColumnTransformer:
        return ColumnTransformer(
            transformers=[
                ("num", StandardScaler(), NUMERICAL_FEATURES),
                ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL_FEATURES),
            ]
        )

    def train_and_evaluate(
        self,
        df: pd.DataFrame,
        model_name: str = "random_forest",
        test_size: float = 0.20,
        random_state: int = 42
    ) -> Dict[str, Any]:
        """
        Trains the selected model on df and computes detailed evaluation metrics.
        """
        if TARGET_COL not in df.columns:
            raise ValueError(f"Column '{TARGET_COL}' not found in dataset.")

        # Clean copy and drop Customer_ID
        df_work = df.copy()
        if "Customer_ID" in df_work.columns:
            df_work = df_work.drop(columns=["Customer_ID"])

        X = df_work.drop(columns=[TARGET_COL])
        y = (df_work[TARGET_COL] == "Yes").astype(int)

        # Ensure both classes exist
        if len(np.unique(y)) < 2:
            return {
                "error": "Dataset contains only one class in Churn. At least two classes (Yes and No) are required to train a classifier."
            }

        # Train-Test Split with stratification
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=random_state, stratify=y
        )

        preprocessor = self._build_preprocessor()

        if model_name == "logistic_regression":
            clf = LogisticRegression(max_iter=1000, random_state=random_state, class_weight="balanced")
        elif model_name == "gradient_boosting":
            clf = GradientBoostingClassifier(n_estimators=120, max_depth=4, random_state=random_state)
        else:  # default random_forest
            clf = RandomForestClassifier(n_estimators=150, max_depth=8, random_state=random_state, class_weight="balanced")

        model_pipeline = Pipeline([
            ("preprocessor", preprocessor),
            ("classifier", clf)
        ])

        # Train model
        model_pipeline.fit(X_train, y_train)

        # Predictions
        y_pred = model_pipeline.predict(X_test)
        y_prob = model_pipeline.predict_proba(X_test)[:, 1] if hasattr(model_pipeline, "predict_proba") else None

        # Metrics
        acc = float(accuracy_score(y_test, y_pred))
        prec = float(precision_score(y_test, y_pred, zero_division=0))
        rec = float(recall_score(y_test, y_pred, zero_division=0))
        f1 = float(f1_score(y_test, y_pred, zero_division=0))

        roc_auc = float(roc_auc_score(y_test, y_prob)) if y_prob is not None else 0.0

        # Confusion Matrix
        cm = confusion_matrix(y_test, y_pred)
        # [[TN, FP], [FN, TP]]
        tn, fp, fn, tp = cm.ravel() if cm.shape == (2, 2) else (0, 0, 0, 0)

        # ROC Curve points (downsampled for smooth chart transmission)
        roc_points = []
        if y_prob is not None:
            fpr, tpr, _ = roc_curve(y_test, y_prob)
            step = max(1, len(fpr) // 25)
            for i in range(0, len(fpr), step):
                roc_points.append({"fpr": round(float(fpr[i]), 3), "tpr": round(float(tpr[i]), 3)})
            if roc_points[-1]["fpr"] != 1.0:
                roc_points.append({"fpr": 1.0, "tpr": 1.0})

        # Feature Importance / Coefficients
        feature_importance_list = self._extract_feature_importance(model_pipeline, preprocessor)

        return {
            "model_name": model_name,
            "display_name": self.supported_models.get(model_name, model_name),
            "train_samples": len(X_train),
            "test_samples": len(X_test),
            "metrics": {
                "accuracy": round(acc * 100, 2),
                "precision": round(prec * 100, 2),
                "recall": round(rec * 100, 2),
                "f1_score": round(f1 * 100, 2),
                "roc_auc": round(roc_auc, 3),
            },
            "confusion_matrix": {
                "true_negative": int(tn),
                "false_positive": int(fp),
                "false_negative": int(fn),
                "true_positive": int(tp),
                "labels": ["Stay (No Churn)", "Churn (Yes)"]
            },
            "roc_curve": roc_points,
            "feature_importance": feature_importance_list[:12],  # top 12 drivers
        }

    def _extract_feature_importance(self, pipeline: Pipeline, preprocessor: ColumnTransformer) -> List[Dict[str, Any]]:
        clf = pipeline.named_steps["classifier"]
        feature_names = []

        # Get feature names after transformation
        try:
            feature_names = preprocessor.get_feature_names_out()
            # Clean up prefixes like num__ or cat__
            feature_names = [f.replace("num__", "").replace("cat__", "") for f in feature_names]
        except Exception:
            feature_names = NUMERICAL_FEATURES + CATEGORICAL_FEATURES

        importance_vals = None
        if hasattr(clf, "feature_importances_"):
            importance_vals = clf.feature_importances_
        elif hasattr(clf, "coef_"):
            importance_vals = np.abs(clf.coef_[0])

        if importance_vals is None or len(importance_vals) != len(feature_names):
            return []

        # Aggregate one-hot encoded categories back to main features for clarity
        aggregated: Dict[str, float] = {}
        for fname, val in zip(feature_names, importance_vals):
            base_name = fname.split("_")[0] if "_" in fname and fname not in NUMERICAL_FEATURES else fname
            # Map clean base name
            if "Contract" in fname:
                base_name = "Contract Type"
            elif "Payment" in fname and "Method" in fname:
                base_name = "Payment Method"
            elif "Internet" in fname:
                base_name = "Internet Service"
            elif "Subscription" in fname or "Plan" in fname:
                base_name = "Subscription Plan"
            elif "Monthly" in fname:
                base_name = "Monthly Charges"
            elif "Total" in fname:
                base_name = "Total Charges"
            elif "Support" in fname:
                base_name = "Support Calls"
            elif "Delays" in fname:
                base_name = "Payment Delays"
            elif "Data" in fname:
                base_name = "Data Usage"
            elif "Call" in fname:
                base_name = "Call Minutes"
            elif "SMS" in fname:
                base_name = "SMS Count"
            elif "Tenure" in fname:
                base_name = "Tenure (Months)"
            elif "Age" in fname:
                base_name = "Age"

            aggregated[base_name] = aggregated.get(base_name, 0.0) + float(val)

        # Normalize to 100%
        total = sum(aggregated.values()) if sum(aggregated.values()) > 0 else 1.0
        result = [
            {"feature": k, "importance": round((v / total) * 100, 2)}
            for k, v in aggregated.items()
        ]
        result.sort(key=lambda x: x["importance"], reverse=True)
        return result
