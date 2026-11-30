"""Arc 5 feature-space + decision-boundary visualizer. Reused across
MLX-5.1 (a simple 1-feature "you predict" threshold) and MLX-5.2 (the
primary decision-boundary experience: plain feature space, draggable
linear boundary, one-feature vs two-feature view, three datasets of
increasing difficulty, and an unfamiliar transfer dataset).

Config:
    instance_id: str
    datasets: {
        key: {
            "label": str,               # shown in the dataset picker
            "x": [float, ...],
            "y": [float, ...],          # omit/all-zero for 1-feature mode
            "classes": [0/1, ...],      # true label per point
            "note": str (optional),     # shown under the chart
        }, ...
    }
    default_dataset: str                # key into datasets
    class_names: [neg_name, pos_name]   # default ["Class 0", "Class 1"]
    x_label / y_label: str
    boundary_type: "vertical" | "linear"  (default "linear")
        "vertical" - single slider (a threshold on x); predicted class 1
            iff x >= threshold. Used for genuinely 1-feature scenarios.
        "linear"   - two sliders (slope m, intercept b); predicted class
            1 iff y >= m*x + b.
    show_boundary: bool (default True) - False renders the scatter alone,
        with no sliders (used for the "inspect first" stage before the
        boundary concept is introduced).
    show_dataset_picker: bool (default False) - show a selector across
        multiple `datasets` entries (used for the three-datasets stage).
    min_tries: int (default 3) - distinct boundary settings required
        before completion.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_boundary_lab_instances", {})
    return all_instances.setdefault(instance_id, {"tries": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_boundary_lab_instances", {}).get(instance_id, {})
    if not state.get("_show_boundary", True):
        return state.get("inspected", False)
    return len(state.get("tries", set())) >= state.get("_min_tries", 3)


def _classify(x: list[float], y: list[float], boundary_type: str, m: float, b: float, threshold: float) -> list[int]:
    if boundary_type == "vertical":
        return [1 if xi >= threshold else 0 for xi in x]
    return [1 if yi >= m * xi + b else 0 for xi, yi in zip(x, y)]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    datasets: dict[str, dict[str, Any]] = config.get("datasets", {})
    default_dataset = config.get("default_dataset", next(iter(datasets), None))
    class_names = config.get("class_names", ["Class 0", "Class 1"])
    x_label = config.get("x_label", "feature x")
    y_label = config.get("y_label", "feature y")
    boundary_type = config.get("boundary_type", "linear")
    show_boundary = config.get("show_boundary", True)
    show_picker = config.get("show_dataset_picker", False)
    min_tries = config.get("min_tries", 3)
    state = _state(instance_id)
    state["_show_boundary"] = show_boundary
    state["_min_tries"] = min_tries

    if not datasets:
        st.warning("No dataset configured.")
        return

    if show_picker and len(datasets) > 1:
        key = st.radio(
            "Dataset:", list(datasets.keys()), format_func=lambda k: datasets[k]["label"],
            key=f"{instance_id}_dataset", horizontal=True,
        )
    else:
        key = default_dataset
    dataset = datasets[key]
    x, y, classes = dataset["x"], dataset.get("y", [0.0] * len(dataset["x"])), dataset["classes"]

    if show_boundary:
        if boundary_type == "vertical":
            lo, hi = min(x), max(x)
            threshold = st.slider(f"Threshold on {x_label}", float(lo), float(hi), float((lo + hi) / 2), key=f"{instance_id}_{key}_t")
            m, b = 0.0, 0.0
            state["tries"].add(round(threshold, 2))
        else:
            m = st.slider("Boundary slope (m)", -5.0, 5.0, 0.0, step=0.25, key=f"{instance_id}_{key}_m")
            y_lo, y_hi = (min(y), max(y)) if y else (0.0, 1.0)
            b = st.slider("Boundary intercept (b)", float(y_lo - (y_hi - y_lo)), float(y_hi + (y_hi - y_lo)), float((y_lo + y_hi) / 2), key=f"{instance_id}_{key}_b")
            threshold = 0.0
            state["tries"].add((round(m, 2), round(b, 2)))
        predicted = _classify(x, y, boundary_type, m, b, threshold)
    else:
        predicted = list(classes)
        state["inspected"] = True

    fig = go.Figure()
    for cls, name, color in [(0, class_names[0], "#4C9AFF"), (1, class_names[1], "#E74C3C")]:
        xs = [xi for xi, ci in zip(x, classes) if ci == cls]
        ys = [yi for yi, ci in zip(y, classes) if ci == cls]
        symbols = [
            "circle" if ci == pi else "x"
            for ci, pi, cc in zip(classes, predicted, classes) if cc == cls
        ]
        fig.add_trace(go.Scatter(
            x=xs, y=ys, mode="markers", name=name,
            marker=dict(size=13, color=color, symbol=symbols, line=dict(width=1, color="black")),
        ))
    if show_boundary:
        if boundary_type == "vertical":
            fig.add_vline(x=threshold, line=dict(color="#2ECC71", width=3, dash="dash"))
        else:
            x_lo, x_hi = min(x), max(x)
            fig.add_trace(go.Scatter(
                x=[x_lo, x_hi], y=[m * x_lo + b, m * x_hi + b], mode="lines",
                line=dict(color="#2ECC71", width=3, dash="dash"), name="boundary",
            ))
    fig.update_layout(
        height=380, margin=dict(l=10, r=10, t=10, b=10),
        xaxis_title=x_label, yaxis_title=(y_label if any(v != 0 for v in y) else ""),
    )
    st.plotly_chart(fig, width="stretch")
    if dataset.get("note"):
        st.caption(dataset["note"])

    if show_boundary:
        correct = sum(1 for c, p in zip(classes, predicted) if c == p)
        total = len(classes)
        cols = st.columns(3)
        cols[0].metric("Correctly classified", f"{correct} / {total}")
        cols[1].metric("Misclassified", f"{total - correct} / {total}")
        cols[2].metric("Accuracy", f"{correct / total:.0%}" if total else "-")
        st.caption("○ = correctly classified · ✕ = misclassified, given the current boundary.")

    if is_complete(instance_id):
        st.success("You've explored this boundary from multiple settings.")
