"""A small, generic number-line visualizer: plots a handful of values as
points on a labeled axis, optionally marking the mean and/or
highlighting one point.

Reused across Arc 2 wherever the point is to make spread (or an odd
one out) visually obvious rather than just numeric: same-mean/
different-spread datasets (ML-026, ML-028) and outlier-spotting
(ML-030). Purely illustrative - no notion of completion of its own.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    label = config.get("label", "")
    values = config.get("values", [])
    mean_marker = config.get("mean_marker")
    highlight = config.get("highlight")
    x_range = config.get("x_range")

    if label:
        st.caption(label)

    fig = go.Figure()
    colors = ["#E74C3C" if v == highlight else "#4C9AFF" for v in values]
    fig.add_trace(go.Scatter(
        x=values, y=[0] * len(values), mode="markers+text",
        text=[str(v) for v in values], textposition="top center",
        marker=dict(size=14, color=colors), showlegend=False,
    ))
    if mean_marker is not None:
        fig.add_trace(go.Scatter(
            x=[mean_marker], y=[0], mode="markers", marker=dict(size=16, color="#2ECC71", symbol="diamond"),
            name=f"Mean = {mean_marker}",
        ))
    fig.update_yaxes(visible=False, range=[-1, 1])
    if x_range:
        fig.update_xaxes(range=x_range)
    fig.update_layout(height=160, margin=dict(l=10, r=10, t=10, b=30), showlegend=mean_marker is not None)
    st.plotly_chart(fig, width="stretch")
