"""ML-087 "Look at the Residuals": a gallery of four residual-vs-
predicted patterns (fixed, hand-authored data - no randomness needed
for the lesson to land), each with a "should this concern you?" check.

Config:
    instance_id: str
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

_PATTERNS = {
    "random": {
        "label": "Pattern A",
        "predicted": [10, 15, 20, 25, 30, 35, 40, 45, 50, 55],
        "residual": [1.2, -2.1, 0.4, -1.3, 2.0, -0.6, 1.5, -1.8, 0.3, -0.9],
        "concerning": False,
        "explanation": "A random scatter around zero, no visible shape - this is what a healthy residual plot looks like.",
    },
    "curved": {
        "label": "Pattern B",
        "predicted": [10, 15, 20, 25, 30, 35, 40, 45, 50, 55],
        "residual": [6.4, 2.3, -0.8, -2.9, -4.0, -3.9, -2.8, -0.7, 2.4, 6.5],
        "concerning": True,
        "explanation": "A clear curve - the model is systematically over- and under-predicting depending on the range. This suggests a linear model is missing real curvature in the relationship.",
    },
    "funnel": {
        "label": "Pattern C",
        "predicted": [10, 15, 20, 25, 30, 35, 40, 45, 50, 55],
        "residual": [0.5, -1.0, 1.5, -2.5, 3.0, -4.5, 5.5, -7.0, 8.0, -9.5],
        "concerning": True,
        "explanation": "A widening \"funnel\" - errors grow larger as predictions get larger. The model is far less reliable for bigger predictions than smaller ones.",
    },
    "outliers": {
        "label": "Pattern D",
        "predicted": [10, 15, 20, 25, 30, 35, 40, 45, 50, 55],
        "residual": [0.3, -0.5, 0.2, -0.4, 22.0, 0.1, -0.3, 0.5, -18.0, 0.2],
        "concerning": True,
        "explanation": "Nearly all residuals are tiny except two huge, isolated ones - a few extreme cases are dominating the error picture and deserve individual investigation.",
    },
}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_residual_diagnostics_instances", {})
    return all_instances.setdefault(instance_id, {"correct": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_residual_diagnostics_instances", {}).get(instance_id, {})
    return len(state.get("correct", set())) >= len(_PATTERNS)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _state(instance_id)

    for key, pattern in _PATTERNS.items():
        with st.container(border=True):
            st.markdown(f"##### {pattern['label']}")
            fig = go.Figure(go.Scatter(x=pattern["predicted"], y=pattern["residual"], mode="markers", marker=dict(size=10, color="#4C9AFF")))
            fig.add_hline(y=0, line_dash="dash", line_color="#95A5A6")
            fig.update_layout(xaxis_title="predicted", yaxis_title="residual", height=260, margin=dict(l=10, r=10, t=10, b=10))
            st.plotly_chart(fig, width="stretch", key=f"{instance_id}_{key}_chart")

            already = key in state["correct"]
            choice = st.radio("Should this pattern make you question the model?", ["No - this looks healthy", "Yes - this is concerning"], key=f"{instance_id}_{key}_choice", horizontal=True)
            if st.button("Check", key=f"{instance_id}_{key}_check", disabled=already):
                is_yes = choice.startswith("Yes")
                if is_yes == pattern["concerning"]:
                    state["correct"].add(key)
                    st.rerun()
                else:
                    st.error("Look again at the overall shape, not individual points.")
            if already:
                st.success(pattern["explanation"])

    if is_complete(instance_id):
        st.success("You correctly diagnosed all four residual patterns - this kind of visual check is a standard part of evaluating any regression model.")
