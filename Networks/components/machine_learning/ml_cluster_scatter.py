"""Arc 6's general-purpose cluster scatter view - reused across MLX-6.1
(manual grouping, before any algorithm exists), MLX-6.2 (raw vs. scaled
geometry), MLX-6.4 (same data at different K), and MLX-6.5 (the failure
lab's tricky dataset shapes). Rather than build four near-identical
scatter components, this one component's `mode` picks the behavior.

Modes via config["mode"]:
    "manual"   - unlabeled points; the learner clicks a "current group"
                 selector and assigns points to it one at a time (no
                 algorithm involved at all) - MLX-6.1's manual grouping.
    "scaling"  - the same points shown two ways (raw / min-max scaled),
                 toggle-able, so the learner can see the geometry change.
    "kmeans"   - runs a real from-scratch k-means (same Lloyd's-algorithm
                 math as ml_kmeans_simulator, run silently to
                 convergence) for a given K and displays the resulting
                 colored clusters, centroids, and WCSS - used wherever a
                 finished clustering result (not the step-by-step
                 process) is what matters: comparing K values, or seeing
                 whether a shape defeats k-means.

Config:
    instance_id: str
    mode: "manual" | "scaling" | "kmeans"
    points: [[x, y], ...]
    x_label / y_label: str

    # "manual"
    group_names: [str, ...] (default ["Group A", "Group B", "Group C"])

    # "kmeans"
    k: int
    seed_centroids: [[x, y], ...] optional - else the first k points are used
    note: str (optional) - shown under the chart
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go
import streamlit as st

_COLORS = ["#4C9AFF", "#E74C3C", "#2ECC71", "#F5A623", "#9B59B6", "#1ABC9C", "#E67E22"]


def _dist(a: list[float], b: list[float]) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)


def _kmeans(points: list[list[float]], k: int, seed: list[list[float]] | None) -> tuple[list[int], list[list[float]], float]:
    centroids = [list(c) for c in (seed or points[:k])]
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


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_cluster_scatter_instances", {})
    return all_instances.setdefault(instance_id, {"assignments": {}, "seen_views": set(), "seen_ks": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_cluster_scatter_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "manual":
        return len(state.get("assignments", {})) >= state.get("_n_points", 999)
    if mode == "scaling":
        return len(state.get("seen_views", set())) >= 2
    if mode == "kmeans":
        return True
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "manual")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "manual":
        _render_manual(instance_id, state, config)
    elif mode == "scaling":
        _render_scaling(instance_id, state, config)
    else:
        _render_kmeans(instance_id, state, config)


def _render_manual(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points: list[list[float]] = config.get("points", [])
    x_label, y_label = config.get("x_label", "x"), config.get("y_label", "y")
    group_names = config.get("group_names", ["Group A", "Group B", "Group C"])
    state["_n_points"] = len(points)

    current_group = st.radio("Current group to assign:", group_names, key=f"{instance_id}_group", horizontal=True)
    st.caption("Click a point's row below to assign it to the current group.")

    cols = st.columns(min(len(points), 5))
    for i, p in enumerate(points):
        with cols[i % len(cols)]:
            label = state["assignments"].get(i, "unassigned")
            if st.button(f"({p[0]}, {p[1]}) → {label}", key=f"{instance_id}_pt_{i}"):
                state["assignments"][i] = current_group
                st.rerun()

    fig = go.Figure()
    for gi, gname in enumerate(["unassigned"] + group_names):
        xs = [points[i][0] for i in range(len(points)) if state["assignments"].get(i, "unassigned") == gname]
        ys = [points[i][1] for i in range(len(points)) if state["assignments"].get(i, "unassigned") == gname]
        color = "#CCCCCC" if gname == "unassigned" else _COLORS[gi - 1]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", marker=dict(size=14, color=color), name=gname))
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=x_label, yaxis_title=y_label)
    st.plotly_chart(fig, width="stretch")

    if is_complete(instance_id):
        st.success(f"You've grouped all {len(points)} customers into {len(group_names)} groups your own way.")


def _render_scaling(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points: list[list[float]] = config.get("points", [])
    x_label, y_label = config.get("x_label", "x"), config.get("y_label", "y")

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x_lo, x_hi = min(xs), max(xs)
    y_lo, y_hi = min(ys), max(ys)
    scaled = [[(p[0] - x_lo) / (x_hi - x_lo) if x_hi != x_lo else 0.0, (p[1] - y_lo) / (y_hi - y_lo) if y_hi != y_lo else 0.0] for p in points]

    view = st.radio("View:", ["Raw", "Scaled (0-1)"], key=f"{instance_id}_view", horizontal=True)
    state["seen_views"].add(view)
    shown = points if view == "Raw" else scaled

    fig = go.Figure(go.Scatter(x=[p[0] for p in shown], y=[p[1] for p in shown], mode="markers", marker=dict(size=12, color="#4C9AFF")))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=x_label, yaxis_title=y_label)
    st.plotly_chart(fig, width="stretch")

    if len(points) >= 2:
        d_raw = _dist(points[0], points[1])
        d_scaled = _dist(scaled[0], scaled[1])
        st.caption(f"Distance between the first two points - raw: {d_raw:.2f} · scaled: {d_scaled:.3f}")

    if is_complete(instance_id):
        st.success("You've compared the raw and scaled geometry of the same data.")


def _render_kmeans(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    points: list[list[float]] = config.get("points", [])
    k = config.get("k", 2)
    seed = config.get("seed_centroids")
    x_label, y_label = config.get("x_label", "x"), config.get("y_label", "y")

    assignments, centroids, wcss = _kmeans(points, k, seed)
    state["seen_ks"].add(k)

    fig = go.Figure()
    for c in range(k):
        xs = [p[0] for p, a in zip(points, assignments) if a == c]
        ys = [p[1] for p, a in zip(points, assignments) if a == c]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", marker=dict(size=12, color=_COLORS[c % len(_COLORS)]), name=f"Cluster {c+1}"))
    for c, centroid in enumerate(centroids):
        fig.add_trace(go.Scatter(x=[centroid[0]], y=[centroid[1]], mode="markers", marker=dict(size=20, symbol="x", color=_COLORS[c % len(_COLORS)], line=dict(width=3, color="black")), showlegend=False))
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=x_label, yaxis_title=y_label)
    st.plotly_chart(fig, width="stretch")
    st.metric(f"WCSS (K={k})", f"{wcss:.2f}")
    if config.get("note"):
        st.caption(config["note"])

    state["last_wcss"] = wcss
    state["last_assignments"] = assignments
