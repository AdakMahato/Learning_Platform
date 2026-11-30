"""Arc 6: a real dendrogram (scipy.cluster.hierarchy, safe/controlled -
no eval) with a movable horizontal cut line. Purely visual by design
(MLX-6.5's "different algorithms see different structures" point) - the
learner drags the cut height and watches the number of resulting groups
change, with no formulas required.

Config:
    instance_id: str
    points: [[x, y], ...]
    labels: [str, ...] (optional, one per point)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from scipy.cluster.hierarchy import dendrogram, linkage, fcluster

_COLORS = ["#4C9AFF", "#E74C3C", "#2ECC71", "#F5A623", "#9B59B6", "#1ABC9C"]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_hierarchical_view_instances", {})
    return all_instances.setdefault(instance_id, {"cuts_tried": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_hierarchical_view_instances", {}).get(instance_id, {})
    return len(state.get("cuts_tried", set())) >= 2


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    points = np.array(config.get("points", []))
    labels = config.get("labels") or [str(i) for i in range(len(points))]
    state = _state(instance_id)

    Z = linkage(points, method="average")
    max_height = float(Z[:, 2].max())

    dendro = dendrogram(Z, labels=labels, no_plot=True)

    fig = go.Figure()
    for xs, ys in zip(dendro["icoord"], dendro["dcoord"]):
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color="#4C9AFF"), showlegend=False))
    cut = st.slider("Cut height", 0.0, round(max_height * 1.1, 2), round(max_height * 0.5, 2), key=f"{instance_id}_cut")
    state["cuts_tried"].add(round(cut, 1))
    fig.add_hline(y=cut, line=dict(color="#E74C3C", dash="dash"))
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="observations", yaxis_title="merge distance")
    st.plotly_chart(fig, width="stretch")

    n_clusters = len(set(fcluster(Z, t=cut, criterion="distance"))) if cut > 0 else len(points)
    st.metric("Groups at this cut height", n_clusters)
    st.caption("Lower the cut and clusters split apart; raise it and they merge - the same data supports several valid numbers of groups, exactly like MLX-6.1.")

    if is_complete(instance_id):
        st.success("You've moved the cut line and watched the number of groups change without running any algorithm again.")
