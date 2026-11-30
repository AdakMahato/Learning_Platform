"""Arc 9's real Random Forest lab (MLX-9.5) - actual
RandomForestClassifier/Regressor fits, with interactive controls over
its real hyperparameters. Every number shown comes from an actual fit
on the config-supplied fixed data, never fabricated.

Modes via config["mode"]:
    "controls"  - n_estimators / max_depth / min_samples_leaf sliders,
                  live train/validation accuracy (or R²), so the learner
                  feels the "more trees isn't automatically better"
                  lesson directly rather than being told it.
    "proba"     - shows forest.predict_proba() on the test set next to
                  the single tree's predict_proba() from the same data,
                  for a direct before/after comparison.

Config:
    instance_id: str
    mode: "controls" | "proba"
    task: "classification" | "regression" (default "classification")
    feature_names: [str, ...]
    X_train / y_train / X_test / y_test: real fixed arrays
    class_names: [str, str]  (classification only)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import streamlit as st
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.tree import DecisionTreeClassifier


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_forest_fit_lab_instances", {})
    return all_instances.setdefault(instance_id, {"seen_configs": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_forest_fit_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "controls":
        return len(state.get("seen_configs", set())) >= 2
    if mode == "proba":
        return bool(state.get("viewed"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "controls")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "controls":
        _render_controls(instance_id, state, config)
    elif mode == "proba":
        _render_proba(instance_id, state, config)
    else:
        st.error(f"Unknown ml_forest_fit_lab mode: '{mode}'")


def _render_controls(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    task = config.get("task", "classification")
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
    X_test, y_test = np.array(config["X_test"]), np.array(config["y_test"])

    c1, c2, c3 = st.columns(3)
    n_estimators = c1.slider("n_estimators", 1, 300, 100, 10, key=f"{instance_id}_n")
    max_depth = c2.slider("max_depth", 1, 10, 4, key=f"{instance_id}_d")
    min_leaf = c3.slider("min_samples_leaf", 1, 10, 1, key=f"{instance_id}_l")

    state["seen_configs"].add((n_estimators, max_depth, min_leaf))

    code = (
        "from sklearn.ensemble import RandomForest" + ("Classifier" if task == "classification" else "Regressor") + "\n\n"
        f"forest = RandomForest{'Classifier' if task == 'classification' else 'Regressor'}(\n"
        f"    n_estimators={n_estimators},\n"
        f"    max_depth={max_depth},\n"
        f"    min_samples_leaf={min_leaf},\n"
        "    random_state=42\n"
        ")\nforest.fit(X_train, y_train)"
    )
    st.code(code, language="python")

    cls = RandomForestClassifier if task == "classification" else RandomForestRegressor
    forest = cls(n_estimators=n_estimators, max_depth=max_depth, min_samples_leaf=min_leaf, random_state=42)
    forest.fit(X_train, y_train)

    m1, m2, m3 = st.columns(3)
    label = "accuracy" if task == "classification" else "R²"
    m1.metric(f"Train {label}", f"{forest.score(X_train, y_train):.3f}")
    m2.metric(f"Test {label}", f"{forest.score(X_test, y_test):.3f}")
    m3.metric("Trees in forest", n_estimators)

    if is_complete(instance_id):
        st.success("You've tried multiple forest configurations and watched real train/test results respond.")


def _render_proba(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
    X_test = np.array(config["X_test"])
    class_names = config.get("class_names", ["Class 0", "Class 1"])

    tree = DecisionTreeClassifier(max_depth=4, random_state=42).fit(X_train, y_train)
    forest = RandomForestClassifier(n_estimators=200, max_depth=4, random_state=42).fit(X_train, y_train)

    tree_proba = tree.predict_proba(X_test)
    forest_proba = forest.predict_proba(X_test)

    st.markdown(f"##### `predict_proba()`, side by side ({class_names[1]} probability)")
    rows = [
        {"Row": i, "Single tree": round(tp[1], 3), "Forest (200 trees)": round(fp[1], 3)}
        for i, (tp, fp) in enumerate(zip(tree_proba, forest_proba))
    ]
    st.table(rows)
    st.caption(
        "The single tree can only ever output a handful of exact fractions (whatever proportions its leaves "
        "happen to contain). The forest averages 200 trees' outputs, producing a much finer-grained probability "
        "estimate - though 'finer-grained' does not automatically mean 'perfectly calibrated.'"
    )
    state["viewed"] = True

    if is_complete(instance_id):
        st.success("You've compared a single tree's and a forest's probability estimates on the same data.")
