"""ML-041 "Same City, Four Names": the learner first guesses how many
distinct real-world categories a messy label column actually
represents, then decides - per unique raw label - whether to merge it
into a canonical form, keep it separate, or flag it for investigation
(the point being that "KTM" looks like an abbreviation but shouldn't
be auto-merged without checking).

Config:
    instance_id: str
    raw_values: [str, ...]              - every raw label as it appears
    canonical_hint: dict[str, str]      - raw label -> a plausible canonical
        form, used only to pre-fill the merge suggestion, never forced
    ambiguous: list[str]                - raw labels that deserve
        "Investigate" rather than an automatic merge
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import streamlit as st

_ACTIONS = ["Not decided yet", "Merge", "Keep separate", "Investigate"]


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_category_cleaner_instances", {})
    return all_instances.setdefault(instance_id, {"guessed": False, "decisions": {}})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_category_cleaner_instances", {}).get(instance_id, {})
    return bool(state.get("guessed")) and bool(state.get("decisions")) and all(
        v != "Not decided yet" for v in state["decisions"].values()
    )


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    raw_values: list[str] = config.get("raw_values", [])
    canonical_hint: dict[str, str] = config.get("canonical_hint", {})
    ambiguous: list[str] = set(config.get("ambiguous", []))
    state = _state(instance_id)

    counts = Counter(raw_values)
    unique_values = list(counts.keys())

    st.markdown("##### 🏙️ Raw values seen in the `city` column")
    st.dataframe(
        {"raw label": list(counts.keys()), "count": list(counts.values())},
        width="stretch", hide_index=True,
    )

    if not state["guessed"]:
        guess = st.number_input(
            "How many cities do you think this dataset actually contains?",
            min_value=1, step=1, key=f"{instance_id}_guess",
        )
        if st.button("Lock in my guess", key=f"{instance_id}_guess_submit"):
            state["guessed"] = True
            state["guess_value"] = int(guess)
            st.rerun()
        return

    st.info(
        f"You guessed **{state['guess_value']}**. There are **{len(unique_values)} raw labels** in the "
        f"column - but that's not necessarily the same as the number of real cities. Decide below."
    )

    st.divider()
    st.markdown("##### 🧹 Decide what to do with each raw label")
    for value in unique_values:
        with st.container(border=True):
            suggestion = canonical_hint.get(value, value)
            is_ambiguous = value in ambiguous
            st.markdown(f"**`{value}`** (seen {counts[value]}×)" + ("  ⚠️ *possibly ambiguous*" if is_ambiguous else ""))
            current = state["decisions"].get(value, "Not decided yet")
            action = st.selectbox(
                f"Action for '{value}'", _ACTIONS, index=_ACTIONS.index(current), key=f"{instance_id}_action_{value}",
            )
            state["decisions"][value] = action
            if action == "Merge":
                st.caption(f"Would merge into: **{suggestion}**")
            if is_ambiguous and action == "Merge":
                st.warning(
                    f"'{value}' could genuinely mean '{suggestion}' - or something else entirely. "
                    "Merging without checking risks silently combining two different real-world values."
                )

    if is_complete(instance_id):
        merged = sum(1 for v in state["decisions"].values() if v == "Merge")
        investigated = sum(1 for v in state["decisions"].values() if v == "Investigate")
        st.success(f"Decisions made for all {len(unique_values)} raw labels — {merged} merged, {investigated} flagged for investigation.")
