"""Real, executable `train_test_split` lab, closing the curriculum-audit
gap that Arc 3 taught splitting entirely through a conceptual drag-order
puzzle (`ml_pipeline_builder`/`ml_data_split_lab`) and never actually ran
scikit-learn's real function. Every mode below calls the real
`sklearn.model_selection.train_test_split` on a small, fixed, controlled
dataset - never on arbitrary user input - and displays its real output.

Modes via config["mode"]:
    "run"             - run the split once, inspect row counts and the
                         actual train/test id lists (proving no overlap).
    "reproducibility" - run twice with two learner-chosen random_state
                         values and compare the resulting test-id sets.
    "argument_task"   - the learner sets test_size to hit an exact target
                         test-row count.
    "stratified"      - compare an ordinary split against `stratify=y`
                         on a controlled imbalanced dataset, showing real
                         class counts/proportions on both sides.

Config:
    instance_id: str
    mode: "run" | "reproducibility" | "argument_task" | "stratified"
    ids: [str, ...]                  - row identifiers (all modes)
    labels: [int, ...]               - class labels, 0/1 (needed for "stratified")
    test_size: float (default 0.2)   - fixed target for "run"/"reproducibility"
    target_test_count: int           - required exact test size for "argument_task"
"""

from __future__ import annotations

from typing import Any

import streamlit as st
from sklearn.model_selection import train_test_split

_CODE_BASIC = '''from sklearn.model_selection import train_test_split

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42
)'''

_CODE_STRATIFIED = '''X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)'''


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_split_code_lab_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_split_code_lab_instances", {}).get(instance_id, {})
    mode = state.get("_mode")
    if mode == "run":
        return bool(state.get("ran"))
    if mode == "reproducibility":
        return bool(state.get("compared"))
    if mode == "argument_task":
        return bool(state.get("matched"))
    if mode == "stratified":
        return bool(state.get("compared"))
    return False


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "run")
    state = _state(instance_id)
    state["_mode"] = mode
    if mode == "run":
        _render_run(instance_id, state, config)
    elif mode == "reproducibility":
        _render_reproducibility(instance_id, state, config)
    elif mode == "argument_task":
        _render_argument_task(instance_id, state, config)
    elif mode == "stratified":
        _render_stratified(instance_id, state, config)
    else:
        st.error(f"Unknown ml_split_code_lab mode: '{mode}'")


def _render_run(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    ids: list[str] = config.get("ids", [])
    test_size = config.get("test_size", 0.2)
    st.code(_CODE_BASIC, language="python")

    if st.button("Run this code", key=f"{instance_id}_run"):
        train_ids, test_ids = train_test_split(ids, test_size=test_size, random_state=42)
        state["train_ids"], state["test_ids"] = train_ids, test_ids
        state["ran"] = True
        st.rerun()

    if state.get("ran"):
        train_ids, test_ids = state["train_ids"], state["test_ids"]
        c1, c2, c3 = st.columns(3)
        c1.metric("Total rows", len(ids))
        c2.metric("X_train / y_train rows", len(train_ids))
        c3.metric("X_test / y_test rows", len(test_ids))
        st.markdown(f"**X_train ids:** {', '.join(sorted(train_ids))}")
        st.markdown(f"**X_test ids:** {', '.join(sorted(test_ids))}")
        overlap = set(train_ids) & set(test_ids)
        if overlap:
            st.error(f"Overlap found: {overlap}")
        else:
            st.success(f"{len(train_ids)} + {len(test_ids)} = {len(ids)}. No row appears in both X_train and X_test.")


def _render_reproducibility(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    ids: list[str] = config.get("ids", [])
    test_size = config.get("test_size", 0.2)
    st.code(_CODE_BASIC.replace("random_state=42", "random_state=YOUR_VALUE"), language="python")

    c1, c2 = st.columns(2)
    state_a = c1.number_input("random_state, run A", value=42, step=1, key=f"{instance_id}_a")
    state_b = c2.number_input("random_state, run B", value=42, step=1, key=f"{instance_id}_b")

    if st.button("Run both", key=f"{instance_id}_run"):
        _, test_a = train_test_split(ids, test_size=test_size, random_state=int(state_a))
        _, test_b = train_test_split(ids, test_size=test_size, random_state=int(state_b))
        state["test_a"], state["test_b"] = sorted(test_a), sorted(test_b)
        state["compared"] = True
        st.rerun()

    if state.get("compared"):
        st.markdown(f"**Run A** (random_state={int(state_a)}) test set: {state['test_a']}")
        st.markdown(f"**Run B** (random_state={int(state_b)}) test set: {state['test_b']}")
        if state["test_a"] == state["test_b"]:
            st.success("Identical test sets. Same random_state -> the exact same split, every time.")
        else:
            st.info("Different test sets. Different random_state -> a different (still valid) split. Neither 42 nor any other number is mathematically special - it's just a fixed seed for reproducibility.")


def _render_argument_task(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    ids: list[str] = config.get("ids", [])
    target = config.get("target_test_count", 6)
    st.markdown(f"**Task:** set `test_size` so the test set comes out to exactly **{target}** rows out of {len(ids)}.")
    test_size = st.slider("test_size", 0.05, 0.95, 0.5, 0.05, key=f"{instance_id}_ts")

    if st.button("Run this test_size", key=f"{instance_id}_run"):
        _, test_ids = train_test_split(ids, test_size=test_size, random_state=42)
        state["last_count"] = len(test_ids)
        state["matched"] = len(test_ids) == target
        st.rerun()

    if "last_count" in state:
        st.metric("Resulting test rows", state["last_count"])
        if state["matched"]:
            st.success(f"test_size={test_size} produced exactly {target} test rows.")
        else:
            st.warning(f"That produced {state['last_count']} rows, not {target}. Adjust test_size and try again.")


def _render_stratified(instance_id: str, state: dict[str, Any], config: dict[str, Any]) -> None:
    ids: list[str] = config.get("ids", [])
    labels: list[int] = config.get("labels", [])
    st.code(_CODE_STRATIFIED, language="python")

    if st.button("Run ordinary split AND stratified split", key=f"{instance_id}_run"):
        _, test_plain, _, ytest_plain = train_test_split(ids, labels, test_size=0.2, random_state=42)
        _, test_strat, _, ytest_strat = train_test_split(ids, labels, test_size=0.2, random_state=42, stratify=labels)
        state["plain"] = (test_plain, ytest_plain)
        state["strat"] = (test_strat, ytest_strat)
        state["compared"] = True
        st.rerun()

    if state.get("compared"):
        total_pos = sum(labels)
        total = len(labels)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Ordinary random split**")
            _, y_plain = state["plain"]
            pos = sum(y_plain)
            st.metric("Test set class-1 count", f"{pos} / {len(y_plain)}")
            st.caption(f"Overall dataset: {total_pos}/{total} = {total_pos/total:.0%} class 1")
        with c2:
            st.markdown("**Stratified split (`stratify=y`)**")
            _, y_strat = state["strat"]
            pos_s = sum(y_strat)
            st.metric("Test set class-1 count", f"{pos_s} / {len(y_strat)}")
            st.caption(f"Preserves the {total_pos/total:.0%} class-1 proportion as closely as the split size allows.")

    if is_complete(instance_id):
        st.success("You've compared an ordinary random split against a stratified split on the same imbalanced data.")
