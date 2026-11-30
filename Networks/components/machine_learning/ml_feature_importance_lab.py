"""Arc 9's interpretability component (MLX-9.6) - real
feature_importances_ from a fitted tree/forest, and a real permutation-
importance experiment (shuffle one column, measure the actual score
drop) - never fabricated numbers.

Modes via config["mode"]:
    "importance"   - bar chart of tree.feature_importances_ vs.
                     forest.feature_importances_ on the same data.
    "permutation"  - shuffles one real feature column in the validation
                     data, refits nothing (the model stays fixed),
                     re-scores, and reports the real drop.

Config:
    instance_id: str
    mode: "importance" | "permutation"
    task: "classification" | "regression" (default "classification")
    feature_names: [str, ...]
    X_train / y_train / X_val / y_val: real fixed arrays
    max_depth: int (default 4)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_feature_importance_lab_instances", {})
    return all_instances.setdefault(instance_id, {"tried": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_feature_importance_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "importance":
        return bool(state.get("viewed"))
    if mode == "permutation":
        return len(state.get("tried", set())) >= 1
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "importance")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "importance":
        _render_importance(instance_id, state, config)
    elif mode == "permutation":
        _render_permutation(instance_id, state, config)
    else:
        st.error(f"Unknown ml_feature_importance_lab mode: '{mode}'")


def _fit(config: dict[str, Any], forest: bool):
    task = config.get("task", "classification")
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
    max_depth = config.get("max_depth", 4)
    if forest:
        cls = RandomForestClassifier if task == "classification" else RandomForestRegressor
        model = cls(n_estimators=200, max_depth=max_depth, random_state=42)
    else:
        cls = DecisionTreeClassifier if task == "classification" else DecisionTreeRegressor
        model = cls(max_depth=max_depth, random_state=42)
    model.fit(X_train, y_train)
    return model


def _render_importance(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    feature_names = config.get("feature_names", [])
    tree = _fit(config, forest=False)
    forest = _fit(config, forest=True)

    st.code("tree.feature_importances_\nforest.feature_importances_", language="python")

    fig = go.Figure()
    fig.add_trace(go.Bar(y=feature_names, x=tree.feature_importances_, orientation="h", name="Single tree", marker_color="#4C9AFF"))
    fig.add_trace(go.Bar(y=feature_names, x=forest.feature_importances_, orientation="h", name="Forest", marker_color="#E74C3C"))
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), barmode="group", xaxis_title="Importance")
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "These values summarize how much each feature contributed to reducing impurity across the fitted "
        "model's splits. They describe the MODEL's behavior, not a causal claim about the real world."
    )
    state["viewed"] = True

    if is_complete(instance_id):
        st.success("You've compared tree and forest feature importances on the same data.")


def _render_permutation(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    feature_names = config.get("feature_names", [])
    task = config.get("task", "classification")
    X_val, y_val = np.array(config["X_val"]), np.array(config["y_val"])
    model = _fit(config, forest=True)

    baseline_score = model.score(X_val, y_val)
    st.metric("Baseline validation " + ("accuracy" if task == "classification" else "R²"), f"{baseline_score:.3f}")

    feature = st.selectbox("Shuffle which feature?", feature_names, key=f"{instance_id}_feat")
    idx = feature_names.index(feature)

    if st.button("Shuffle and re-score", key=f"{instance_id}_run"):
        rng = np.random.RandomState(42)
        X_shuffled = X_val.copy()
        rng.shuffle(X_shuffled[:, idx])
        shuffled_score = model.score(X_shuffled, y_val)
        state["tried"].add(feature)
        state["last_feature"] = feature
        state["last_baseline"] = baseline_score
        state["last_shuffled"] = shuffled_score
        st.rerun()

    if state.get("last_feature") == feature:
        drop = state["last_baseline"] - state["last_shuffled"]
        st.markdown(f"After shuffling **{feature}**: score = {state['last_shuffled']:.3f}")
        st.markdown(f"**Drop = {state['last_baseline']:.3f} - {state['last_shuffled']:.3f} = {drop:.3f}**")
        if drop > 0.05:
            st.warning(f"A real, meaningful drop - the model genuinely relies on {feature} to perform well.")
        else:
            st.info(f"Barely any drop - the model doesn't rely much on {feature}, even if its feature_importances_ value wasn't zero.")

    if is_complete(instance_id):
        st.success("You've run a real permutation-importance check by actually shuffling a feature and re-scoring.")
