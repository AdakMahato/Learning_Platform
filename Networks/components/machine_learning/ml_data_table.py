"""ML-021 "Open the Dataset": the learner's first hands-on encounter
with a real table - click a row, click a column, and have the terms
"observation" and "variable" introduced only after they've actually
pointed at one of each.

What the learner can notice: a row and a column are fundamentally
different kinds of "slice" through the same table. What stays fixed:
the small sample shown here is never confused with the full dataset's
size, which is revealed as a separate, explicitly-labeled number.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components.machine_learning._ml_arc2_data import DELIVERIES_FULL_DATASET_SIZE, DELIVERIES_ROWS

_SAMPLE = DELIVERIES_ROWS[:8]
_DISPLAY_COLUMNS = ["delivery_id", "distance_km", "weather", "delivery_time"]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_data_table_instances", {})
    return all_instances.setdefault(instance_id, {"row_selected": False, "column_selected": False, "count_answered": False})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_data_table_instances", {}).get(instance_id, {})
    return bool(state.get("row_selected") and state.get("column_selected") and state.get("count_answered"))


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _state(instance_id)

    st.markdown("#### 📋 deliveries.csv — a small sample")
    guidance_panel.render_task_intro(
        "Click a row below, then click a column, to see what each one actually represents.",
        why="A dataset is built from two genuinely different ideas - rows and columns - and it's worth feeling the difference before naming them.",
    )

    st.markdown("**Step 1 — pick a row:**")
    row_labels = [f"{r['delivery_id']} — {r['distance_km']}km, {r['weather']}, {r['delivery_time']} min" for r in _SAMPLE]
    row_choice = st.radio("Rows", row_labels, key=f"{instance_id}_row", label_visibility="collapsed")
    if row_choice:
        state["row_selected"] = True
        idx = row_labels.index(row_choice)
        with st.container(border=True):
            st.markdown(f"**Selected row: {_SAMPLE[idx]['delivery_id']}**")
            st.json(_SAMPLE[idx])
        st.info("🔎 **One row is one observation (or record)** - everything DashDrop recorded about a single delivery.")

    st.markdown("**Step 2 — pick a column:**")
    col_choice = st.radio("Columns", _DISPLAY_COLUMNS, key=f"{instance_id}_col", label_visibility="collapsed", horizontal=True)
    if col_choice:
        state["column_selected"] = True
        values = [r[col_choice] for r in _SAMPLE]
        st.markdown(f"**Selected column: `{col_choice}`**")
        st.write(values)
        st.info(f"🔎 **One column is one variable** - here, every delivery's `{col_choice}` value, lined up together.")

    if not (state["row_selected"] and state["column_selected"]):
        return

    st.divider()
    st.markdown("#### 🔢 How Many Deliveries Are There?")
    st.caption(f"You're looking at a sample of just {len(_SAMPLE)} deliveries.")
    guess = st.number_input("Before we reveal it - how many deliveries do you think DashDrop actually has on record?", min_value=0, value=0, step=1, key=f"{instance_id}_guess")
    if st.button("Reveal the actual count", key=f"{instance_id}_reveal"):
        state["count_answered"] = True
        st.rerun()

    if state["count_answered"]:
        st.success(f"The full dataset has **{DELIVERIES_FULL_DATASET_SIZE} deliveries**.")
        st.markdown(
            f"**{DELIVERIES_FULL_DATASET_SIZE} = the number of observations** (rows) - not the number of "
            f"variables. The sample table above has {len(_DISPLAY_COLUMNS)} columns shown (variables); "
            f"the full dataset has {len(DELIVERIES_ROWS[0])} columns in total. Rows and columns are "
            f"counted completely separately - don't mix them up."
        )
