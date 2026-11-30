"""ML-067 "Draw the Data": a gallery of real scatter plots (plain
Python lists plotted with plotly - no eval), each with its own
"what relationship do you see?" check, so the learner practices
reading a scatter plot before any line or formula is introduced.

Config:
    instance_id: str
    datasets: [
        {
            "id": str, "label": str, "x": [float,...], "y": [float,...],
            "x_label": str, "y_label": str,
            "answer": "positive" | "weak" | "none",
        }, ...
    ]
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

_OPTIONS = ["positive", "weak", "none"]
_LABELS = {
    "positive": "Clear positive relationship - as x increases, y tends to increase",
    "weak": "Weak or unclear relationship - some hint of a pattern, but noisy",
    "none": "No obvious relationship",
}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_scatter_gallery_instances", {})
    return all_instances.setdefault(instance_id, {"correct": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_scatter_gallery_instances", {}).get(instance_id, {})
    return len(state.get("correct", set())) >= state.get("_total", 999)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    datasets: list[dict[str, Any]] = config.get("datasets", [])
    state = _state(instance_id)
    state["_total"] = len(datasets)

    for i, ds in enumerate(datasets):
        with st.container(border=True):
            st.markdown(f"##### {ds['label']}")
            fig = go.Figure(go.Scatter(x=ds["x"], y=ds["y"], mode="markers", marker=dict(size=10, color="#4C9AFF")))
            fig.update_layout(
                xaxis_title=ds.get("x_label", "x"), yaxis_title=ds.get("y_label", "y"),
                height=280, margin=dict(l=10, r=10, t=10, b=10),
            )
            st.plotly_chart(fig, width="stretch", key=f"{instance_id}_chart_{i}")

            already_correct = ds["id"] in state["correct"]
            choice = st.radio(
                "What relationship do you see?", _OPTIONS, format_func=lambda o: _LABELS[o],
                key=f"{instance_id}_{ds['id']}_choice", horizontal=False,
            )
            if st.button("Check", key=f"{instance_id}_{ds['id']}_check", disabled=already_correct):
                if choice == ds["answer"]:
                    state["correct"].add(ds["id"])
                    st.rerun()
                else:
                    st.error("Look again at the overall pattern - not just one or two points.")
            if already_correct:
                st.success(f"Correct — {_LABELS[ds['answer']]}.")

    if is_complete(instance_id):
        st.success("You've read every scatter plot correctly - this kind of visual inspection is always the first step before fitting any regression model.")
