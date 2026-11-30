"""ML-084 "How Good Is the Model?": fit a real LinearRegression on a
training split, then compute MAE/MSE/RMSE (and R²) on BOTH the training
and test splits - using the exact formulas taught earlier (plain Python
arithmetic, not a black-box metrics import) - so train-vs-test
performance is directly comparable and visibly different.

Also used in Arc 8 (MLX-8.6) for real MULTI-feature regression - train_x/
test_x accept either a flat list of numbers (single feature, the original
Arc 4 usage) or a list of per-row feature lists (multi-feature). Two
separately-configured instances of this same component - one with a
leakage feature included, one without - is how the capstone's "before vs.
after removing leakage" iteration evidence is produced, without a
dedicated leakage-comparison component.

Config:
    instance_id: str
    train_x / test_x: [float, ...] OR [[float, ...], ...]  (multi-feature)
    train_y / test_y: [float, ...]
    x_label / y_label: str
    feature_names: [str, ...]  (optional - labels for model.coef_ when multi-feature)
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import streamlit as st
from sklearn.linear_model import LinearRegression


def _metrics(actual: list[float], predicted: list[float]) -> dict[str, float]:
    errors = [a - p for a, p in zip(actual, predicted)]
    mae = sum(abs(e) for e in errors) / len(errors)
    mse = sum(e * e for e in errors) / len(errors)
    rmse = math.sqrt(mse)
    mean_actual = sum(actual) / len(actual)
    ss_tot = sum((a - mean_actual) ** 2 for a in actual)
    ss_res = sum(e * e for e in errors)
    r2 = 1 - (ss_res / ss_tot) if ss_tot else 0.0
    return {"mae": mae, "mse": mse, "rmse": rmse, "r2": r2}


def _as_matrix(x: list[Any]) -> np.ndarray:
    arr = np.array(x)
    return arr.reshape(-1, 1) if arr.ndim == 1 else arr


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_regression_eval_lab_instances", {})
    return all_instances.setdefault(instance_id, {"computed": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_regression_eval_lab_instances", {}).get(instance_id, {})
    return bool(state.get("computed"))


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    train_x, train_y = config.get("train_x", []), config.get("train_y", [])
    test_x, test_y = config.get("test_x", []), config.get("test_y", [])
    x_label = config.get("x_label", "x")
    y_label = config.get("y_label", "y")
    state = _state(instance_id)

    st.markdown(f"##### Training set ({len(train_x)} points) → Test set ({len(test_x)} points)")
    st.caption("The model only ever sees the training set during fit() - the test set stays untouched until evaluation.")

    feature_names: list[str] = config.get("feature_names", [])

    if st.button("🧮 Fit and evaluate", key=f"{instance_id}_run"):
        model = LinearRegression()
        X_train_mat, X_test_mat = _as_matrix(train_x), _as_matrix(test_x)
        model.fit(X_train_mat, np.array(train_y))
        train_pred = model.predict(X_train_mat).tolist()
        test_pred = model.predict(X_test_mat).tolist()
        state["train_metrics"] = _metrics(train_y, train_pred)
        state["test_metrics"] = _metrics(test_y, test_pred)
        state["coefs"] = model.coef_.tolist()
        state["computed"] = True
        st.rerun()

    if state.get("computed"):
        train_m, test_m = state["train_metrics"], state["test_metrics"]
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Training performance**")
            st.metric("MAE", f"{train_m['mae']:.2f}")
            st.metric("MSE", f"{train_m['mse']:.2f}")
            st.metric("RMSE", f"{train_m['rmse']:.2f}")
            st.metric("R²", f"{train_m['r2']:.3f}")
        with col2:
            st.markdown("**Test performance**")
            st.metric("MAE", f"{test_m['mae']:.2f}")
            st.metric("MSE", f"{test_m['mse']:.2f}")
            st.metric("RMSE", f"{test_m['rmse']:.2f}")
            st.metric("R²", f"{test_m['r2']:.3f}")
        if feature_names and state.get("coefs"):
            st.caption("Coefficients: " + ", ".join(f"{n}={c:.3f}" for n, c in zip(feature_names, state["coefs"])))

        gap = test_m["mae"] - train_m["mae"]
        if gap > train_m["mae"] * 0.5:
            st.warning(f"Test MAE is noticeably higher than training MAE (gap ≈ {gap:.2f}) - a sign the model may not generalize as well as training performance alone would suggest.")
        else:
            st.success("Test performance is reasonably close to training performance - a good sign, though still worth checking further (residuals, R², a baseline).")
        st.caption("This is exactly the train/test discipline from Arc 3 and Arc 1's generalization lesson - never judge a model only on training performance.")
