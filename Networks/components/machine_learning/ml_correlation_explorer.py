"""Correlation-coefficient explorer, closing the curriculum-audit gap
that "association" language (used since Arc 2) was never backed by a
quantitative measure. Reused across MLX-2.4's three sub-flows rather
than building three separate components.

Modes via config["mode"]:
    "gallery"  - switch between several fixed datasets (strong/moderate/
                 none/negative), each showing a real computed Pearson r
                 next to its scatter plot.
    "outlier"  - one dataset, toggle a single extra point on/off, watch
                 r change - demonstrates correlation's outlier sensitivity.
    "transfer" - the learner predicts direction/strength BEFORE reveal,
                 for each of several unfamiliar datasets.

Config:
    instance_id: str
    mode: "gallery" | "outlier" | "transfer"

    # "gallery" / "transfer"
    datasets: [{"label": str, "x": [...], "y": [...]}, ...]

    # "outlier"
    x: [...], y: [...]              (the base points, no outlier)
    outlier_point: [x, y]
    x_label / y_label: str
"""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go
import streamlit as st

_DIRECTIONS = ["Positive", "Negative", "No clear linear relationship"]
_STRENGTHS = ["Strong (|r| roughly 0.7-1.0)", "Moderate (|r| roughly 0.3-0.7)", "Weak/none (|r| roughly 0-0.3)"]


def _pearson_r(x: list[float], y: list[float]) -> float:
    n = len(x)
    x_bar = sum(x) / n
    y_bar = sum(y) / n
    numerator = sum((xi - x_bar) * (yi - y_bar) for xi, yi in zip(x, y))
    denom = math.sqrt(sum((xi - x_bar) ** 2 for xi in x) * sum((yi - y_bar) ** 2 for yi in y))
    return numerator / denom if denom else 0.0


def _scatter(x: list[float], y: list[float], x_label: str, y_label: str, extra: tuple[float, float] | None = None) -> go.Figure:
    fig = go.Figure(go.Scatter(x=x, y=y, mode="markers", marker=dict(size=11, color="#4C9AFF"), name="points"))
    if extra is not None:
        fig.add_trace(go.Scatter(x=[extra[0]], y=[extra[1]], mode="markers", marker=dict(size=16, color="#E74C3C", symbol="x"), name="added point"))
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=x_label, yaxis_title=y_label, showlegend=extra is not None)
    return fig


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_correlation_explorer_instances", {})
    return all_instances.setdefault(instance_id, {"seen": set(), "outlier_states_seen": set(), "answered": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_correlation_explorer_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "gallery":
        return len(state.get("seen", set())) >= state.get("_n_datasets", 999)
    if mode == "outlier":
        return len(state.get("outlier_states_seen", set())) >= 2
    if mode == "transfer":
        return len(state.get("answered", set())) >= state.get("_n_datasets", 999)
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "gallery")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "gallery":
        _render_gallery(instance_id, state, config)
    elif mode == "outlier":
        _render_outlier(instance_id, state, config)
    elif mode == "transfer":
        _render_transfer(instance_id, state, config)
    else:
        st.error(f"Unknown ml_correlation_explorer mode: '{mode}'")


def _render_gallery(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    datasets: list[dict[str, Any]] = config.get("datasets", [])
    state["_n_datasets"] = len(datasets)
    labels = [d["label"] for d in datasets]

    chosen_label = st.radio("Dataset:", labels, key=f"{instance_id}_pick", horizontal=False)
    ds = datasets[labels.index(chosen_label)]
    state["seen"].add(chosen_label)

    r = _pearson_r(ds["x"], ds["y"])
    st.plotly_chart(_scatter(ds["x"], ds["y"], ds.get("x_label", "x"), ds.get("y_label", "y")), width="stretch")
    st.metric("Pearson r", f"{r:.2f}")

    if is_complete(instance_id):
        st.success(f"You've inspected all {len(datasets)} datasets and their computed r values.")


def _render_outlier(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    x: list[float] = list(config.get("x", []))
    y: list[float] = list(config.get("y", []))
    outlier = config.get("outlier_point", [0, 0])
    x_label, y_label = config.get("x_label", "x"), config.get("y_label", "y")

    include = st.checkbox("Include the extra point", key=f"{instance_id}_toggle")
    state["outlier_states_seen"].add(include)

    if include:
        full_x, full_y = x + [outlier[0]], y + [outlier[1]]
        fig = _scatter(x, y, x_label, y_label, extra=(outlier[0], outlier[1]))
    else:
        full_x, full_y = x, y
        fig = _scatter(x, y, x_label, y_label)

    st.plotly_chart(fig, width="stretch")
    r = _pearson_r(full_x, full_y)
    st.metric("Pearson r", f"{r:.2f}")

    if len(state["outlier_states_seen"]) >= 2:
        r_without = _pearson_r(x, y)
        r_with = _pearson_r(x + [outlier[0]], y + [outlier[1]])
        st.caption(f"Without the extra point: r = {r_without:.2f}. With it: r = {r_with:.2f}.")

    if is_complete(instance_id):
        st.success("You've compared correlation with and without the extra point.")


def _render_transfer(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    datasets: list[dict[str, Any]] = config.get("datasets", [])
    state["_n_datasets"] = len(datasets)

    for i, ds in enumerate(datasets):
        key = f"{instance_id}_{i}"
        with st.container(border=True):
            st.markdown(f"**{ds['label']}**")
            st.plotly_chart(_scatter(ds["x"], ds["y"], ds.get("x_label", "x"), ds.get("y_label", "y")), width="stretch")
            direction = st.radio("Direction:", _DIRECTIONS, key=f"{key}_dir", horizontal=True)
            strength = st.radio("Strength:", _STRENGTHS, key=f"{key}_strength")
            if st.button("Reveal actual r", key=f"{key}_reveal"):
                state["answered"].add(i)
                st.rerun()
            if i in state["answered"]:
                r = _pearson_r(ds["x"], ds["y"])
                st.success(f"Actual r = {r:.2f}. Your guess: {direction}, {strength}.")

    if is_complete(instance_id):
        st.success(f"You've estimated and checked correlation on all {len(datasets)} unfamiliar datasets.")
