"""ML-002 "Teach the Machine": training examples -> model -> prediction,
made into something the learner directly manipulates.

The "model" here is deliberately the simplest possible honest thing: an
average-score threshold computed from whichever training examples the
learner selects. It is NOT any named ML algorithm (no regression, no
decision tree, no k-NN) - just "average of the examples you gave it" -
exactly enough to make "training changes the model, which changes
predictions" concrete without teaching an algorithm ahead of schedule.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel

_STUDENTS: list[dict[str, Any]] = [
    {"name": "Aria", "practice": 42, "score": 88, "study_hours": 9, "help_requests": 0, "needed_support": False},
    {"name": "Ben", "practice": 8, "score": 41, "study_hours": 2, "help_requests": 5, "needed_support": True},
    {"name": "Carla", "practice": 30, "score": 74, "study_hours": 6, "help_requests": 1, "needed_support": False},
    {"name": "Dev", "practice": 12, "score": 52, "study_hours": 3, "help_requests": 4, "needed_support": True},
    {"name": "Elin", "practice": 25, "score": 69, "study_hours": 5, "help_requests": 2, "needed_support": False},
    {"name": "Farid", "practice": 6, "score": 38, "study_hours": 1, "help_requests": 6, "needed_support": True},
]

_NEW_STUDENT = {"name": "New student", "practice": 14, "score": 64, "study_hours": 5, "help_requests": 2}


def _state(instance_id: str) -> dict[str, Any]:
    all_instances = st.session_state.setdefault("ml_teach_instances", {})
    return all_instances.setdefault(instance_id, {"selected": {s["name"] for s in _STUDENTS}, "trained": False})


def is_complete(instance_id: str) -> bool:
    return st.session_state.get("ml_teach_instances", {}).get(instance_id, {}).get("trained", False)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _state(instance_id)

    st.markdown("#### 🎓 The Platform's Existing Students")
    guidance_panel.render_task_intro(
        "Choose which students to teach the machine with, then press Teach.",
        why="The platform wants to flag NEW students who may need extra support, before they fall behind.",
    )

    for s in _STUDENTS:
        checked = s["name"] in state["selected"]
        new_checked = st.checkbox(
            f"**{s['name']}** — {s['practice']} attempts, {s['score']}% avg score, "
            f"{s['study_hours']}h studied, {s['help_requests']} help requests → "
            f"{'needed support' if s['needed_support'] else 'did not need support'}",
            value=checked, key=f"{instance_id}_pick_{s['name']}",
        )
        if new_checked:
            state["selected"].add(s["name"])
        else:
            state["selected"].discard(s["name"])

    if st.button("🧠 Teach", key=f"{instance_id}_teach", type="primary"):
        state["trained"] = True
        st.rerun()

    if not state["trained"]:
        return

    selected = [s for s in _STUDENTS if s["name"] in state["selected"]]
    if not selected:
        st.warning("Select at least one student to teach the machine with.")
        return

    supported = [s["score"] for s in selected if not s["needed_support"]]
    unsupported = [s["score"] for s in selected if s["needed_support"]]
    threshold = (sum(supported) / len(supported) + sum(unsupported) / len(unsupported)) / 2 if supported and unsupported else 60

    st.divider()
    st.markdown("#### 🧠 Model")
    st.info(f"Learned from {len(selected)} students. Internal parameter learned: **score threshold ≈ {threshold:.0f}%**.")
    st.caption("Parameters are internal values the model learns from data - here, just one number, learned from the examples above.")

    st.markdown("#### 🔮 Try It on a New Student")
    col1, col2 = st.columns(2)
    with col1:
        practice = st.number_input("Practice attempts", 0, 100, _NEW_STUDENT["practice"], key=f"{instance_id}_new_practice")
        score = st.number_input("Average quiz score (%)", 0, 100, _NEW_STUDENT["score"], key=f"{instance_id}_new_score")
    with col2:
        study_hours = st.number_input("Study time (hours)", 0, 40, _NEW_STUDENT["study_hours"], key=f"{instance_id}_new_study")
        help_requests = st.number_input("Help requests", 0, 20, _NEW_STUDENT["help_requests"], key=f"{instance_id}_new_help")

    if st.button("▶ Predict", key=f"{instance_id}_predict"):
        state["predicted"] = score < threshold
        st.rerun()

    if "predicted" in state:
        if state["predicted"]:
            st.error("**Likely to need support.**")
        else:
            st.success("**Not likely to need support.**")
        st.caption(
            "This is a prediction, not a certainty - it's the model's best guess based on the "
            "pattern in the examples it was taught with, nothing more."
        )
        guidance_panel.render_explanation(
            "Change which students you selected above and press Teach again - the threshold, "
            "and possibly the prediction, will change. That's the whole idea: training uses "
            "examples to learn the model; inference applies that learned model to a new input; "
            "the prediction is what it outputs."
        )
