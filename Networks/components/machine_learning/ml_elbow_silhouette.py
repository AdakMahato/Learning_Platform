"""Arc 6's K-selection tool: runs real from-scratch k-means for every K
in a range, computes WCSS for each (the elbow view) and, optionally,
a genuine per-point silhouette score - both derived entirely from the
actual clustering result, never hardcoded. Reused in MLX-6.4 (the main
K-selection experience) and MLX-6.7 (capstone K choice).

Config:
    instance_id: str
    points: [[x, y], ...]
    k_range: [int, ...] (default [2,3,4,5])
    show_silhouette: bool (default True)
    x_label / y_label: str
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go
import streamlit as st

_COLORS = ["#4C9AFF", "#E74C3C", "#2ECC71", "#F5A623", "#9B59B6", "#1ABC9C", "#E67E22"]


def _dist(a: list[float], b: list[float]) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)


def _kmeans(points: list[list[float]], k: int) -> tuple[list[int], list[list[float]], float]:
    centroids = [list(p) for p in points[:k]]
    assignments = [0] * len(points)
    for _ in range(100):
        assignments = [min(range(k), key=lambda c: _dist(p, centroids[c])) for p in points]
        new_centroids = []
        for c in range(k):
            members = [p for p, a in zip(points, assignments) if a == c]
            new_centroids.append([sum(p[0] for p in members) / len(members), sum(p[1] for p in members) / len(members)] if members else centroids[c])
        if all(_dist(a, b) < 1e-9 for a, b in zip(new_centroids, centroids)):
            centroids = new_centroids
            break
        centroids = new_centroids
    wcss = sum(_dist(p, centroids[a]) ** 2 for p, a in zip(points, assignments))
    return assignments, centroids, wcss


def _silhouette(points: list[list[float]], assignments: list[int], k: int) -> float:
    if k < 2:
        return 0.0
    scores = []
    for i, p in enumerate(points):
        own_cluster = [points[j] for j in range(len(points)) if assignments[j] == assignments[i] and j != i]
        a = sum(_dist(p, q) for q in own_cluster) / len(own_cluster) if own_cluster else 0.0
        others = set(assignments) - {assignments[i]}
        b_values = []
        for c in others:
            members = [points[j] for j in range(len(points)) if assignments[j] == c]
            if members:
                b_values.append(sum(_dist(p, q) for q in members) / len(members))
        b = min(b_values) if b_values else 0.0
        s = (b - a) / max(a, b) if max(a, b) > 0 else 0.0
        scores.append(s)
    return sum(scores) / len(scores)


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_elbow_silhouette_instances", {})
    return all_instances.setdefault(instance_id, {"seen_ks": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_elbow_silhouette_instances", {}).get(instance_id, {})
    return len(state.get("seen_ks", set())) >= state.get("_total", 999)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    points: list[list[float]] = config.get("points", [])
    k_range: list[int] = config.get("k_range", [2, 3, 4, 5])
    show_silhouette = config.get("show_silhouette", True)
    x_label, y_label = config.get("x_label", "x"), config.get("y_label", "y")
    state = _state(instance_id)
    state["_total"] = len(k_range)

    results = {}
    for k in k_range:
        assignments, centroids, wcss = _kmeans(points, k)
        sil = _silhouette(points, assignments, k) if show_silhouette else None
        results[k] = {"assignments": assignments, "centroids": centroids, "wcss": wcss, "silhouette": sil}

    selected_k = st.select_slider("Inspect K:", k_range, value=k_range[0], key=f"{instance_id}_k")
    state["seen_ks"].add(selected_k)
    r = results[selected_k]

    fig = go.Figure()
    for c in range(selected_k):
        xs = [p[0] for p, a in zip(points, r["assignments"]) if a == c]
        ys = [p[1] for p, a in zip(points, r["assignments"]) if a == c]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", marker=dict(size=12, color=_COLORS[c % len(_COLORS)]), name=f"Cluster {c+1}"))
    for c, centroid in enumerate(r["centroids"]):
        fig.add_trace(go.Scatter(x=[centroid[0]], y=[centroid[1]], mode="markers", marker=dict(size=18, symbol="x", color=_COLORS[c % len(_COLORS)], line=dict(width=3, color="black")), showlegend=False))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=x_label, yaxis_title=y_label)
    st.plotly_chart(fig, width="stretch")

    cols = st.columns(2) if show_silhouette else st.columns(1)
    cols[0].metric(f"WCSS at K={selected_k}", f"{r['wcss']:.1f}")
    if show_silhouette:
        cols[1].metric(f"Avg. silhouette at K={selected_k}", f"{r['silhouette']:.3f}")

    st.markdown("##### The Elbow Curve")
    elbow_fig = go.Figure()
    elbow_fig.add_trace(go.Scatter(x=k_range, y=[results[k]["wcss"] for k in k_range], mode="lines+markers", line=dict(color="#4C9AFF")))
    elbow_fig.add_trace(go.Scatter(x=[selected_k], y=[r["wcss"]], mode="markers", marker=dict(size=14, color="#E74C3C")))
    elbow_fig.update_layout(height=260, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="K", yaxis_title="WCSS")
    st.plotly_chart(elbow_fig, width="stretch")
    st.caption("WCSS keeps falling as K rises - the question is where extra clusters stop buying much improvement.")

    if is_complete(instance_id):
        st.success(f"You've inspected every K from {min(k_range)} to {max(k_range)} - notice WCSS never stops decreasing, but the drop-off slows down.")
