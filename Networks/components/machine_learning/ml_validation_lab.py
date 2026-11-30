"""Train/validation/test model-selection lab, closing the curriculum-
audit gap that MLX-1.4 (and MLX-4.5) promised "techniques for choosing
complexity more carefully" that the course never actually delivered.

Modes via config["mode"]:
    "model_select" - three candidate models show train/validation error
                     immediately; the learner must choose using ONLY
                     validation, then reveal each model's test error
                     exactly once, afterward - dramatizing why the test
                     set can't be used for the choice itself.
    "kfold"        - a small dataset rotates through K folds, one fold
                     at a time acting as validation while the rest train;
                     the learner steps through every fold, then computes
                     the mean validation score by hand-shown arithmetic.

Config ("model_select"):
    instance_id: str
    models: [{"name": str, "train": float, "validation": float, "test": float}, ...]
    lower_is_better: bool (default true - these are errors; set false for
        scores like accuracy/F1 where a HIGHER number is better)
    column_label: str (default "error" - what to call train/validation/test
        in the table headers, e.g. "accuracy")

Config ("kfold"):
    instance_id: str
    fold_examples: [[str, ...], ...]   - each inner list = that fold's held-out example ids
    fold_scores: [float, ...]          - that fold's validation score when held out
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_validation_lab_instances", {})
    return all_instances.setdefault(instance_id, {"revealed": False, "current_fold": 0, "visited": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_validation_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "model_select":
        return bool(state.get("chosen")) and bool(state.get("revealed"))
    if mode == "kfold":
        return len(state.get("visited", set())) >= state.get("_n_folds", 999)
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "model_select")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "model_select":
        _render_model_select(instance_id, state, config)
    elif mode == "kfold":
        _render_kfold(instance_id, state, config)
    else:
        st.error(f"Unknown ml_validation_lab mode: '{mode}'")


def _render_model_select(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    models: list[dict[str, Any]] = config.get("models", [])
    lower_is_better = config.get("lower_is_better", True)
    col_label = config.get("column_label", "error").capitalize()
    names = [m["name"] for m in models]
    best_fn = min if lower_is_better else max

    rows = [{"Model": m["name"], f"Train {col_label}": m["train"], f"Validation {col_label}": m["validation"]} for m in models]
    st.table(rows)
    st.caption("The test column is hidden on purpose - choose using validation only, exactly like a real workflow.")

    choice = st.radio(f"Which model would you choose, based on validation {col_label.lower()} alone?", names, key=f"{instance_id}_choice")
    if st.button("Lock in my choice", key=f"{instance_id}_lock", disabled=bool(state.get("chosen"))):
        state["chosen"] = choice
        st.rerun()

    if state.get("chosen"):
        st.info(f"Chosen model: **{state['chosen']}**")
        if st.button("Reveal test results (one time only)", key=f"{instance_id}_reveal", disabled=state.get("revealed", False)):
            state["revealed"] = True
            st.rerun()

    if state.get("revealed"):
        full_rows = [{"Model": m["name"], "Train": m["train"], "Validation": m["validation"], "Test": m["test"]} for m in models]
        st.table(full_rows)
        chosen_model = next(m for m in models if m["name"] == state["chosen"])
        best_test = best_fn(models, key=lambda m: m["test"])
        if chosen_model["name"] == best_test["name"]:
            st.success(f"{state['chosen']}'s validation-based choice also had the best test {col_label.lower()} - validation did its job.")
        else:
            st.warning(
                f"{state['chosen']} was the validation-based choice, but {best_test['name']} actually had the "
                f"better test {col_label.lower()}. This can genuinely happen - validation is evidence, not a guarantee - but "
                f"it's still the honest way to choose, since picking based on test {col_label.lower()} itself would have "
                f"contaminated the one number meant to be a final, untouched check."
            )

    if is_complete(instance_id):
        st.success("Model selected via validation, and the test set was checked exactly once.")


def _render_kfold(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    fold_examples: list[list[str]] = config.get("fold_examples", [])
    fold_scores: list[float] = config.get("fold_scores", [])
    n_folds = len(fold_scores)
    state["_n_folds"] = n_folds

    current = state["current_fold"]
    st.caption(f"Fold {current + 1} of {n_folds}")

    cols = st.columns(n_folds)
    for i in range(n_folds):
        with cols[i]:
            role = "VALIDATION" if i == current else "training"
            st.markdown(f"**Fold {i+1}**")
            st.caption(role)
            if fold_examples and i < len(fold_examples):
                st.caption(", ".join(fold_examples[i]))

    if current < n_folds:
        st.metric(f"Fold {current+1} validation score", f"{fold_scores[current]:.2f}")
        state["visited"].add(current)
        if st.button("Next fold →", key=f"{instance_id}_next", disabled=current >= n_folds - 1):
            state["current_fold"] = current + 1
            st.rerun()

    if len(state["visited"]) >= n_folds:
        st.divider()
        total = sum(fold_scores)
        mean = total / n_folds
        terms = " + ".join(f"{s:.2f}" for s in fold_scores)
        st.markdown(f"**Mean validation score** = ({terms}) / {n_folds} = {total:.2f} / {n_folds} = **{mean:.3f}**")
        st.caption("This average - not any single fold - is the cross-validation estimate of how the model generalizes.")

    if is_complete(instance_id):
        st.success(f"You've stepped through all {n_folds} folds and computed the mean validation score.")
