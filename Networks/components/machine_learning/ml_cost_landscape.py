"""ML-079 "Meet the Cost Function": the learner picks a slope (with
intercept held fixed) on the REAL delivery dataset, sees the resulting
predictions/errors, and watches where that choice lands on the actual
MSE-vs-slope curve for this data - making "training searches for the
parameters that minimize a cost function" concrete rather than
abstract.

Config:
    instance_id: str
    x / y: [float, ...]
    intercept: float           - held fixed for this activity
    slope_range: [min, max]
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

_MIN_TRIES = 3


def _mse(x: list[float], y: list[float], slope: float, intercept: float) -> float:
    preds = [slope * xi + intercept for xi in x]
    return sum((yi - pi) ** 2 for yi, pi in zip(y, preds)) / len(y)


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_cost_landscape_instances", {})
    return all_instances.setdefault(instance_id, {"tries": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_cost_landscape_instances", {}).get(instance_id, {})
    return len(state.get("tries", set())) >= _MIN_TRIES


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    x: list[float] = config.get("x", [])
    y: list[float] = config.get("y", [])
    intercept = config.get("intercept", 10.0)
    slope_range = config.get("slope_range", [-1.0, 8.0])
    state = _state(instance_id)

    slope = st.slider("Slope (m) — intercept is fixed at " + str(intercept), float(slope_range[0]), float(slope_range[1]), float(slope_range[0]), step=0.2, key=f"{instance_id}_slope")
    state["tries"].add(round(slope, 1))

    current_mse = _mse(x, y, slope, intercept)
    preds = [slope * xi + intercept for xi in x]
    errors = [yi - pi for yi, pi in zip(y, preds)]

    col1, col2 = st.columns(2)
    with col1:
        fig1 = go.Figure()
        fig1.add_trace(go.Scatter(x=x, y=y, mode="markers", marker=dict(size=9, color="#4C9AFF"), name="Actual"))
        line_x = [min(x), max(x)]
        line_y = [slope * lx + intercept for lx in line_x]
        fig1.add_trace(go.Scatter(x=line_x, y=line_y, mode="lines", line=dict(color="#E74C3C", width=3), name="Model"))
        fig1.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), title="Model vs. data")
        st.plotly_chart(fig1, width="stretch")
    with col2:
        sample_slopes = [slope_range[0] + i * (slope_range[1] - slope_range[0]) / 40 for i in range(41)]
        sample_costs = [_mse(x, y, m, intercept) for m in sample_slopes]
        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(x=sample_slopes, y=sample_costs, mode="lines", line=dict(color="#95A5A6", width=2), name="Cost (MSE)"))
        fig2.add_trace(go.Scatter(x=[slope], y=[current_mse], mode="markers", marker=dict(size=14, color="#E74C3C"), name="Your slope"))
        fig2.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="slope (m)", yaxis_title="MSE (cost)", title="Cost vs. slope")
        st.plotly_chart(fig2, width="stretch")

    st.metric("Current MSE (cost) at this slope", f"{current_mse:,.2f}")
    st.caption(
        "Every point on the right-hand curve is: pick a slope → get predictions → get errors → square and average them "
        "into one cost number. Training is the process of searching this curve for a low point."
    )

    if is_complete(instance_id):
        st.success("You've explored enough slopes to see the shape of the cost curve - notice it has one clear low point.")
