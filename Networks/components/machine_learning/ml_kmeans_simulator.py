"""Arc 6's central K-means simulator (MLX-6.3, reused in MLX-6.4/6.5/6.7).

A from-scratch Lloyd's-algorithm implementation (no sklearn needed here -
this component's entire point is to make every step of the algorithm
visible and controllable) that the learner drives one half-step at a
time: ASSIGN (each point picks its nearest current centroid) then
UPDATE (each centroid moves to the mean of its assigned points),
repeating until nothing changes.

Streamlit has no real animation loop, so "Play/Pause" from the spec is
implemented honestly as "Run to convergence" (jump straight to the
stable end state) rather than faking a frame-by-frame animation -
"Step" still lets the learner watch ASSIGN and UPDATE happen
one at a time.

Config:
    instance_id: str
    points: [[x, y], ...]
    k: int
    init_centroids: [[x, y], ...] - REQUIRED length == k. Either a fixed
        deterministic starting point (for a reproducible manual
        walkthrough) or a reasonable default the learner can still
        re-initialize away from via `allow_reinit`.
    allow_reinit: bool (default True) - show "Initialize with different
        starting centroids" controls (drag-style sliders) so the learner
        can compare initializations (MLX-6.3 stage 13).
    show_point_detail: bool (default True) - a dropdown to inspect one
        point's distance to every current centroid (MLX-6.3 stage 4).
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go
import streamlit as st

_COLORS = ["#4C9AFF", "#E74C3C", "#2ECC71", "#F5A623", "#9B59B6"]


def _dist(a: list[float], b: list[float]) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)


def _assign(points: list[list[float]], centroids: list[list[float]]) -> list[int]:
    return [min(range(len(centroids)), key=lambda c: _dist(p, centroids[c])) for p in points]


def _update(points: list[list[float]], assignments: list[int], k: int, fallback: list[list[float]]) -> list[list[float]]:
    new_centroids = []
    for c in range(k):
        members = [p for p, a in zip(points, assignments) if a == c]
        if members:
            mx = sum(p[0] for p in members) / len(members)
            my = sum(p[1] for p in members) / len(members)
            new_centroids.append([mx, my])
        else:
            new_centroids.append(fallback[c])
    return new_centroids


def _wcss(points: list[list[float]], assignments: list[int], centroids: list[list[float]]) -> float:
    return sum(_dist(p, centroids[a]) ** 2 for p, a in zip(points, assignments))


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_kmeans_simulator_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_kmeans_simulator_instances", {}).get(instance_id, {})
    return state.get("iterations", 0) >= 1


def _init_state(state: dict[str, Any], config: dict[str, Any]) -> None:
    state["centroids"] = [list(c) for c in config.get("init_centroids", [])]
    state["assignments"] = None
    state["iterations"] = 0
    state["phase"] = "assign"
    state["converged"] = False
    state["history"] = []


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    points: list[list[float]] = config.get("points", [])
    k = config.get("k", len(config.get("init_centroids", [])) or 2)
    allow_reinit = config.get("allow_reinit", True)
    show_point_detail = config.get("show_point_detail", True)
    axis_lo, axis_hi = config.get("axis_range", [0, 10])
    state = _state(instance_id)

    if "centroids" not in state:
        _init_state(state, config)

    if allow_reinit:
        with st.expander("Choose different starting centroids"):
            new_centroids = []
            cols = st.columns(k)
            for i in range(k):
                with cols[i]:
                    mid = (axis_lo + axis_hi) / 2
                    cx = st.slider(f"C{i+1}.x", float(axis_lo), float(axis_hi), float(state["centroids"][i][0]) if i < len(state["centroids"]) else mid, key=f"{instance_id}_cx_{i}")
                    cy = st.slider(f"C{i+1}.y", float(axis_lo), float(axis_hi), float(state["centroids"][i][1]) if i < len(state["centroids"]) else mid, key=f"{instance_id}_cy_{i}")
                    new_centroids.append([cx, cy])
            if st.button("Initialize with these centroids", key=f"{instance_id}_reinit"):
                state["centroids"] = new_centroids
                state["assignments"] = None
                state["iterations"] = 0
                state["phase"] = "assign"
                state["converged"] = False
                st.rerun()

    controls = st.columns(3)
    if controls[0].button("↺ Reset", key=f"{instance_id}_reset"):
        _init_state(state, config)
        st.rerun()

    step_label = "Step: Assign points →" if state["phase"] == "assign" else "Step: Update centroids →"
    if controls[1].button(step_label, key=f"{instance_id}_step", disabled=state.get("converged", False)):
        if state["phase"] == "assign":
            state["assignments"] = _assign(points, state["centroids"])
            state["phase"] = "update"
        else:
            new_centroids = _update(points, state["assignments"], k, state["centroids"])
            moved = any(_dist(a, b) > 1e-6 for a, b in zip(new_centroids, state["centroids"]))
            state["centroids"] = new_centroids
            state["iterations"] += 1
            state["phase"] = "assign"
            if not moved:
                state["converged"] = True
        st.rerun()

    if controls[2].button("▶ Run to convergence", key=f"{instance_id}_run", disabled=state.get("converged", False)):
        for _ in range(50):
            state["assignments"] = _assign(points, state["centroids"])
            new_centroids = _update(points, state["assignments"], k, state["centroids"])
            moved = any(_dist(a, b) > 1e-6 for a, b in zip(new_centroids, state["centroids"]))
            state["centroids"] = new_centroids
            state["iterations"] += 1
            if not moved:
                state["converged"] = True
                break
        state["phase"] = "assign"
        st.rerun()

    assignments = state["assignments"] or [0] * len(points)
    fig = go.Figure()
    for c in range(k):
        xs = [p[0] for p, a in zip(points, assignments) if a == c]
        ys = [p[1] for p, a in zip(points, assignments) if a == c]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers", marker=dict(size=12, color=_COLORS[c % len(_COLORS)]), name=f"Cluster {c+1}"))
    for c, centroid in enumerate(state["centroids"]):
        fig.add_trace(go.Scatter(x=[centroid[0]], y=[centroid[1]], mode="markers", marker=dict(size=22, color=_COLORS[c % len(_COLORS)], symbol="x", line=dict(width=3, color="black")), name=f"C{c+1}"))
    fig.update_layout(height=380, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig, width="stretch")

    cols = st.columns(4)
    cols[0].metric("Iteration", state["iterations"])
    cols[1].metric("Phase", "Converged" if state.get("converged") else state["phase"].title())
    if state["assignments"]:
        wcss = _wcss(points, state["assignments"], state["centroids"])
        cols[2].metric("WCSS", f"{wcss:.2f}")
        state["last_wcss"] = wcss
    cols[3].metric("K", k)

    if show_point_detail and state["assignments"] is None:
        idx = st.selectbox("Inspect one point's distance to each centroid:", list(range(len(points))), format_func=lambda i: f"Point {i+1} {tuple(points[i])}", key=f"{instance_id}_inspect")
        for c, centroid in enumerate(state["centroids"]):
            st.caption(f"Distance to C{c+1} {tuple(centroid)}: {_dist(points[idx], centroid):.2f}")

    if state.get("converged"):
        st.success(f"Converged after {state['iterations']} iteration(s) - assignments and centroids stopped changing.")
