"""ML-042 "Two Files, One Story": two small real tables (a DataFrame
each, built with plain pandas - no eval/exec), the learner identifies
the shared key and the relationship type, then sees the real merged
result computed with pandas.merge on that key.

Config:
    instance_id: str
    left_rows / left_columns: the first table ("deliveries"-shaped)
    right_rows / right_columns: the second table ("customers"-shaped)
    key_column: str                  - the actual correct shared key
    key_options: [str, ...]          - every column name offered as a choice
    relationship_answer: str         - one of "one-to-one", "one-to-many", "many-to-many"
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

_RELATIONSHIP_OPTIONS = ["one-to-one", "one-to-many", "many-to-many"]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_data_integration_instances", {})
    return all_instances.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_data_integration_instances", {}).get(instance_id, {})
    return state.get("key_correct") is True and state.get("relationship_correct") is True


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    left_rows = config.get("left_rows", [])
    left_columns = config.get("left_columns", [])
    right_rows = config.get("right_rows", [])
    right_columns = config.get("right_columns", [])
    key_column = config.get("key_column", "")
    key_options = config.get("key_options", [])
    relationship_answer = config.get("relationship_answer", "one-to-many")
    state = _state(instance_id)

    left_df = pd.DataFrame(left_rows, columns=left_columns)
    right_df = pd.DataFrame(right_rows, columns=right_columns)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("##### 🚚 deliveries.csv")
        st.dataframe(left_df, width="stretch", hide_index=True)
    with col2:
        st.markdown("##### 👤 customers.csv")
        st.dataframe(right_df, width="stretch", hide_index=True)

    st.divider()
    st.markdown("##### 🔑 What column can we use to connect these two files?")
    key_guess = st.selectbox("Common key", ["— choose —"] + key_options, key=f"{instance_id}_key")
    if st.button("Check key", key=f"{instance_id}_key_check") and key_guess != "— choose —":
        state["key_correct"] = key_guess == key_column
        state["key_guess"] = key_guess
        st.rerun()

    if "key_correct" in state:
        if state["key_correct"]:
            st.success(f"Correct — **{key_column}** appears in both files and identifies the same real-world customer in each.")
        else:
            st.error(f"Not quite. '{state['key_guess']}' doesn't uniquely connect a delivery to a customer record the way **{key_column}** does.")

    if not state.get("key_correct"):
        return

    st.divider()
    st.markdown("##### 🔗 One customer, how many deliveries?")
    rel_guess = st.radio("What's the relationship between customers and deliveries here?", _RELATIONSHIP_OPTIONS, key=f"{instance_id}_rel")
    if st.button("Check relationship", key=f"{instance_id}_rel_check"):
        state["relationship_correct"] = rel_guess == relationship_answer
        state["rel_guess"] = rel_guess
        st.rerun()

    if "relationship_correct" in state:
        if state["relationship_correct"]:
            st.success(f"Right — this is **{relationship_answer}**: a single customer can place many deliveries.")
        else:
            st.error(f"Not quite - look again at how many times each {key_column} appears in deliveries.csv.")

    if not state.get("relationship_correct"):
        return

    st.divider()
    st.markdown("##### 🧩 The integrated dataset")
    merged = left_df.merge(right_df, on=key_column, how="left")
    st.dataframe(merged, width="stretch", hide_index=True)
    st.caption(
        "We combined information from two different sources into one dataset that can now answer "
        "richer questions - e.g. \"do premium members get faster deliveries?\" - which neither file "
        "could answer alone."
    )

    if is_complete(instance_id):
        st.success("You identified the shared key, the relationship, and saw the real integrated result.")
