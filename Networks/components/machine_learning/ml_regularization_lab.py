"""Arc 10's Ridge/Lasso regularization lab (MLX-10.4) - real fits at a
learner-chosen alpha, on fixed, genuinely multi-feature data (some
signal, some pure noise), so coefficient shrinkage and Lasso's exact
zeroing are both real, verified behavior.

Modes via config["mode"]:
    "alpha_slider"     - one alpha slider, real Ridge (or Lasso) fit,
                         showing every coefficient plus train/validation
                         score.
    "coefficient_path" - real Ridge AND Lasso fit across a whole range
                         of alpha values, plotted as coefficient paths
                         side by side.

Config:
    instance_id: str
    mode: "alpha_slider" | "coefficient_path"
    method: "ridge" | "lasso" (default "ridge", "alpha_slider" only)
    feature_names: [str, ...]
    X_train / y_train / X_val / y_val: real fixed arrays (already scaled)
    alpha_options: [float, ...] (default [0, 0.01, 0.1, 1, 10, 100])
    alpha_range: [float, ...] (default [0.001,0.01,0.1,1,10,100], "coefficient_path" only)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from sklearn.linear_model import Ridge, Lasso


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_regularization_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen_alphas": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_regularization_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "alpha_slider":
        return len(state.get("seen_alphas", set())) >= 3
    if mode == "coefficient_path":
        return bool(state.get("viewed"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "alpha_slider")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "alpha_slider":
        _render_alpha_slider(instance_id, state, config)
    elif mode == "coefficient_path":
        _render_coefficient_path(instance_id, state, config)
    else:
        st.error(f"Unknown ml_regularization_lab mode: '{mode}'")


def _render_alpha_slider(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    method = config.get("method", "ridge")
    feature_names = config.get("feature_names", [])
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
    X_val, y_val = np.array(config["X_val"]), np.array(config["y_val"])
    alpha_options = config.get("alpha_options", [0, 0.01, 0.1, 1, 10, 100])

    alpha = st.select_slider("alpha", options=alpha_options, value=alpha_options[0], key=f"{instance_id}_alpha")
    state["seen_alphas"].add(alpha)

    cls = Ridge if method == "ridge" else Lasso
    kwargs = {"max_iter": 5000} if method == "lasso" else {}
    model = cls(alpha=alpha, **kwargs) if alpha > 0 else cls(alpha=1e-9, **kwargs)
    model.fit(X_train, y_train)

    st.code(f"from sklearn.linear_model import {'Ridge' if method=='ridge' else 'Lasso'}\n\nmodel = {'Ridge' if method=='ridge' else 'Lasso'}(alpha={alpha})\nmodel.fit(X_train, y_train)", language="python")

    fig = go.Figure(go.Bar(x=feature_names, y=model.coef_, marker_color="#4C9AFF"))
    fig.update_layout(height=280, margin=dict(l=10, r=10, t=10, b=10), yaxis_title="Coefficient value")
    st.plotly_chart(fig, width="stretch")

    zero_count = sum(1 for c in model.coef_ if abs(c) < 1e-6)
    c1, c2, c3 = st.columns(3)
    c1.metric("Train R²", f"{model.score(X_train, y_train):.3f}")
    c2.metric("Validation R²", f"{model.score(X_val, y_val):.3f}")
    c3.metric("Coefficients at exactly 0", zero_count)

    if is_complete(instance_id):
        st.success("You've tried multiple alpha values and watched real coefficients and scores respond.")


def _render_coefficient_path(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    feature_names = config.get("feature_names", [])
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
    alphas = config.get("alpha_range", [0.001, 0.01, 0.1, 1, 10, 100])

    ridge_paths = {name: [] for name in feature_names}
    lasso_paths = {name: [] for name in feature_names}
    for a in alphas:
        r = Ridge(alpha=a).fit(X_train, y_train)
        l = Lasso(alpha=a, max_iter=5000).fit(X_train, y_train)
        for i, name in enumerate(feature_names):
            ridge_paths[name].append(r.coef_[i])
            lasso_paths[name].append(l.coef_[i])

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Ridge**")
        fig_r = go.Figure()
        for name in feature_names:
            fig_r.add_trace(go.Scatter(x=alphas, y=ridge_paths[name], mode="lines+markers", name=name))
        fig_r.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), xaxis_type="log", xaxis_title="alpha", yaxis_title="coefficient")
        st.plotly_chart(fig_r, width="stretch")
    with col2:
        st.markdown("**Lasso**")
        fig_l = go.Figure()
        for name in feature_names:
            fig_l.add_trace(go.Scatter(x=alphas, y=lasso_paths[name], mode="lines+markers", name=name))
        fig_l.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), xaxis_type="log", xaxis_title="alpha", yaxis_title="coefficient")
        st.plotly_chart(fig_l, width="stretch")

    st.caption(
        "Ridge's lines bend toward zero smoothly but rarely land exactly on it. Lasso's lines can hit "
        "exactly zero and stay there past a certain alpha - a real, structural difference between the two "
        "penalties, not just a difference in how aggressively they shrink."
    )
    state["viewed"] = True

    if is_complete(instance_id):
        st.success("You've compared real Ridge and Lasso coefficient paths across a full alpha range.")
