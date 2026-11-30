"""ML-068 "Draw Your First Prediction Line": a scatter plot plus two
sliders (slope, intercept) the learner adjusts to visually fit a line
before any formula or fitting algorithm is introduced. Residual
segments (dashed, point-to-line) and the sum of squared residuals
update live, purely as feedback - nothing here picks the "best" line
for the learner.

Config:
    instance_id: str
    x / y: [float, ...]                 - the real data points
    x_label / y_label: str
    slope_range: [min, max]             - default [-2, 10]
    intercept_range: [min, max]         - default [-10, 40]
    default_slope / default_intercept: float
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

_MIN_TRIES = 3


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_draggable_line_instances", {})
    return all_instances.setdefault(instance_id, {"tries": set(), "locked_in": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_draggable_line_instances", {}).get(instance_id, {})
    return bool(state.get("locked_in")) and len(state.get("tries", set())) >= _MIN_TRIES


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    x: list[float] = config.get("x", [])
    y: list[float] = config.get("y", [])
    x_label = config.get("x_label", "x")
    y_label = config.get("y_label", "y")
    slope_range = config.get("slope_range", [-2.0, 10.0])
    intercept_range = config.get("intercept_range", [-10.0, 40.0])
    state = _state(instance_id)

    col1, col2 = st.columns(2)
    with col1:
        slope = st.slider("Slope (m)", float(slope_range[0]), float(slope_range[1]), float(config.get("default_slope", 1.0)), step=0.1, key=f"{instance_id}_slope")
    with col2:
        intercept = st.slider("Intercept (b)", float(intercept_range[0]), float(intercept_range[1]), float(config.get("default_intercept", 0.0)), step=0.5, key=f"{instance_id}_intercept")

    state["tries"].add((round(slope, 1), round(intercept, 1)))

    predictions = [slope * xi + intercept for xi in x]
    residuals = [yi - pi for yi, pi in zip(y, predictions)]
    sse = sum(r * r for r in residuals)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="markers", marker=dict(size=10, color="#4C9AFF"), name="Actual data"))
    line_x = [min(x), max(x)]
    line_y = [slope * lx + intercept for lx in line_x]
    fig.add_trace(go.Scatter(x=line_x, y=line_y, mode="lines", line=dict(color="#E74C3C", width=3), name=f"y = {slope:.1f}x + {intercept:.1f}"))
    for xi, yi, pi in zip(x, y, predictions):
        fig.add_trace(go.Scatter(x=[xi, xi], y=[yi, pi], mode="lines", line=dict(color="#95A5A6", width=1, dash="dot"), showlegend=False))
    fig.update_layout(xaxis_title=x_label, yaxis_title=y_label, height=380, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig, width="stretch")

    st.metric("Sum of squared residuals (lower = tighter fit)", f"{sse:,.1f}")
    st.caption("The dashed segments are residuals - the vertical gap between each actual point and your line's prediction.")

    if st.button("✅ I'm happy with this fit", key=f"{instance_id}_lock", disabled=len(state["tries"]) < _MIN_TRIES):
        state["locked_in"] = True
        state["final_slope"], state["final_intercept"], state["final_sse"] = slope, intercept, sse
        st.rerun()

    if len(state["tries"]) < _MIN_TRIES:
        st.caption(f"Try at least {_MIN_TRIES} different slope/intercept combinations before locking one in.")

    if state.get("locked_in"):
        st.success(f"Locked in: slope = {state['final_slope']:.1f}, intercept = {state['final_intercept']:.1f}, sum of squared residuals = {state['final_sse']:,.1f}.")
