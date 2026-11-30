"""ATLAS Repair Ledger: the persistent engineering notebook used across
the final capstone's diagnostic phases (Arc 13 / Phases 3-7).

This is NOT gamification - it models actual engineering practice: a
running record of Symptom / Evidence / Hypothesis / Diagnosis / Repair /
Verification / Measured Effect, one entry per fault the learner has
actually worked through. The learner writes every field themselves;
nothing here is auto-filled with the "right" diagnosis.

Modes via config["mode"]:
    "log"    - append-only list of ledger entries the learner adds one
               at a time (min_entries enforced for completion).
    "review" - read-only: renders every entry recorded so far in this
               mission (by instance_id), for the final-review phase.

Free-text fields are ALWAYS acknowledged neutrally ("Entry recorded.") -
never "Correct"/"Exactly"/"Not quite", since these are ungraded
engineering reflections, not graded questions.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking

_NAMESPACE = "atlasledger"
_FIELDS = ("symptom", "evidence", "hypothesis", "diagnosis", "repair", "verification", "measured_effect")
_LABELS = {
    "symptom": "Symptom", "evidence": "Evidence", "hypothesis": "Hypothesis",
    "diagnosis": "Diagnosis", "repair": "Repair", "verification": "Verification",
    "measured_effect": "Measured Effect",
}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("atlas_ledger_instances", {})
    return all_instances.setdefault(instance_id, {"entries": []})


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "log")
    if mode == "log":
        _render_log(instance_id, config)
    elif mode == "review":
        _render_review(instance_id, config)
    else:
        st.error(f"Unknown atlas_repair_ledger mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("atlas_ledger_instances", {}).get(instance_id, {})
    if state.get("_mode") == "review":
        return True
    min_entries = state.get("_min_entries", 1)
    return len(state.get("entries", [])) >= min_entries


def _render_log(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📓 ATLAS Repair Ledger")
    state = _state(instance_id)
    state["_mode"] = "log"
    state["_min_entries"] = config.get("min_entries", 1)
    title = config.get("title", "Record this fault's real diagnostic reasoning below.")
    st.caption(title)

    for i, entry in enumerate(state["entries"]):
        with st.expander(f"Entry {i + 1}: {entry.get('symptom', '')[:60] or '(untitled)'}", expanded=False):
            for f in _FIELDS:
                st.markdown(f"**{_LABELS[f]}:** {entry.get(f, '')}")

    st.markdown("**New entry:**")
    key = f"{_NAMESPACE}_{instance_id}"
    # A fresh widget "generation" per entry submitted - the ONLY Streamlit-safe
    # way to reset a text_area's displayed value, since writing directly to
    # st.session_state[widget_key] after that widget has already been
    # instantiated this run raises StreamlitAPIException.
    generation = state.get("_generation", 0)
    values = {}
    for f in _FIELDS:
        values[f] = st.text_area(_LABELS[f], key=f"{key}_{f}_{generation}", height=68)

    if st.button("Add entry to ledger", key=f"{key}_add_{generation}"):
        if all(not v.strip() for v in values.values()):
            st.warning("Write at least one field before adding this entry.")
        else:
            state["entries"].append(dict(values))
            state["_generation"] = generation + 1
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Entry recorded.")
            st.rerun()

    st.caption(f"{len(state['entries'])} entr{'y' if len(state['entries']) == 1 else 'ies'} recorded so far.")


def _render_review(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📓 ATLAS Repair Ledger — Full Record")
    state = _state(instance_id)
    state["_mode"] = "review"
    source_instance = config.get("source_instance_id", instance_id)
    source = st.session_state.get("atlas_ledger_instances", {}).get(source_instance, {"entries": []})
    entries = source.get("entries", [])
    if not entries:
        st.info("No ledger entries have been recorded yet.")
        return
    for i, entry in enumerate(entries):
        with st.expander(f"Entry {i + 1}: {entry.get('symptom', '')[:60] or '(untitled)'}", expanded=False):
            for f in _FIELDS:
                st.markdown(f"**{_LABELS[f]}:** {entry.get(f, '')}")
