"""State Machine Explorer: the Arc 2 engine for Experience 2.10 and its
integration challenge.

    door_controller    - the minimal LOCKED/UNLOCKED synthesis: current
                         state + input -> next state, with an interactive
                         state graph.
    safety_controller  - the Arc 2 mastery challenge: combinational logic
                         (door_closed AND armed) OR override, composed
                         with a clocked, resettable "armed" state, then
                         deliberately broken and handed back for
                         diagnosis and repair.

    Arc 2 experience 2.10 (+ its integration challenge)
          v
    components.computer_architecture.logic_model - pure transition/logic
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.logic_model import (
    door_transition, flipflop_next, safety_activate, safety_controller_truth_table,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "door_controller")
    renderer = {"door_controller": _render_door_controller, "safety_controller": _render_safety_controller}.get(mode)
    if renderer is None:
        st.error(f"Unknown state_machine_explorer mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "statemachine")


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, "statemachine")


def _render_state_graph(current: str) -> None:
    locked_marker = "●" if current == "LOCKED" else "○"
    unlocked_marker = "●" if current == "UNLOCKED" else "○"
    st.code(
        f"  [{locked_marker} LOCKED] --unlock--> [{unlocked_marker} UNLOCKED]\n"
        f"  [{locked_marker} LOCKED] <--close--- [{unlocked_marker} UNLOCKED]\n"
        f"  (reset always returns to LOCKED from either state)",
        language=None,
    )
    st.caption(f"Current state: **{current}** (filled marker ● above)")


def _render_door_controller(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🚪 What State Are We In?")
    key = f"statemachine_{instance_id}_door"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "This door has exactly two states: LOCKED and UNLOCKED. The SAME action can do different things depending on which state you're already in. "
            "Predict the next state before each action, then apply it.",
            why="This is state, made concrete: not just \"what the machine remembers\" in the abstract, but a specific, nameable condition that determines what happens next.",
        )
    st.session_state[key] = True

    state = st.session_state.get(f"{key}_state", "LOCKED")
    _render_state_graph(state)

    available = {"LOCKED": ["unlock", "reset"], "UNLOCKED": ["close", "reset"]}[state]
    action = st.radio("Choose an action", available, key=f"{key}_action")
    predicted = st.selectbox("Predict the next state", ["LOCKED", "UNLOCKED"], key=f"{key}_predicted", index=None, placeholder="Pick one")

    if st.button("Apply action", key=f"{key}_apply"):
        if predicted is None:
            st.info("Make your prediction above first - that's the point of applying it.")
        else:
            result = door_transition(state, action)
            history = st.session_state.setdefault(f"{key}_history", [])
            history.append(result)
            st.session_state[f"{key}_state"] = result["next_state"]
            st.session_state[f"{key}_last_prediction_ok"] = (predicted == result["next_state"])
            st.rerun()

    if st.session_state.get(f"{key}_history"):
        # Applying at least one action WITH a committed prediction is the
        # required interaction - the door's starting LOCKED state
        # rendering is not.
        _mark(instance_id)

        last = st.session_state[f"{key}_history"][-1]
        st.info(f"Applied `{last['action']}` while in {last['current_state']} → next state is **{last['next_state']}**.")
        ok = st.session_state.get(f"{key}_last_prediction_ok")
        if ok is True:
            guidance_panel.render_observation("Prediction matched.")
        elif ok is False:
            guidance_panel.render_think_again("Prediction didn't match - re-check the state graph above for this exact (state, action) pair.")

        st.divider()
        st.markdown("**Full history**")
        lines = [f"{i + 1}. {h['current_state']} --{h['action']}--> {h['next_state']}" for i, h in enumerate(st.session_state[f"{key}_history"])]
        st.code("\n".join(lines), language=None)

    if config.get("show_invalid_action", True):
        st.divider()
        st.caption("Try `unlock` while already UNLOCKED, or `close` while already LOCKED - available actions above are already restricted per state, since those actions genuinely don't apply there.")


def _render_safety_controller(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🛡️ Build the Safety Controller")
    key = f"statemachine_{instance_id}_safety"
    stage = config.get("stage", "build")
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Requirement: the machine activates when (door is closed AND the system is armed) OR an emergency override is triggered. "
            "\"Armed\" is not a plain input - it's stored state, toggled by a clock tick, and clearable by reset.",
            why="This combines everything Arc 2 built: Boolean composition, a clocked/resettable stored bit, and a truth table used as a specification to check against.",
        )
    st.session_state[key] = True

    armed = st.session_state.get(f"{key}_armed", 0)

    st.markdown("**Stored state: armed**")
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("⬆️ Toggle armed (clock edge)", key=f"{key}_toggle"):
            st.session_state[f"{key}_armed"] = flipflop_next(armed, 1 - armed, clock_edge=True, reset=False)
            st.session_state[f"{key}_acted"] = True
            st.rerun()
    with col2:
        if st.button("🔁 Reset armed → 0", key=f"{key}_resetbtn"):
            st.session_state[f"{key}_armed"] = flipflop_next(armed, 0, clock_edge=False, reset=True)
            st.session_state[f"{key}_acted"] = True
            st.rerun()
    with col3:
        st.metric("Armed (stored)", armed)

    touch = interaction_tracking.make_touch_callback(f"{key}_inputs")
    door_closed = int(st.checkbox("Door closed", key=f"{key}_door", on_change=touch))
    override = int(st.checkbox("Emergency override", key=f"{key}_override", on_change=touch))

    bug = "none"
    if stage in ("break", "diagnose_repair"):
        bug = config.get("bug", "wrong_gate")

    activate = safety_activate(door_closed, st.session_state.get(f"{key}_armed", 0), override, bug=bug)
    expected = safety_activate(door_closed, st.session_state.get(f"{key}_armed", 0), override, bug="none")

    st.markdown("**Live result**")
    st.code(f"door_closed={door_closed}, armed={st.session_state.get(f'{key}_armed', 0)}, override={override}\nactivate = {activate}", language=None)
    if activate:
        st.success("🟢 ACTIVATED")
    else:
        st.error("🔴 not activated")

    if stage == "build":
        st.divider()
        st.markdown("**Verify against the full specification**")
        rows = safety_controller_truth_table(bug="none")
        lines = [f"door={r['door_closed']} armed={r['armed']} override={r['override']} → activate={r['activate']}" for r in rows]
        st.code("\n".join(lines), language=None)
        guidance_panel.render_explanation("This table is the requirement itself, made checkable - every row it predicts should match what you observe above for the same three inputs.")

    if stage in ("break", "diagnose_repair"):
        st.divider()
        st.markdown("**⚠️ Something is wrong with this controller.**")
        if activate != expected:
            guidance_panel.render_think_again(f"For this exact input combination, the specification says activate should be {expected}, but this controller produced {activate}.")
        st.markdown("**Diagnose it: compare the full behavior against the specification**")
        rows = safety_controller_truth_table(bug=bug)
        mismatches = [r for r in rows if r["activate"] != r["expected"]]
        lines = [f"door={r['door_closed']} armed={r['armed']} override={r['override']} → got={r['activate']}, expected={r['expected']}" + ("   <-- MISMATCH" if r['activate'] != r['expected'] else "") for r in rows]
        st.code("\n".join(lines), language=None)
        st.caption(f"{len(mismatches)} of {len(rows)} rows disagree with the specification.")

        diagnosis = st.selectbox(
            "What's actually wrong?",
            [
                "The AND between door_closed and armed was replaced with OR",
                "The emergency override was never connected to the output",
                "The armed input is being ignored entirely",
                "Nothing is wrong",
            ],
            key=f"{key}_diagnosis", index=None, placeholder="Pick a diagnosis",
        )
        bug_to_diagnosis = {
            "wrong_gate": "The AND between door_closed and armed was replaced with OR",
            "ignored_override": "The emergency override was never connected to the output",
            "stuck_armed": "The armed input is being ignored entirely",
        }
        if diagnosis is not None:
            correct_diagnosis = bug_to_diagnosis.get(bug, "Nothing is wrong")
            if diagnosis == correct_diagnosis:
                st.success("Correct diagnosis - repaired below.")
                st.session_state[f"{key}_diagnosed"] = True
            else:
                st.error("Not quite - re-check which specific rows mismatch and under which inputs.")

        if st.session_state.get(f"{key}_diagnosed"):
            st.divider()
            st.markdown("**Repaired controller (bug removed)**")
            fixed_rows = safety_controller_truth_table(bug="none")
            all_match = all(r["activate"] == r["expected"] for r in fixed_rows)
            if all_match:
                st.success("✅ Repaired: every row now matches the specification exactly.")

    # Required interaction, by stage: "build" is operating the controller
    # (toggling inputs or the armed control) at least once; "break" /
    # "diagnose_repair" is submitting a diagnosis - reading the starting,
    # all-off configuration is not evidence of either.
    if stage == "build":
        if interaction_tracking.was_touched(f"{key}_inputs") or st.session_state.get(f"{key}_acted"):
            _mark(instance_id)
    else:
        if st.session_state.get(f"{key}_diagnosis") is not None:
            _mark(instance_id)
