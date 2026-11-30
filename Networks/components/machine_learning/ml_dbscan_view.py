"""Arc 6: a real DBSCAN (sklearn.cluster.DBSCAN, controlled/fixed data -
no eval) visualization. The learner adjusts eps and min_samples and
watches which points become dense-region clusters vs. noise - the point
being that some points can be left unclustered entirely, which K-means
can never do.

Config:
    instance_id: str
    points: [[x, y], ...]
    default_eps: float
    default_min_samples: int
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st
from sklearn.cluster import DBSCAN

_COLORS = ["#4C9AFF", "#E74C3C", "#2ECC71", "#F5A623", "#9B59B6", "#1ABC9C"]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_dbscan_view_instances", {})
    return all_instances.setdefault(instance_id, {"tries": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_dbscan_view_instances", {}).get(instance_id, {})
    return len(state.get("tries", set())) >= 2


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    points = config.get("points", [])
    default_eps = config.get("default_eps", 1.5)
    default_min_samples = config.get("default_min_samples", 3)
    state = _state(instance_id)

    cols = st.columns(2)
    eps = cols[0].slider("eps (neighborhood radius)", 0.2, 5.0, float(default_eps), step=0.1, key=f"{instance_id}_eps")
    min_samples = cols[1].slider("min_samples", 2, 10, int(default_min_samples), key=f"{instance_id}_ms")
    state["tries"].add((eps, min_samples))

    labels = DBSCAN(eps=eps, min_samples=min_samples).fit_predict(points)

    fig = go.Figure()
    unique_labels = sorted(set(labels))
    for lab in unique_labels:
        xs = [p[0] for p, l in zip(points, labels) if l == lab]
        ys = [p[1] for p, l in zip(points, labels) if l == lab]
        if lab == -1:
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", marker=dict(size=10, color="#CCCCCC", symbol="x"), name="Noise"))
        else:
            fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", marker=dict(size=12, color=_COLORS[lab % len(_COLORS)]), name=f"Cluster {lab+1}"))
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig, width="stretch")

    n_clusters = len([l for l in unique_labels if l != -1])
    n_noise = sum(1 for l in labels if l == -1)
    cols2 = st.columns(2)
    cols2[0].metric("Clusters found", n_clusters)
    cols2[1].metric("Points labeled noise", n_noise)
    st.caption("eps controls how close points must be to count as neighbors; min_samples is how many neighbors a point needs to anchor a dense region. Unlike K-means, DBSCAN can leave points unassigned entirely.")

    if is_complete(instance_id):
        st.success("You've tried multiple eps/min_samples settings and seen the noise count respond.")
