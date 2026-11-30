"""MLX-5.3: interactive sigmoid curve. The learner drags a model score
(z) and watches the resulting probability (p) move along the curve -
built entirely from plain math.exp (no eval), so the S-shape and the
z=0 -> p=0.5 anchor are exact, not illustrative.

Config:
    instance_id: str
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go
import streamlit as st

_REQUIRED_REGIONS = {"zero", "positive", "negative"}


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_sigmoid_explorer_instances", {})
    return all_instances.setdefault(instance_id, {"seen_regions": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_sigmoid_explorer_instances", {}).get(instance_id, {})
    return _REQUIRED_REGIONS.issubset(state.get("seen_regions", set()))


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _state(instance_id)

    z = st.slider("Model score (z)", -6.0, 6.0, 0.0, step=0.25, key=f"{instance_id}_z")
    p = _sigmoid(z)

    if abs(z) < 0.05:
        state["seen_regions"].add("zero")
    elif z > 0:
        state["seen_regions"].add("positive")
    else:
        state["seen_regions"].add("negative")

    zs = [i / 20 for i in range(-120, 121)]
    ps = [_sigmoid(zi) for zi in zs]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=zs, y=ps, mode="lines", line=dict(color="#4C9AFF", width=3), name="sigmoid"))
    fig.add_trace(go.Scatter(x=[z], y=[p], mode="markers", marker=dict(size=16, color="#E74C3C"), name="current"))
    fig.add_hline(y=0.5, line=dict(color="gray", width=1, dash="dot"))
    fig.add_vline(x=0, line=dict(color="gray", width=1, dash="dot"))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="z (model score)", yaxis_title="p (probability)", yaxis=dict(range=[0, 1]))
    st.plotly_chart(fig, width="stretch")

    st.metric("p = 1 / (1 + e^(−z))", f"{p:.3f}", help=f"z = {z:.2f}")
    if abs(z) < 0.05:
        st.info("z = 0 → p = 0.5 exactly - the model score and the probability are perfectly balanced.")
    elif z > 0:
        st.info(f"z > 0 → p > 0.5 ({p:.2f}) - a positive score pushes the probability above the midpoint.")
    else:
        st.info(f"z < 0 → p < 0.5 ({p:.2f}) - a negative score pushes the probability below the midpoint.")

    if is_complete(instance_id):
        st.success("You've seen all three regions: z=0 (p=0.5), z>0 (p>0.5), and z<0 (p<0.5).")
    else:
        missing = _REQUIRED_REGIONS - state["seen_regions"]
        st.caption(f"Still explore: {', '.join(sorted(missing))}")
