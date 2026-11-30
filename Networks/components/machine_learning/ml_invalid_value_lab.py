"""ML-040 "Garbage In, Model Out": a small set of rows with domain-rule
violations (negative age, absurd distance, negative time/money). The
learner chooses KEEP / CORRECT / INVESTIGATE / REMOVE for each row and
watches a simple live summary (the average of one numeric column)
react to their choices - making the consequence of each decision
visible, not just a rule to memorize.

Config:
    instance_id: str
    rows: [{"id": str, "label": str, "column": str, "value": float}, ...]
    summary_column: str          - display name for the averaged column
"""

from __future__ import annotations

from typing import Any

import streamlit as st

_OPTIONS = ["Not reviewed yet", "KEEP", "CORRECT", "INVESTIGATE", "REMOVE"]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_invalid_value_lab_instances", {})
    return all_instances.setdefault(instance_id, {"choices": {}, "corrections": {}})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_invalid_value_lab_instances", {}).get(instance_id, {})
    return len(state.get("choices", {})) >= 1 and all(v != "Not reviewed yet" for v in state.get("choices", {}).values())


def _current_average(rows: list[dict[str, Any]], state: dict[str, Any]) -> tuple[float | None, int]:
    values = []
    for row in rows:
        choice = state["choices"].get(row["id"], "Not reviewed yet")
        if choice in ("REMOVE", "INVESTIGATE", "Not reviewed yet"):
            continue
        if choice == "CORRECT" and row["id"] in state["corrections"]:
            values.append(state["corrections"][row["id"]])
        else:
            values.append(row["value"])
    if not values:
        return None, 0
    return sum(values) / len(values), len(values)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    rows: list[dict[str, Any]] = config.get("rows", [])
    summary_column = config.get("summary_column", "value")
    state = _state(instance_id)

    st.markdown("##### 🚩 Rows that violate a domain rule")
    for row in rows:
        with st.container(border=True):
            st.markdown(f"**{row['label']}** — `{row['column']} = {row['value']}`")
            current = state["choices"].get(row["id"], "Not reviewed yet")
            choice = st.selectbox(
                "What should we do?", _OPTIONS, index=_OPTIONS.index(current),
                key=f"{instance_id}_choice_{row['id']}",
            )
            state["choices"][row["id"]] = choice
            if choice == "CORRECT":
                default_val = state["corrections"].get(row["id"], 0.0)
                new_val = st.number_input(
                    f"Replace with a plausible value for {row['column']}",
                    value=float(default_val), key=f"{instance_id}_correct_{row['id']}",
                )
                state["corrections"][row["id"]] = new_val

    avg, n = _current_average(rows, state)
    st.divider()
    st.markdown("##### 📊 Live summary")
    if avg is None:
        st.caption(f"No rows currently contribute to the average {summary_column} - every row is REMOVEd, INVESTIGATEd, or not reviewed yet.")
    else:
        st.metric(f"Average {summary_column} (from {n} row{'s' if n != 1 else ''})", f"{avg:,.1f}")
    st.caption(
        "Notice how KEEP lets an implausible value quietly distort this number, while CORRECT, "
        "INVESTIGATE, and REMOVE each change the summary differently."
    )

    if is_complete(instance_id):
        st.success("You've made a decision for every flagged row.")
