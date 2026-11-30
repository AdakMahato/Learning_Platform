"""Arc 9's tree-complexity explorer (MLX-9.4) - real DecisionTreeClassifier
fits at a learner-chosen complexity setting, on a fixed, genuinely noisy
dataset, so the train/validation gap shown is real, not scripted.

Modes via config["mode"]:
    "depth"      - a max_depth slider; live train/test accuracy plus the
                   resulting number of leaves.
    "leaf_size"  - compares two min_samples_leaf values side by side.

Config:
    instance_id: str
    mode: "depth" | "leaf_size"
    X_train / y_train / X_test / y_test: real fixed arrays
    depth_range: [lo, hi]  ("depth" mode, default [1, 10])
    leaf_values: [int, int]  ("leaf_size" mode, default [1, 5])
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from sklearn.tree import DecisionTreeClassifier


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_tree_complexity_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen_depths": set(), "seen_leaf": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_tree_complexity_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "depth":
        return len(state.get("seen_depths", set())) >= 3
    if mode == "leaf_size":
        return bool(state.get("seen_leaf"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "depth")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "depth":
        _render_depth(instance_id, state, config)
    elif mode == "leaf_size":
        _render_leaf_size(instance_id, state, config)
    else:
        st.error(f"Unknown ml_tree_complexity_lab mode: '{mode}'")


def _render_depth(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
    X_test, y_test = np.array(config["X_test"]), np.array(config["y_test"])
    lo, hi = config.get("depth_range", [1, 10])

    depth = st.slider("max_depth", lo, hi, lo, key=f"{instance_id}_depth")
    state["seen_depths"].add(depth)

    model = DecisionTreeClassifier(max_depth=depth, random_state=42)
    model.fit(X_train, y_train)
    train_acc = model.score(X_train, y_train)
    test_acc = model.score(X_test, y_test)

    c1, c2, c3 = st.columns(3)
    c1.metric("Train accuracy", f"{train_acc:.3f}")
    c2.metric("Test accuracy", f"{test_acc:.3f}")
    c3.metric("Leaves", model.get_n_leaves())

    # Build a running curve across every depth visited so far this session.
    curve_key = f"{instance_id}_curve"
    curve = st.session_state.setdefault(curve_key, {})
    curve[depth] = (train_acc, test_acc)
    depths_sorted = sorted(curve)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=depths_sorted, y=[curve[d][0] for d in depths_sorted], mode="lines+markers", name="Train accuracy", line=dict(color="#4C9AFF")))
    fig.add_trace(go.Scatter(x=depths_sorted, y=[curve[d][1] for d in depths_sorted], mode="lines+markers", name="Test accuracy", line=dict(color="#E74C3C")))
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="max_depth", yaxis_title="Accuracy")
    st.plotly_chart(fig, width="stretch")
    st.caption("Try several depth values - the curve fills in as you go.")

    if is_complete(instance_id):
        st.success("You've compared training and test accuracy across multiple depths.")


def _render_leaf_size(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
    X_test, y_test = np.array(config["X_test"]), np.array(config["y_test"])
    v1, v2 = config.get("leaf_values", [1, 5])

    cols = st.columns(2)
    for col, msl in zip(cols, (v1, v2)):
        with col:
            model = DecisionTreeClassifier(min_samples_leaf=msl, random_state=42)
            model.fit(X_train, y_train)
            st.markdown(f"**min_samples_leaf={msl}**")
            st.metric("Leaves", model.get_n_leaves())
            st.metric("Train accuracy", f"{model.score(X_train, y_train):.3f}")
            st.metric("Test accuracy", f"{model.score(X_test, y_test):.3f}")

    state["seen_leaf"] = True
    if is_complete(instance_id):
        st.success("You've compared two min_samples_leaf settings on real, identical data.")
