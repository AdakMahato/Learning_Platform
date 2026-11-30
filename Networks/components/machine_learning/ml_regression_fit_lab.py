"""ML-082 "Fit Your First Regression Model" / ML-083 "Read the Model":
a real scikit-learn LinearRegression, fit on a small fixed dataset -
genuine library code executed on developer-controlled data (never on
arbitrary learner input, never eval/exec), exactly like earlier labs
used real pandas.

Two sections via config["section"]:
    "fit_predict" - shows the fit/predict code, runs it, lets the
                    learner enter a new x and see a live prediction.
    "read_model"  - surfaces model.coef_ / model.intercept_, connects
                    them explicitly to y = mx + b, and lets the learner
                    predict by hand and compare against model.predict().

Config:
    instance_id: str
    section: "fit_predict" | "read_model"
    x / y: [float, ...]
    x_label / y_label: str
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from sklearn.linear_model import LinearRegression


def _fit(x: list[float], y: list[float]) -> LinearRegression:
    model = LinearRegression()
    model.fit(np.array(x).reshape(-1, 1), np.array(y))
    return model


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_regression_fit_lab_instances", {})
    return all_instances.setdefault(instance_id, {"predicted_once": False, "manual_checked": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_regression_fit_lab_instances", {}).get(instance_id, {})
    section = state.get("_last_section")
    if section == "fit_predict":
        return bool(state.get("predicted_once"))
    if section == "read_model":
        return bool(state.get("manual_checked"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "fit_predict")
    x: list[float] = config.get("x", [])
    y: list[float] = config.get("y", [])
    x_label = config.get("x_label", "x")
    y_label = config.get("y_label", "y")
    state = _state(instance_id)
    state["_last_section"] = section

    model = _fit(x, y)

    if section == "fit_predict":
        _render_fit_predict(instance_id, state, model, x, y, x_label, y_label)
    elif section == "read_model":
        _render_read_model(instance_id, state, model, x, y, x_label, y_label)
    else:
        st.error(f"Unknown ml_regression_fit_lab section: '{section}'")


def _render_fit_predict(instance_id, state, model, x, y, x_label, y_label) -> None:
    st.markdown("##### The Code")
    st.code(
        "from sklearn.linear_model import LinearRegression\n\n"
        "model = LinearRegression()\n"
        "model.fit(X_train, y_train)      # X: inputs, y: the target\n\n"
        "predictions = model.predict(X_train)",
        language="python",
    )
    st.caption(
        "`model.fit(X, y)` is exactly the fit() you met back in Arc 1 - the model learns from data. "
        "`model.predict(X)` is exactly that same predict() - the model produces outputs for new inputs."
    )

    predictions = model.predict(np.array(x).reshape(-1, 1))
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", marker=dict(size=9, color="#4C9AFF"), name="Actual"))
    fig.add_trace(go.Scatter(x=x, y=predictions, mode="lines", line=dict(color="#E74C3C", width=3), name="Fitted line"))
    fig.update_layout(xaxis_title=x_label, yaxis_title=y_label, height=320, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig, width="stretch")

    st.markdown("##### Try a Prediction")
    new_x = st.number_input(f"New {x_label}", value=float(x[0]), key=f"{instance_id}_newx")
    if st.button("Predict", key=f"{instance_id}_predict"):
        pred = model.predict(np.array([[new_x]]))[0]
        state["predicted_once"] = True
        state["last_pred"] = pred
        state["last_x"] = new_x
        st.rerun()

    if state.get("predicted_once"):
        st.success(f"model.predict([[{state['last_x']}]]) → **{state['last_pred']:.2f}**")

    if is_complete(instance_id):
        st.info("This is the same fit()/predict() pattern from Arc 1 - now on a real numeric target instead of a category.")


def _render_read_model(instance_id, state, model, x, y, x_label, y_label) -> None:
    slope = float(model.coef_[0])
    intercept = float(model.intercept_)

    st.markdown("##### Inspecting the Fitted Model")
    st.code(f"model.coef_       # → [{slope:.3f}]\nmodel.intercept_  # → {intercept:.3f}", language="python")
    st.markdown(f"This is exactly `y = mx + b` with **m = {slope:.3f}** and **b = {intercept:.3f}**.")
    st.caption("Neither number was chosen by hand - both were learned from the data by the fitting process.")

    st.divider()
    st.markdown("##### Predict By Hand, Then Compare")
    test_x = st.slider(f"Pick an {x_label}", float(min(x)), float(max(x)), float(x[len(x) // 2]), key=f"{instance_id}_slider")
    manual_pred = st.number_input("Your hand-calculated prediction (m × x + b)", value=0.0, step=0.5, key=f"{instance_id}_manual")

    if st.button("Compare with model.predict()", key=f"{instance_id}_compare"):
        model_pred = float(model.predict(np.array([[test_x]]))[0])
        state["manual_checked"] = True
        state["match"] = abs(manual_pred - model_pred) < 0.5
        state["model_pred"] = model_pred
        st.rerun()

    if state.get("manual_checked"):
        if state["match"]:
            st.success(f"Matches — model.predict() also gives ≈ {state['model_pred']:.2f}.")
        else:
            st.error(f"Not quite — model.predict() gives {state['model_pred']:.2f}. Recompute m × x + b with the coefficients above.")

    if is_complete(instance_id):
        st.info("The model's coefficients ARE the line - once you know m and b, you can reproduce every prediction by hand.")
