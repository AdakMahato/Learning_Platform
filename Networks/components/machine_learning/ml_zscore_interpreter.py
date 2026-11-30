"""ML-054 "What Does a Z-Score Actually Mean?": a generic, config-driven
multiple-choice interpretation checker for z-scores. Handles both
"what does this z mean" questions and "which of these observations is
relatively higher / closer to the mean" comparison questions with the
same mechanism - each is just a prompt with options and one correct
answer, revealed with an explanation after the learner checks.

Config:
    instance_id: str
    intro: optional str - a short caption shown once above all cases
    cases: [
        {
            "id": str,
            "prompt": str,
            "options": [str, ...],
            "correct_index": int,
            "explanation": str,   # shown after checking, right or wrong
        }, ...
    ]
"""

from __future__ import annotations

from typing import Any

import streamlit as st


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_zscore_interpreter_instances", {})
    return all_instances.setdefault(instance_id, {"correct": set()})


def is_complete(instance_id: str) -> bool:
    state = st.session_state.get("ml_zscore_interpreter_instances", {}).get(instance_id, {})
    return len(state.get("correct", set())) >= state.get("_total", 999)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    intro: str | None = config.get("intro")
    cases: list[dict[str, Any]] = config.get("cases", [])
    state = _state(instance_id)
    state["_total"] = len(cases)

    if intro:
        st.caption(intro)

    for case in cases:
        cid = case["id"]
        key = f"{instance_id}_{cid}"
        already_correct = cid in state["correct"]
        with st.container(border=True):
            st.markdown(case["prompt"])
            choice = st.radio(
                "Your answer:", case["options"], key=f"{key}_choice",
                index=None, disabled=already_correct,
            )
            if st.button("Check", key=f"{key}_check", disabled=already_correct or choice is None):
                if case["options"].index(choice) == case["correct_index"]:
                    state["correct"].add(cid)
                    st.rerun()
                else:
                    st.error("Not quite - re-read the scenario and try again.")
            if already_correct:
                st.success(f"Correct — {case['explanation']}")

    if is_complete(instance_id):
        st.success(f"All {len(cases)} interpretations correct - a z-score tells you a location relative to the mean, measured in standard-deviation units, nothing more.")
