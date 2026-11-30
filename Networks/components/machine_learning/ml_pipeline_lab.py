"""Arc 10's ColumnTransformer/Pipeline lab (MLX-10.6) - real mixed-type
preprocessing and a real end-to-end Pipeline, including a genuinely
unseen category at prediction time and a real Pipeline+GridSearchCV
search using the `model__param` naming convention.

Modes via config["mode"]:
    "columntransformer" - real ColumnTransformer on mixed numeric/
                          categorical rows; shows the transformed shape
                          and what happens to a row with an unseen
                          category, using handle_unknown="ignore".
    "full_pipeline"      - a real Pipeline(preprocess + model), fit and
                          used to predict, with the exact leakage-safe
                          fit/transform sequence made visible.
    "pipeline_search"    - a real GridSearchCV wrapped around a Pipeline,
                          demonstrating the `model__param` syntax.

Config:
    instance_id: str
    mode: "columntransformer" | "full_pipeline" | "pipeline_search"
    numeric_features: [str, ...]
    categorical_features: [str, ...]
    X_train / y_train: [[mixed row], ...] / [...]
    X_test / y_test: [[mixed row], ...] / [...]   (may include an unseen category)
    param_grid: {"model__C": [...]}  ("pipeline_search" only)
"""

from __future__ import annotations

from typing import Any

import numpy as np
import streamlit as st
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def _build_preprocessor(config: dict[str, Any]) -> ColumnTransformer:
    numeric_features = config.get("numeric_features", [])
    categorical_features = config.get("categorical_features", [])
    n_num = len(numeric_features)
    num_idx = list(range(n_num))
    cat_idx = list(range(n_num, n_num + len(categorical_features)))
    return ColumnTransformer([
        ("num", StandardScaler(), num_idx),
        ("cat", OneHotEncoder(handle_unknown="ignore"), cat_idx),
    ])


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_pipeline_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_pipeline_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "columntransformer":
        return bool(state.get("transformed"))
    if mode == "full_pipeline":
        return bool(state.get("predicted"))
    if mode == "pipeline_search":
        return bool(state.get("searched"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "columntransformer")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "columntransformer":
        _render_columntransformer(instance_id, state, config)
    elif mode == "full_pipeline":
        _render_full_pipeline(instance_id, state, config)
    elif mode == "pipeline_search":
        _render_pipeline_search(instance_id, state, config)
    else:
        st.error(f"Unknown ml_pipeline_lab mode: '{mode}'")


def _render_columntransformer(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    numeric_features = config.get("numeric_features", [])
    categorical_features = config.get("categorical_features", [])

    st.code(
        "from sklearn.compose import ColumnTransformer\n"
        "from sklearn.preprocessing import StandardScaler, OneHotEncoder\n\n"
        "preprocessor = ColumnTransformer(transformers=[\n"
        f"    (\"num\", StandardScaler(), {numeric_features}),\n"
        f"    (\"cat\", OneHotEncoder(handle_unknown=\"ignore\"), {categorical_features}),\n"
        "])",
        language="python",
    )

    if st.button("Fit and transform for real", key=f"{instance_id}_run"):
        pre = _build_preprocessor(config)
        X_train_t = pre.fit_transform(config["X_train"])
        X_test_t = pre.transform(config["X_test"])
        state["train_shape"] = X_train_t.shape
        state["test_row_transformed"] = np.round(np.asarray(X_test_t[-1]).ravel(), 3).tolist()
        state["transformed"] = True
        st.rerun()

    if state.get("transformed"):
        c1, c2 = st.columns(2)
        c1.metric("Training rows", state["train_shape"][0])
        c2.metric("Columns after transform", state["train_shape"][1])
        st.markdown(f"**Last test row's transformed values** (may include an unseen category): `{state['test_row_transformed']}`")
        st.caption(
            "If that row's category wasn't seen during fit, `handle_unknown=\"ignore\"` produces an "
            "all-zero one-hot block for that column instead of crashing - the row still transforms "
            "successfully, it just carries no signal from that particular category."
        )

    if is_complete(instance_id):
        st.success("You've run a real ColumnTransformer on mixed numeric and categorical data.")


def _render_full_pipeline(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    # "regression" lets a mission pass a continuous y (e.g. a price/cost
    # target) through this same Pipeline pattern with an appropriate
    # model - LogisticRegression would raise sklearn's own "Unknown label
    # type: continuous" on such a target. Defaults to the original
    # classification behavior (LogisticRegression + accuracy) so every
    # existing "full_pipeline" mission config is unaffected.
    is_regression = config.get("model_family") == "regression"
    model_name = "LinearRegression" if is_regression else "LogisticRegression(max_iter=1000)"
    st.code(
        "from sklearn.pipeline import Pipeline\n"
        f"from sklearn.linear_model import {model_name.split('(')[0]}\n\n"
        "pipeline = Pipeline(steps=[\n"
        "    (\"preprocess\", preprocessor),\n"
        f"    (\"model\", {model_name}),\n"
        "])\n\n"
        "pipeline.fit(X_train, y_train)   # preprocessing is learned from TRAIN only, inside fit()\n"
        "pipeline.predict(X_test)          # the SAME learned preprocessing is applied to test",
        language="python",
    )

    if st.button("Fit the real pipeline and predict", key=f"{instance_id}_run"):
        pre = _build_preprocessor(config)
        model = LinearRegression() if is_regression else LogisticRegression(max_iter=1000)
        pipe = Pipeline([("preprocess", pre), ("model", model)])
        pipe.fit(config["X_train"], config["y_train"])
        state["predictions"] = pipe.predict(config["X_test"]).tolist()
        if "y_test" in config:
            state["score"] = pipe.score(config["X_test"], config["y_test"])
        state["predicted"] = True
        st.rerun()

    if state.get("predicted"):
        st.markdown(f"**Real predictions:** {state['predictions']}")
        if "score" in state:
            st.metric("Test R²" if is_regression else "Test accuracy", f"{state['score']:.3f}")
        st.caption(
            "Notice pipeline.fit() did the scaling/encoding AND the model fitting in one call, using only "
            "training data for every learned statistic - structurally impossible to accidentally leak test "
            "information into preprocessing, unlike doing these steps by hand in the wrong order."
        )

    if is_complete(instance_id):
        st.success("You've fit a real leakage-safe Pipeline and used it to predict.")


def _render_pipeline_search(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    param_grid = config.get("param_grid", {"model__C": [0.01, 0.1, 1, 10]})
    cv = config.get("cv", 4)
    scoring = config.get("scoring", "accuracy")

    st.code(
        f"param_grid = {param_grid}\n\n"
        "search = GridSearchCV(pipeline, param_grid=param_grid, cv="
        f"{cv}, scoring=\"{scoring}\")\nsearch.fit(X_train, y_train)",
        language="python",
    )
    st.caption("`model__C` means: the parameter `C` belongs to the step named `\"model\"` inside the pipeline.")

    if st.button("Run the real pipeline search", key=f"{instance_id}_run"):
        pre = _build_preprocessor(config)
        pipe = Pipeline([("preprocess", pre), ("model", LogisticRegression(max_iter=1000))])
        search = GridSearchCV(pipe, param_grid, cv=cv, scoring=scoring)
        search.fit(config["X_train"], config["y_train"])
        state["best_params_"] = search.best_params_
        state["best_score_"] = search.best_score_
        state["searched"] = True
        st.rerun()

    if state.get("searched"):
        c1, c2 = st.columns(2)
        c1.metric("best_params_", str(state["best_params_"]))
        c2.metric("best_score_ (CV)", f"{state['best_score_']:.3f}")

    if is_complete(instance_id):
        st.success("You've searched hyperparameters INSIDE a real leakage-safe pipeline.")
