"""Arc 6's Euclidean-distance visualizer, reused across MLX-6.2.

Modes via config["mode"]:
    "drag"     - two draggable points (via number_input sliders standing
                 in for drag), showing the coordinate differences, a
                 right triangle, and the live distance - the "can you
                 make the distance exactly 5 / less than 2" challenges.
    "nearest"  - one reference point + several candidates; the learner
                 predicts the nearest one before distances are revealed.
    "practice" - independent worked/guided/independent distance
                 problems, one at a time, each with full substitution.

Config:
    instance_id: str
    mode: "drag" | "nearest" | "practice"

    # "drag"
    point_a / point_b: [x, y] (initial position)
    target: float (optional) - a distance the learner is challenged to hit

    # "nearest"
    reference: [x, y]
    candidates: [{"label": str, "point": [x, y]}, ...]

    # "practice"
    problems: [{"a": [x,y], "b": [x,y], "label": str}, ...]
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go
import streamlit as st


def _dist(a: list[float], b: list[float]) -> float:
    return math.sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2)


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_distance_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_distance_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "drag":
        return len(state.get("tries", set())) >= 3
    if mode == "nearest":
        return bool(state.get("checked")) and state.get("correct", False)
    if mode == "practice":
        return state.get("solved", 0) >= state.get("_total", 999)
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "drag")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "drag":
        _render_drag(instance_id, state, config)
    elif mode == "nearest":
        _render_nearest(instance_id, state, config)
    else:
        _render_practice(instance_id, state, config)


def _plot_two_points(a: list[float], b: list[float]) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[a[0], b[0]], y=[a[1], b[1]], mode="markers+text",
                              text=["A", "B"], textposition="top center",
                              marker=dict(size=16, color=["#4C9AFF", "#E74C3C"])))
    # right triangle: horizontal then vertical leg
    fig.add_trace(go.Scatter(x=[a[0], b[0], b[0], a[0]], y=[a[1], a[1], b[1], a[1]],
                              mode="lines", line=dict(color="#95A5A6", dash="dot"), showlegend=False))
    fig.add_trace(go.Scatter(x=[a[0], b[0]], y=[a[1], b[1]], mode="lines",
                              line=dict(color="#2ECC71", width=2), showlegend=False))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10))
    return fig


def _render_drag(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    a0 = config.get("point_a", [2, 3])
    b0 = config.get("point_b", [6, 6])
    target = config.get("target")
    state.setdefault("tries", set())

    cols = st.columns(4)
    ax = cols[0].slider("A.x", 0, 10, int(a0[0]), key=f"{instance_id}_ax")
    ay = cols[1].slider("A.y", 0, 10, int(a0[1]), key=f"{instance_id}_ay")
    bx = cols[2].slider("B.x", 0, 10, int(b0[0]), key=f"{instance_id}_bx")
    by = cols[3].slider("B.y", 0, 10, int(b0[1]), key=f"{instance_id}_by")
    a, b = [ax, ay], [bx, by]
    d = _dist(a, b)
    state["tries"].add((ax, ay, bx, by))

    st.plotly_chart(_plot_two_points(a, b), width="stretch")
    st.metric("Distance", f"{d:.2f}")
    st.caption(f"x difference = |{bx} − {ax}| = {abs(bx-ax)} · y difference = |{by} − {ay}| = {abs(by-ay)}")

    if target is not None:
        if abs(d - target) < 0.15:
            st.success(f"Distance ≈ {target} - nice!")
        else:
            st.caption(f"Try to make the distance exactly {target}.")

    if is_complete(instance_id):
        st.success("You've moved the points through several configurations and watched the distance respond.")


def _render_nearest(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    reference = config.get("reference", [5, 5])
    candidates = config.get("candidates", [])

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[reference[0]], y=[reference[1]], mode="markers+text", text=["Reference"], textposition="top center", marker=dict(size=18, color="#2ECC71")))
    for c in candidates:
        fig.add_trace(go.Scatter(x=[c["point"][0]], y=[c["point"][1]], mode="markers+text", text=[c["label"]], textposition="top center", marker=dict(size=14, color="#4C9AFF")))
    fig.update_layout(height=340, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig, width="stretch")

    guess = st.radio("Which candidate is nearest to the reference point?", [c["label"] for c in candidates], key=f"{instance_id}_guess", index=None)
    if st.button("Check", key=f"{instance_id}_check", disabled=guess is None):
        distances = {c["label"]: _dist(reference, c["point"]) for c in candidates}
        actual_nearest = min(distances, key=distances.get)
        state["checked"] = True
        state["correct"] = guess == actual_nearest
        state["distances"] = distances
        state["actual_nearest"] = actual_nearest
        st.rerun()

    if state.get("checked"):
        for label, d in state["distances"].items():
            st.markdown(f"- **{label}**: distance = {d:.2f}")
        if state["correct"]:
            st.success(f"Correct - {state['actual_nearest']} is nearest.")
        else:
            st.error(f"Not quite - {state['actual_nearest']} is actually nearest, once you calculate every distance.")


def _render_practice(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    problems = config.get("problems", [])
    state["_total"] = len(problems)
    state.setdefault("solved", 0)
    state.setdefault("results", {})

    for i, prob in enumerate(problems):
        a, b = prob["a"], prob["b"]
        expected = _dist(a, b)
        with st.container(border=True):
            st.markdown(f"**{prob.get('label', f'Problem {i+1}')}**: A = {tuple(a)}, B = {tuple(b)}")
            answer = st.number_input("Distance (as a decimal):", value=0.0, step=0.01, key=f"{instance_id}_{i}", format="%.2f")
            if st.button("Check", key=f"{instance_id}_{i}_check"):
                correct = abs(answer - expected) < 0.05
                already = state["results"].get(i, {}).get("correct")
                state["results"][i] = {"correct": correct, "expected": expected}
                if correct and not already:
                    state["solved"] += 1
                st.rerun()
            res = state["results"].get(i)
            if res:
                dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
                if res["correct"]:
                    st.success(f"Correct - √({dx}² + {dy}²) = √({dx**2} + {dy**2}) = √{dx**2+dy**2} = {expected:.2f}")
                else:
                    st.error(f"Not quite - √({dx}² + {dy}²) = √({dx**2} + {dy**2}) = √{dx**2+dy**2} = {expected:.2f}")

    if is_complete(instance_id):
        st.success(f"All {len(problems)} distance problems solved.")
