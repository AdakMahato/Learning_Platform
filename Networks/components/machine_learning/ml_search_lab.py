"""Arc 10's hyperparameter-search lab (MLX-10.5) - real
GridSearchCV/RandomizedSearchCV execution against real fixed training
data, never a fabricated results table.

Modes via config["mode"]:
    "manual"     - one hyperparameter value at a time; the learner
                   reveals its real cross-validated score before moving
                   to the next - the "guessing by hand" starting point.
    "gridsearch" - a real GridSearchCV over a 1- or 2-parameter grid;
                   shows every candidate's real mean CV score, plus
                   best_params_/best_score_. A 2-parameter grid also
                   renders as a heatmap.
    "randomized" - a real RandomizedSearchCV, showing which candidates
                   were actually sampled (never all of them) and their
                   real scores.

Config:
    instance_id: str
    mode: "manual" | "gridsearch" | "randomized"
    estimator: "tree" | "logistic" (default "tree")
    param_grid / param_distributions: {"param_name": [values...], ...}
    n_iter: int (RandomizedSearchCV only, default 5)
    cv: int (default 4)
    scoring: str (default "f1")
    X_train / y_train: real fixed arrays
    X_test / y_test: real fixed arrays (optional - "gridsearch" only,
        to demonstrate the final, one-time, post-selection check)

    # "manual"
    param_name: str
    candidates: [value, ...]
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from sklearn.model_selection import GridSearchCV, RandomizedSearchCV, cross_val_score
from sklearn.tree import DecisionTreeClassifier
from sklearn.linear_model import LogisticRegression


def _make_estimator(name: str):
    return DecisionTreeClassifier(random_state=42) if name == "tree" else LogisticRegression(max_iter=1000)


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_search_lab_instances", {})
    return all_instances.setdefault(instance_id, {"revealed": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_search_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "manual":
        return len(state.get("revealed", set())) >= state.get("_n_candidates", 999)
    if mode in ("gridsearch", "randomized"):
        return bool(state.get("ran"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "gridsearch")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "manual":
        _render_manual(instance_id, state, config)
    elif mode == "gridsearch":
        _render_gridsearch(instance_id, state, config)
    elif mode == "randomized":
        _render_randomized(instance_id, state, config)
    else:
        st.error(f"Unknown ml_search_lab mode: '{mode}'")


def _render_manual(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    param_name = config.get("param_name", "max_depth")
    candidates = config.get("candidates", [])
    estimator_name = config.get("estimator", "tree")
    cv = config.get("cv", 4)
    scoring = config.get("scoring", "f1")
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])
    state["_n_candidates"] = len(candidates)

    for i, val in enumerate(candidates):
        with st.container(border=True):
            st.markdown(f"**{param_name} = {val}**")
            if st.button("Reveal real CV score", key=f"{instance_id}_reveal_{i}", disabled=i in state["revealed"]):
                est = _make_estimator(estimator_name)
                est.set_params(**{param_name: val})
                scores = cross_val_score(est, X_train, y_train, cv=cv, scoring=scoring)
                state[f"score_{i}"] = scores.mean()
                state["revealed"].add(i)
                st.rerun()
            if i in state["revealed"]:
                st.metric(f"Mean CV {scoring}", f"{state[f'score_{i}']:.3f}")

    if is_complete(instance_id):
        best_i = max(state["revealed"], key=lambda i: state[f"score_{i}"])
        st.success(f"Best manually-tried value: {param_name} = {candidates[best_i]} (CV {scoring} = {state[f'score_{best_i}']:.3f}).")


def _render_gridsearch(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    estimator_name = config.get("estimator", "tree")
    param_grid = config.get("param_grid", {})
    cv = config.get("cv", 4)
    scoring = config.get("scoring", "f1")
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])

    grid_str = ",\n    ".join(f'"{k}": {v}' for k, v in param_grid.items())
    st.code(
        f"from sklearn.model_selection import GridSearchCV\n\n"
        f"param_grid = {{\n    {grid_str}\n}}\n\n"
        f"search = GridSearchCV(\n    estimator={'DecisionTreeClassifier(random_state=42)' if estimator_name=='tree' else 'LogisticRegression()'},\n"
        f"    param_grid=param_grid,\n    cv={cv},\n    scoring=\"{scoring}\"\n)\n"
        f"search.fit(X_train, y_train)  # test set never passed in",
        language="python",
    )

    if st.button("Run GridSearchCV for real", key=f"{instance_id}_run"):
        search = GridSearchCV(_make_estimator(estimator_name), param_grid, cv=cv, scoring=scoring)
        search.fit(X_train, y_train)
        state["ran"] = True
        state["best_params_"] = search.best_params_
        state["best_score_"] = search.best_score_
        results = pd.DataFrame(search.cv_results_)
        param_cols = [c for c in results.columns if c.startswith("param_")]
        state["results_table"] = results[param_cols + ["mean_test_score"]].to_dict("records")
        if len(param_grid) == 2:
            keys = list(param_grid.keys())
            pivot = results.pivot(index=f"param_{keys[0]}", columns=f"param_{keys[1]}", values="mean_test_score")
            state["heatmap"] = {"z": pivot.values.tolist(), "x": [str(c) for c in pivot.columns], "y": [str(i) for i in pivot.index], "keys": keys}
        else:
            state["heatmap"] = None
        if "X_test" in config and "y_test" in config:
            state["test_score"] = search.best_estimator_.score(np.array(config["X_test"]), np.array(config["y_test"]))
        st.rerun()

    if state.get("ran"):
        st.markdown("##### Every candidate's real mean CV score")
        st.dataframe(state["results_table"], width="stretch")
        if state.get("heatmap"):
            hm = state["heatmap"]
            fig = go.Figure(go.Heatmap(z=hm["z"], x=hm["x"], y=hm["y"], colorscale="Blues", text=[[f"{v:.3f}" for v in row] for row in hm["z"]], texttemplate="%{text}"))
            fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), xaxis_title=hm["keys"][1], yaxis_title=hm["keys"][0])
            st.plotly_chart(fig, width="stretch")
        c1, c2 = st.columns(2)
        c1.metric("best_params_", str(state["best_params_"]))
        c2.metric("best_score_ (CV)", f"{state['best_score_']:.3f}")
        if "test_score" in state:
            st.metric("Final test score (checked ONCE, after selection)", f"{state['test_score']:.3f}")

    if is_complete(instance_id):
        st.success("You've run a real GridSearchCV and read its actual results.")


def _render_randomized(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    estimator_name = config.get("estimator", "tree")
    param_distributions = config.get("param_distributions", {})
    n_iter = config.get("n_iter", 5)
    cv = config.get("cv", 4)
    scoring = config.get("scoring", "f1")
    X_train, y_train = np.array(config["X_train"]), np.array(config["y_train"])

    total_combos = 1
    for v in param_distributions.values():
        total_combos *= len(v)
    st.caption(f"Full grid would be {total_combos} combinations. RandomizedSearchCV will sample only {n_iter}.")

    if st.button("Run RandomizedSearchCV for real", key=f"{instance_id}_run"):
        search = RandomizedSearchCV(_make_estimator(estimator_name), param_distributions, n_iter=n_iter, cv=cv, scoring=scoring, random_state=42)
        search.fit(X_train, y_train)
        results = pd.DataFrame(search.cv_results_)
        param_cols = [c for c in results.columns if c.startswith("param_")]
        state["sampled"] = results[param_cols + ["mean_test_score"]].to_dict("records")
        state["best_params_"] = search.best_params_
        state["best_score_"] = search.best_score_
        state["ran"] = True
        st.rerun()

    if state.get("ran"):
        st.markdown(f"##### The {n_iter} candidates it actually sampled")
        st.dataframe(state["sampled"], width="stretch")
        c1, c2 = st.columns(2)
        c1.metric("best_params_", str(state["best_params_"]))
        c2.metric("best_score_ (CV)", f"{state['best_score_']:.3f}")

    if is_complete(instance_id):
        st.success(f"You've run a real RandomizedSearchCV that sampled {n_iter} of {total_combos} possible combinations.")
