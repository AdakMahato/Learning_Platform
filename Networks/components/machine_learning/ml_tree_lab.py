"""Arc 9's tree-building and tree-reading component (MLX-9.3) - the
hand-building workflow (predict the best split before it's revealed,
level by level) plus the real-sklearn fit/structure/prediction-trace
that follows it. Kept as one file because every mode operates on the
same underlying idea (a tree is a sequence of split decisions) at
different levels of scaffolding.

Modes via config["mode"]:
    "guided_split" - one or more LEVELS of "predict the best candidate,
                     then reveal the real weighted-impurity table."
                     A single level is MLX-9.2-style root selection;
                     multiple levels is the full hand-built tree.
    "fit"          - a real DecisionTreeClassifier/Regressor, fit on
                     config data, with its structure rendered node by
                     node (feature, threshold, impurity, samples, value).
    "trace"        - refits the same real tree and walks ONE test
                     observation through it step by step, root to leaf,
                     then confirms the traced prediction against
                     model.predict() on that exact row.

Config:
    instance_id: str
    mode: "guided_split" | "fit" | "trace"

    # "guided_split"
    levels: [
        {
            "title": str,
            "parent": {"pos": int, "neg": int},
            "candidates": [{"name": str, "left": {...}, "right": {...}}, ...],
            "best_name": str,
        }, ...
    ]

    # "fit" / "trace"
    task: "classification" | "regression" (default "classification")
    feature_names: [str, ...]
    X_train / y_train: [[float,...], ...] / [float|int, ...]
    X_test / y_test: [[float,...], ...] / [float|int, ...]  (optional)
    max_depth: int (default 3)
    class_names: [str, str]  (classification only)

    # "trace" only
    trace_index: int  - which row of X_test to trace (default 0)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import streamlit as st
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor


def _gini(pos: int, neg: int) -> float:
    n = pos + neg
    if n == 0:
        return 0.0
    p1, p2 = pos / n, neg / n
    return 1 - (p1 ** 2 + p2 ** 2)


def _weighted(n_l: int, im_l: float, n_r: int, im_r: float) -> float:
    n = n_l + n_r
    return (n_l / n) * im_l + (n_r / n) * im_r if n else 0.0


def _fit_tree(config: dict[str, Any]):
    task = config.get("task", "classification")
    X_train = np.array(config.get("X_train", []))
    y_train = np.array(config.get("y_train", []))
    max_depth = config.get("max_depth", 3)
    cls = DecisionTreeClassifier if task == "classification" else DecisionTreeRegressor
    model = cls(max_depth=max_depth, random_state=42)
    model.fit(X_train, y_train)
    return model


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_tree_lab_instances", {})
    return all_instances.setdefault(instance_id, {"level_guess": {}, "level_revealed": {}, "trace_step": 0})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_tree_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "guided_split":
        return len(state.get("level_revealed", {})) >= state.get("_n_levels", 999)
    if mode == "fit":
        return bool(state.get("fitted"))
    if mode == "trace":
        return bool(state.get("reached_leaf"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "guided_split")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "guided_split":
        _render_guided_split(instance_id, state, config)
    elif mode == "fit":
        _render_fit(instance_id, state, config)
    elif mode == "trace":
        _render_trace(instance_id, state, config)
    else:
        st.error(f"Unknown ml_tree_lab mode: '{mode}'")


def _render_guided_split(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    levels: list[dict[str, Any]] = config.get("levels", [])
    state["_n_levels"] = len(levels)

    for li, level in enumerate(levels):
        st.markdown(f"##### {level['title']}")
        parent = level["parent"]
        parent_gini = _gini(parent["pos"], parent["neg"])
        st.caption(f"This node: {parent['pos']} positive, {parent['neg']} negative → Gini = {parent_gini:.3f}")
        names = [c["name"] for c in level["candidates"]]

        if li not in state["level_revealed"]:
            guess = st.radio("Which candidate split do you predict has the LOWEST weighted impurity?", names, key=f"{instance_id}_guess_{li}", index=None)
            if st.button("Reveal the real numbers", key=f"{instance_id}_reveal_{li}", disabled=guess is None):
                state["level_guess"][li] = guess
                state["level_revealed"][li] = True
                st.rerun()
        else:
            rows = []
            for c in level["candidates"]:
                gl, gr = _gini(c["left"]["pos"], c["left"]["neg"]), _gini(c["right"]["pos"], c["right"]["neg"])
                n_l, n_r = c["left"]["pos"] + c["left"]["neg"], c["right"]["pos"] + c["right"]["neg"]
                w = _weighted(n_l, gl, n_r, gr)
                rows.append({"Candidate": c["name"], "Left": f"{c['left']['pos']}/{c['left']['neg']} (G={gl:.3f})", "Right": f"{c['right']['pos']}/{c['right']['neg']} (G={gr:.3f})", "Weighted Gini": round(w, 3), "Gain": round(parent_gini - w, 3)})
            st.table(rows)
            best = min(rows, key=lambda r: r["Weighted Gini"])
            guessed = state["level_guess"][li]
            if guessed == best["Candidate"]:
                st.success(f"Correct - your guess ('{guessed}') has the lowest weighted impurity.")
            else:
                st.warning(f"You guessed '{guessed}', but '{best['Candidate']}' actually has the lowest weighted impurity ({best['Weighted Gini']}).")
        st.divider()

    if is_complete(instance_id):
        st.success(f"You've worked through all {len(levels)} level(s) of split selection.")


def _render_fit(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    task = config.get("task", "classification")
    feature_names = config.get("feature_names", [])
    class_names = config.get("class_names", ["Class 0", "Class 1"])
    X_test, y_test = config.get("X_test"), config.get("y_test")

    code = (
        "from sklearn.tree import DecisionTree" + ("Classifier" if task == "classification" else "Regressor") + "\n\n"
        f"tree = DecisionTree{'Classifier' if task == 'classification' else 'Regressor'}(\n"
        f"    max_depth={config.get('max_depth', 3)},\n"
        "    random_state=42\n"
        ")\n"
        "tree.fit(X_train, y_train)\n"
        "pred = tree.predict(X_test)"
    )
    st.code(code, language="python")

    model = _fit_tree(config)
    state["fitted"] = True
    state["_model_cache"] = model

    train_score = model.score(np.array(config["X_train"]), np.array(config["y_train"]))
    st.metric("Training " + ("accuracy" if task == "classification" else "R²"), f"{train_score:.3f}")
    if X_test is not None and y_test is not None:
        test_score = model.score(np.array(X_test), np.array(y_test))
        st.metric("Test " + ("accuracy" if task == "classification" else "R²"), f"{test_score:.3f}")

    st.markdown("##### Fitted Tree Structure")
    _render_tree_structure(model, feature_names, task, class_names)


def _render_tree_structure(model, feature_names: list[str], task: str, class_names: list[str]) -> None:
    t = model.tree_

    def describe(node: int, depth: int) -> None:
        indent = "&nbsp;&nbsp;&nbsp;&nbsp;" * depth
        samples = t.n_node_samples[node]
        impurity = t.impurity[node]
        if t.children_left[node] == t.children_right[node] == -1:
            if task == "classification":
                counts = t.value[node][0]
                pred_class = class_names[int(np.argmax(counts))]
                st.markdown(f"{indent}🍃 **Leaf**: samples={samples}, class distribution={counts.tolist()}, prediction=**{pred_class}**", unsafe_allow_html=True)
            else:
                pred = t.value[node][0][0]
                st.markdown(f"{indent}🍃 **Leaf**: samples={samples}, prediction=**{pred:.2f}** (mean of {samples} training points)", unsafe_allow_html=True)
            return
        feat = feature_names[t.feature[node]] if feature_names else f"feature[{t.feature[node]}]"
        thresh = t.threshold[node]
        st.markdown(f"{indent}🔷 **{feat} ≤ {thresh:.2f}?** (samples={samples}, impurity={impurity:.3f})", unsafe_allow_html=True)
        describe(t.children_left[node], depth + 1)
        describe(t.children_right[node], depth + 1)

    describe(0, 0)


def _render_trace(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    feature_names = config.get("feature_names", [])
    task = config.get("task", "classification")
    class_names = config.get("class_names", ["Class 0", "Class 1"])
    trace_index = config.get("trace_index", 0)
    X_test = config.get("X_test", [])
    row = np.array(X_test[trace_index])

    model = _fit_tree(config)
    t = model.tree_

    st.markdown("**Observation to trace:** " + ", ".join(f"{n}={v}" for n, v in zip(feature_names, row)))

    path = []
    node = 0
    while t.children_left[node] != t.children_right[node]:
        feat_idx = t.feature[node]
        thresh = t.threshold[node]
        feat_name = feature_names[feat_idx] if feature_names else f"feature[{feat_idx}]"
        goes_left = row[feat_idx] <= thresh
        path.append((feat_name, thresh, row[feat_idx], goes_left))
        node = t.children_left[node] if goes_left else t.children_right[node]

    step = st.session_state.get(f"{instance_id}_step", 0)
    max_step = len(path)

    for i in range(min(step, len(path))):
        feat_name, thresh, val, goes_left = path[i]
        direction = "LEFT (yes)" if goes_left else "RIGHT (no)"
        st.markdown(f"**Step {i+1}:** {feat_name} ≤ {thresh:.2f}? → {feat_name}={val} → **{direction}**")

    if step < max_step:
        if st.button("Next step →", key=f"{instance_id}_next"):
            st.session_state[f"{instance_id}_step"] = step + 1
            st.rerun()
    else:
        if task == "classification":
            counts = t.value[node][0]
            pred = class_names[int(np.argmax(counts))]
        else:
            pred = round(float(t.value[node][0][0]), 2)
        st.success(f"**Reached a leaf → prediction = {pred}**")

        real_pred = model.predict(row.reshape(1, -1))[0]
        real_pred_label = class_names[int(real_pred)] if task == "classification" else round(float(real_pred), 2)
        matches = (pred == real_pred_label)
        state["reached_leaf"] = True
        state["trace_matches"] = matches
        if matches:
            st.info(f"Confirmed: matches model.predict() → {real_pred_label}")
        else:
            st.error(f"Mismatch with model.predict() → {real_pred_label} (check the trace above)")

        if st.button("Reset trace", key=f"{instance_id}_reset"):
            st.session_state[f"{instance_id}_step"] = 0
            st.rerun()

    if is_complete(instance_id):
        st.success("You traced this observation all the way to its leaf and confirmed the prediction.")
