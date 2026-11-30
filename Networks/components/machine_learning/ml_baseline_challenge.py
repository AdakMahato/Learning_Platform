"""ML-086 "The Baseline Challenge": compares a real regression model
against the simplest possible baseline (predict the mean for
everyone), reusing the exact delivery-time numbers from Arc 1's
ML-014 error-calculator lab for continuity - the same actual/predicted
values, now placed against a baseline for the first time.

Config:
    instance_id: str
    actual / model_predicted: [float, ...]
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def _metrics(actual: list[float], predicted: list[float]) -> dict[str, float]:
    errors = [a - p for a, p in zip(actual, predicted)]
    mae = sum(abs(e) for e in errors) / len(errors)
    mse = sum(e * e for e in errors) / len(errors)
    return {"mae": mae, "mse": mse}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_baseline_challenge_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_baseline_challenge_instances", {}).get(instance_id, {})
    return state.get("decision") is not None


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    actual: list[float] = config.get("actual", [])
    model_predicted: list[float] = config.get("model_predicted", [])
    state = _state(instance_id)

    mean_actual = sum(actual) / len(actual)
    baseline_predicted = [mean_actual] * len(actual)

    baseline_m = _metrics(actual, baseline_predicted)
    model_m = _metrics(actual, model_predicted)

    st.markdown(f"##### Baseline: predict the mean ({mean_actual:.2f}) for every single delivery")
    st.dataframe(
        {"actual": actual, "baseline prediction": [round(mean_actual, 2)] * len(actual), "model prediction": model_predicted},
        width="stretch", hide_index=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Baseline**")
        st.metric("MAE", f"{baseline_m['mae']:.2f}")
        st.metric("MSE", f"{baseline_m['mse']:.2f}")
    with col2:
        st.markdown("**Regression model**")
        st.metric("MAE", f"{model_m['mae']:.2f}")
        st.metric("MSE", f"{model_m['mse']:.2f}")

    decision = st.radio(
        "Did the regression model actually earn its complexity over the baseline?",
        ["Yes - clearly lower error than the baseline", "No - about the same or worse than the baseline", "Need more information"],
        key=f"{instance_id}_decision",
    )
    if st.button("Lock in my answer", key=f"{instance_id}_lock"):
        state["decision"] = decision
        st.rerun()

    if state.get("decision"):
        correct = state["decision"].startswith("Yes")
        if correct:
            st.success(f"Right - MAE dropped from {baseline_m['mae']:.2f} to {model_m['mae']:.2f}, and MSE from {baseline_m['mse']:.2f} to {model_m['mse']:.2f}. The model is meaningfully better than just guessing the average every time.")
        else:
            st.warning(f"Look again at the numbers: MAE went from {baseline_m['mae']:.2f} (baseline) to {model_m['mae']:.2f} (model) - a large drop. This model does earn its complexity here.")
