"""A small, purely illustrative multi-line chart: plots several
y = mx + b lines on one shared axis so slope/intercept differences
(positive, zero, negative, steep, shallow) are visually obvious side
by side. No interaction, no notion of completion - like
pipeline_diagram and ml_number_line, always reported complete.

Config:
    x_range: [min, max]
    lines: [{"slope": float, "intercept": float, "label": str, "color": str | None}, ...]
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

_DEFAULT_COLORS = ["#4C9AFF", "#E74C3C", "#2ECC71", "#F5A623", "#9B59B6"]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    x_range = config.get("x_range", [0, 10])
    lines: list[dict[str, Any]] = config.get("lines", [])
    if not lines:
        st.caption("No lines configured.")
        return

    fig = go.Figure()
    for i, line in enumerate(lines):
        slope, intercept = line.get("slope", 1.0), line.get("intercept", 0.0)
        x_vals = [x_range[0], x_range[1]]
        y_vals = [slope * xv + intercept for xv in x_vals]
        color = line.get("color") or _DEFAULT_COLORS[i % len(_DEFAULT_COLORS)]
        fig.add_trace(go.Scatter(x=x_vals, y=y_vals, mode="lines", line=dict(color=color, width=3), name=line.get("label", f"y = {slope}x + {intercept}")))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="x", yaxis_title="y")
    st.plotly_chart(fig, width="stretch")
