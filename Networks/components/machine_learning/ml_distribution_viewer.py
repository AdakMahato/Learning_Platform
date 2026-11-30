"""ML-029 "Read the Shape of the Data": a small gallery of distribution
shapes the learner switches between - symmetric, right-skewed,
left-skewed, and multi-modal - each as a real histogram, not a
decorative sketch.

What the learner can notice: where most observations sit, where the
"tail" stretches, and whether there's one cluster or several. What
misconception this prevents: that center and spread alone are enough
to understand a dataset - two datasets can share both and still look
completely different shaped.

Reused in ML-034 with a different dataset (config-driven), so the
learner has to apply shape-reading to an unfamiliar variable, not just
recognize the same four canned pictures again.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

_PRESETS = {
    "symmetric": {"label": "A. Roughly symmetric", "data": [20, 22, 23, 24, 24, 25, 25, 25, 26, 26, 27, 28, 30]},
    "right_skew": {"label": "B. Right-skewed", "data": [30, 31, 32, 33, 34, 34, 35, 36, 37, 45, 55, 70, 95]},
    "left_skew": {"label": "C. Left-skewed", "data": [10, 40, 65, 78, 82, 85, 86, 87, 88, 88, 89, 90, 90]},
    "multimodal": {"label": "D. Multi-modal", "data": [10, 11, 12, 13, 30, 31, 32, 33, 50, 51, 52, 53, 54]},
}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_distribution_viewer_instances", {})
    return all_instances.setdefault(instance_id, {"viewed": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_distribution_viewer_instances", {}).get(instance_id, {})
    return len(state.get("viewed", set())) >= 4


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    presets = config.get("presets", _PRESETS)
    state = _state(instance_id)

    st.markdown("#### 📊 Four Shapes")
    shape_key = st.radio("Choose a shape to look at:", list(presets), format_func=lambda k: presets[k]["label"], key=f"{instance_id}_shape", horizontal=True)
    state["viewed"].add(shape_key)

    data = presets[shape_key]["data"]
    fig = go.Figure(go.Histogram(x=data, marker=dict(color="#4C9AFF"), nbinsx=8))
    fig.update_layout(
        xaxis_title=config.get("x_label", "Value"), yaxis_title="Count",
        margin=dict(l=10, r=10, t=10, b=10), height=280,
    )
    st.plotly_chart(fig, width="stretch")

    st.caption(f"Viewed {len(state['viewed'])} of 4 shapes.")
    if is_complete(instance_id):
        st.success("You've looked at all four shapes.")
