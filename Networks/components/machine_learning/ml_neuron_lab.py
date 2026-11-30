"""Arc 12's single-neuron lab (MLX-12.1) - the FreshCheck story's very
first mathematical unit. Every value (weighted sum, contribution,
decision boundary) is computed live from real arithmetic, never
pre-rendered.

Modes via config["mode"]:
    "weighted_sum"  - fixed x1/x2/w1/w2/b, shows the complete
                      substitution -> arithmetic -> result chain.
    "contribution"  - live panel: sliders for x1,x2,w1,w2,b; shows each
                      feature's contribution (w*x) and the resulting z,
                      updating on every change.
    "boundary"      - w1/w2/b sliders draw the real line w1*x1+w2*x2+b=0
                      over a real labeled 2D dataset (ripe/not ripe).
    "diagram"       - static input->contribution->sum->activation->output
                      neuron diagram, values filled in from config.
    "xor"           - a fixed XOR-style 2D dataset; the learner tries a
                      linear boundary (w1,w2,b sliders) and can never
                      separate it perfectly - a real, visible failure.

Config:
    instance_id: str
    mode: one of the above

    # "weighted_sum"
    x1,x2,w1,w2,b: float

    # "contribution" / "boundary" / "xor"
    x1_range/x2_range: [min,max] (contribution only, default [0,10])
    points: [{"x":[x1,x2],"label":0/1,"name":str}, ...]  (boundary/xor)
    x_label/y_label: str

    # "diagram"
    x1,x2,w1,w2,b: float
    activation: "sigmoid" | "relu" | "none" (default "sigmoid")
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go
import streamlit as st


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_neuron_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_neuron_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "weighted_sum":
        return bool(state.get("checked")) and state.get("correct", False)
    if mode in ("contribution", "boundary", "xor"):
        return len(state.get("seen", set())) >= 3
    if mode == "diagram":
        return bool(state.get("viewed"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "weighted_sum")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "weighted_sum":
        _render_weighted_sum(instance_id, state, config)
    elif mode == "contribution":
        _render_contribution(instance_id, state, config)
    elif mode == "boundary":
        _render_boundary(instance_id, state, config)
    elif mode == "diagram":
        _render_diagram(instance_id, state, config)
    elif mode == "xor":
        _render_boundary(instance_id, state, config, xor=True)
    else:
        st.error(f"Unknown ml_neuron_lab mode: '{mode}'")


def _render_weighted_sum(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1, x2 = config.get("x1", 8), config.get("x2", 3)
    w1, w2, b = config.get("w1", 0.7), config.get("w2", -0.8), config.get("b", 1)

    st.markdown(f"**z = w1·x1 + w2·x2 + b = {w1}({x1}) + ({w2})({x2}) + {b}**")
    t1, t2 = w1 * x1, w2 * x2
    st.markdown(f"= {t1:.2f} + ({t2:.2f}) + {b}")
    z_true = t1 + t2 + b
    st.markdown(f"= {t1 + t2:.2f} + {b} = **{z_true:.2f}**")

    answer = st.number_input("z =", value=0.0, step=0.1, key=f"{instance_id}_ans")
    if st.button("Check", key=f"{instance_id}_check"):
        state["checked"] = True
        state["correct"] = abs(answer - z_true) < 0.01
        st.rerun()
    if state.get("checked"):
        if state["correct"]:
            st.success(f"Correct - z = {z_true:.2f}.")
        else:
            st.error(f"Not quite - z = {z_true:.2f}. Recheck the substitution above.")

    if is_complete(instance_id):
        st.success("You've computed a real weighted sum by hand.")


def _render_contribution(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1r = config.get("x1_range", [0, 10])
    x2r = config.get("x2_range", [0, 10])

    c1, c2 = st.columns(2)
    with c1:
        x1 = st.slider("sweetness (x1)", float(x1r[0]), float(x1r[1]), 8.0, key=f"{instance_id}_x1")
        w1 = st.slider("w1", -2.0, 2.0, 0.7, step=0.1, key=f"{instance_id}_w1")
    with c2:
        x2 = st.slider("firmness (x2)", float(x2r[0]), float(x2r[1]), 3.0, key=f"{instance_id}_x2")
        w2 = st.slider("w2", -2.0, 2.0, -0.8, step=0.1, key=f"{instance_id}_w2")
    b = st.slider("bias (b)", -5.0, 5.0, 1.0, step=0.1, key=f"{instance_id}_b")

    t1, t2 = w1 * x1, w2 * x2
    z = t1 + t2 + b
    state["seen"].add(round(z, 1))

    st.table([
        {"input": "x1 (sweetness)", "value": x1, "weight": w1, "contribution (w·x)": round(t1, 3)},
        {"input": "x2 (firmness)", "value": x2, "weight": w2, "contribution (w·x)": round(t2, 3)},
    ])
    st.markdown(f"**sum + bias = {t1:.3f} + {t2:.3f} + {b:.2f} = z = {z:.3f}**")

    if is_complete(instance_id):
        st.success("You've watched z respond live to inputs, weights, and bias.")


def _boundary_figure(points: list[dict], w1: float, w2: float, b: float, x_label: str, y_label: str) -> go.Figure:
    fig = go.Figure()
    xs0 = [p["x"][0] for p in points if p["label"] == 0]
    ys0 = [p["x"][1] for p in points if p["label"] == 0]
    xs1 = [p["x"][0] for p in points if p["label"] == 1]
    ys1 = [p["x"][1] for p in points if p["label"] == 1]
    fig.add_trace(go.Scatter(x=xs0, y=ys0, mode="markers", marker=dict(size=11, color="#E74C3C"), name="not ripe"))
    fig.add_trace(go.Scatter(x=xs1, y=ys1, mode="markers", marker=dict(size=11, color="#27AE60"), name="ripe"))

    all_x = [p["x"][0] for p in points]
    x_min, x_max = min(all_x) - 1, max(all_x) + 1
    if abs(w2) > 1e-6:
        xs_line = [x_min, x_max]
        ys_line = [-(w1 * xv + b) / w2 for xv in xs_line]
        fig.add_trace(go.Scatter(x=xs_line, y=ys_line, mode="lines", line=dict(color="#4C9AFF", width=3), name="boundary (z=0)"))
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=x_label, yaxis_title=y_label)
    return fig


def _render_boundary(instance_id: str, state: dict[str, Any], config: dict[str, Any], xor: bool = False) -> None:
    points = config.get("points", [])
    x_label, y_label = config.get("x_label", "sweetness"), config.get("y_label", "firmness")

    c1, c2, c3 = st.columns(3)
    w1 = c1.slider("w1", -2.0, 2.0, 0.5, step=0.1, key=f"{instance_id}_w1")
    w2 = c2.slider("w2", -2.0, 2.0, 0.5, step=0.1, key=f"{instance_id}_w2")
    b = c3.slider("b", -10.0, 10.0, 0.0, step=0.5, key=f"{instance_id}_b")
    state["seen"].add((w1, w2, b))

    st.plotly_chart(_boundary_figure(points, w1, w2, b, x_label, y_label), width="stretch")

    correct = 0
    for p in points:
        z = w1 * p["x"][0] + w2 * p["x"][1] + b
        pred = 1 if z >= 0 else 0
        correct += int(pred == p["label"])
    st.metric("Correctly classified", f"{correct} / {len(points)}")

    if xor and correct == len(points):
        st.warning("Unexpected - re-check the data; this dataset is designed so no single line achieves this.")
    elif xor:
        st.caption("Try other slider combinations - no straight line perfectly separates this pattern.")

    if is_complete(instance_id):
        st.success("You've explored how w1, w2, and b move the decision boundary.")


def _render_diagram(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x1, x2 = config.get("x1", 8), config.get("x2", 3)
    w1, w2, b = config.get("w1", 0.7), config.get("w2", -0.8), config.get("b", 1)
    activation = config.get("activation", "sigmoid")

    t1, t2 = w1 * x1, w2 * x2
    z = t1 + t2 + b
    if activation == "sigmoid":
        out = _sigmoid(z)
    elif activation == "relu":
        out = max(0.0, z)
    else:
        out = z

    fig = go.Figure()
    labels = [f"x1={x1}", f"x2={x2}", f"w1·x1={t1:.2f}", f"w2·x2={t2:.2f}", f"z={z:.2f}", f"output={out:.3f}"]
    xs = [0, 0, 1, 1, 2, 3]
    ys = [1, -1, 1, -1, 0, 0]
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers+text", text=labels, textposition="top center", marker=dict(size=14, color="#4C9AFF")))
    for (x0, y0, x1_, y1_) in [(0, 1, 1, 1), (0, -1, 1, -1), (1, 1, 2, 0), (1, -1, 2, 0), (2, 0, 3, 0)]:
        fig.add_trace(go.Scatter(x=[x0, x1_], y=[y0, y1_], mode="lines", line=dict(color="#B0BEC5"), showlegend=False))
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), showlegend=False, xaxis=dict(visible=False), yaxis=dict(visible=False))
    st.plotly_chart(fig, width="stretch")
    state["viewed"] = True
    if is_complete(instance_id):
        st.success("You've traced values flowing through one neuron, from input to output.")
