"""ML-036 "The Dataset Is Lying": a deliberately messy table plus a
checklist of specific suspicious cells the learner investigates one at
a time - "would you trust this value?" then "what makes you
suspicious?" - before a canonical explanation is revealed.

Config-driven and course-agnostic in mechanism (nothing ML-specific
lives in this file): the actual messy rows and flagged cells are pure
config data supplied by the mission YAML.

Config:
    instance_id: str
    table_rows: [{"id": str, ...columns}, ...]   - the raw, messy rows,
        shown exactly as given (missing values as "", invalid numbers
        as negative/absurd, inconsistent text casing, etc.)
    columns: [str, ...]                          - display column order
    flagged_cells: [
        {
            "row_id": str, "column": str, "value": Any,
            "why": str,   # revealed after the learner answers
        }, ...
    ]
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

_MIN_INVESTIGATED = 5


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_messy_table_instances", {})
    return all_instances.setdefault(instance_id, {"investigated": {}})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_messy_table_instances", {}).get(instance_id, {})
    return len(state.get("investigated", {})) >= _MIN_INVESTIGATED


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    table_rows: list[dict[str, Any]] = config.get("table_rows", [])
    columns: list[str] = config.get("columns", [])
    flagged_cells: list[dict[str, Any]] = config.get("flagged_cells", [])
    state = _state(instance_id)

    df = pd.DataFrame(table_rows, columns=["id"] + columns) if table_rows else pd.DataFrame()
    st.markdown("##### 📋 The file the manager sent")
    # Displayed as text: the whole point is a column mixing numbers,
    # empty values, and typos - exactly what a messy raw export looks
    # like, so it's shown as-is rather than coerced to one numeric type.
    st.dataframe(df.astype(str), width="stretch", hide_index=True)

    st.markdown(f"##### 🔎 Suspicious values to investigate ({len(state['investigated'])} of {len(flagged_cells)})")
    st.caption(f"Investigate at least {_MIN_INVESTIGATED} to continue.")

    for i, cell in enumerate(flagged_cells):
        cell_key = f"{cell['row_id']}_{cell['column']}"
        done = cell_key in state["investigated"]
        label = f"{'✅' if done else '🔲'} Row {cell['row_id']} · **{cell['column']}** = `{cell['value']}`"
        with st.expander(label, expanded=False):
            if done:
                answer = state["investigated"][cell_key]
                st.markdown(f"Your answer: **{'I would trust this' if answer['trust'] else 'I would NOT trust this'}**")
                if answer.get("reason"):
                    st.caption(f"Your reasoning: {answer['reason']}")
                st.info(f"💡 {cell['why']}")
                continue

            trust = st.radio(
                "Would you trust this value?", ["No, I'd flag it", "Yes, it looks fine"],
                key=f"{instance_id}_trust_{i}", horizontal=True,
            )
            reason = st.text_input("What makes you suspicious (or not)?", key=f"{instance_id}_reason_{i}")
            if st.button("Submit", key=f"{instance_id}_submit_{i}"):
                state["investigated"][cell_key] = {"trust": trust.startswith("Yes"), "reason": reason.strip()}
                st.rerun()

    if is_complete(instance_id):
        st.success(f"You've investigated {len(state['investigated'])} suspicious values - good instincts for spotting messy data.")
