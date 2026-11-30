"""Mission 0.6 "Welcome to the Compiler Foundry": integrates Arc 0 and
finalizes the Compiler Forge Project map (Part 14 visual system #10) plus
the Compiler Incident Log.

Modes via config["mode"]:
    "return_program"    - Stage 0.6.1: return to the original program.
    "build_map"         - Stage 0.6.2: construct the conceptual compiler
                           map by ordering the phases (real construction,
                           not a pre-given list).
    "trace_walkthrough" - Stage 0.6.3: complete guided source-to-machine walk.
    "why_lexical_next"  - Stage 0.6.4: motivate lexical analysis as next.
    "forge_init"        - Stage 0.6.5: finalize Forge Project architecture.
    "incident_log"      - Stage 0.6.6: record Incident #001.
    "integrated_challenge" - Stage 0.6.7: mixed low-stakes assessment.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_forge_state as forge
from components.compiler_construction import cc_model as m

_NAMESPACE = "cc_forge_integration"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "return_program": _render_return_program,
        "build_map": _render_build_map,
        "trace_walkthrough": _render_trace_walkthrough,
        "why_lexical_next": _render_why_lexical_next,
        "forge_init": _render_forge_init,
        "incident_log": _render_incident_log,
        "integrated_challenge": _render_integrated_challenge,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_forge_integration mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Stage 0.6.1: Return to the Original Program -----------------------------


def _render_return_program(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔁 Return to the Original Program")
    st.code(m.PRIMARY_EXAMPLE, language="c")
    st.markdown("You now know what happens to this program on its way from source to a target-oriented form.")
    if st.button("Reveal the broad compiler map", key=f"{instance_id}_reveal"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.markdown(" → ".join(p.name for p in m.PIPELINE))
        st.caption("✓ Returned to the original mystery with the full map now in view.")


# --- Stage 0.6.2: Build the Compiler Map (real construction) ---------------


def _build_map_state(instance_id: str) -> dict[str, Any]:
    key = f"{_NAMESPACE}_buildmap_instances"
    if instance_id not in st.session_state.setdefault(key, {}):
        shuffled = list(m.PHASE_ORDER)
        random.Random(instance_id).shuffle(shuffled)
        st.session_state[key][instance_id] = {"order": shuffled, "checked": False}
    return st.session_state[key][instance_id]


def _render_build_map(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _build_map_state(instance_id)
    st.markdown("#### 🗺️ Build the Compiler Map")
    st.caption("Use the arrows to put the phases in the correct pipeline order.")
    order: list[str] = state["order"]
    for i, pid in enumerate(order):
        c1, c2, c3 = st.columns([5, 1, 1])
        c1.markdown(f"{i + 1}. **{m.PHASE_BY_ID[pid].name}**")
        if c2.button("⬆", key=f"{instance_id}_up_{i}", disabled=i == 0):
            order[i - 1], order[i] = order[i], order[i - 1]
            st.rerun()
        if c3.button("⬇", key=f"{instance_id}_down_{i}", disabled=i == len(order) - 1):
            order[i + 1], order[i] = order[i], order[i + 1]
            st.rerun()

    if st.button("Check my order", key=f"{instance_id}_check"):
        state["checked"] = True
        is_correct = tuple(order) == m.PHASE_ORDER
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if is_correct:
            forge.set_conceptual_map(list(order))
            st.success("Correct pipeline order! Recorded in your Compiler Forge Project.")
        else:
            st.warning("Not quite the right order yet - keep reordering with the arrows and check again.")
    st.info("This is still the CONCEPTUAL map - later arcs will show that not every real implementation uses exactly this sequence.")
    if is_complete(instance_id):
        st.caption("✓ Attempted the compiler map construction.")


# --- Stage 0.6.3: Source-to-Machine Trace ------------------------------------


def _walk_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_walk_instances", {}).setdefault(instance_id, {"i": 0})


_NOT_YET_LEARNED = {
    "lexical": "exactly how characters are grouped into tokens (regular expressions, DFAs - a later arc).",
    "syntax": "exactly how structure is determined from tokens (grammars, parsing algorithms - a later arc).",
    "semantic": "the detailed rules for type checking and scope (a later arc).",
    "ir": "the exact shape of a real intermediate representation (a later arc).",
    "optimization": "specific optimization algorithms (a later arc).",
    "codegen": "register allocation and instruction selection in detail (a later arc).",
}


def _render_trace_walkthrough(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _walk_state(instance_id)
    i = state["i"]
    phase = m.PIPELINE[i]

    st.markdown("#### 🚶 Source-to-Machine Trace")
    st.progress((i + 1) / len(m.PIPELINE))
    with st.container(border=True):
        st.markdown(f"**{i + 1}. {phase.name}**")
        st.markdown(f"- Input: {phase.input}")
        st.markdown(f"- Output: {phase.output}")
        st.markdown(f"- Purpose: {phase.responsibility}")
        st.caption(f"Not yet learned in detail: {_NOT_YET_LEARNED[phase.id]}")

    b1, b2 = st.columns(2)
    if b1.button("⬅ Previous", key=f"{instance_id}_prev", disabled=i == 0):
        state["i"] = i - 1
        st.rerun()
    if b2.button("Next ➡", key=f"{instance_id}_walk_next", disabled=i == len(m.PIPELINE) - 1):
        state["i"] = i + 1
        st.rerun()
    if i == len(m.PIPELINE) - 1:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Completed the guided source-to-machine walkthrough.")


# --- Stage 0.6.4: Why Lexical Analysis Comes Next ---------------------------


def _render_why_lexical_next(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➡️ Why Lexical Analysis Comes Next")
    st.markdown("**What must happen before later compiler stages can reason about meaningful source units?**")
    choice = st.radio(
        "Your answer",
        [
            "The characters must first be grouped into recognizable units (tokens) before structure can be analyzed.",
            "Nothing - structure can be analyzed directly from raw characters.",
        ],
        key=f"{instance_id}_choice", index=None,
    )
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("The characters"):
            st.success("Exactly - before anything else, the raw characters need to become tokens. That's Arc 1's job, not this course's.")
        else:
            st.warning("Structure (syntax) is defined over TOKENS, not raw characters - tokens have to exist first.")
    if is_complete(instance_id):
        st.caption("✓ Motivated lexical analysis as the next step.")


# --- Stage 0.6.5: Compiler Forge Initialization (finalize) ------------------


def _render_forge_init(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📁 Compiler Forge Initialization")
    project = forge.ensure_project()
    front = [p.id for p in m.phases_by_end("front")]
    middle = [p.id for p in m.phases_by_end("middle")]
    back = [p.id for p in m.phases_by_end("back")]
    forge.set_architecture_grouping(front, middle, back)
    if not project["architecture"]["pipeline"]:
        forge.set_conceptual_map(list(m.PHASE_ORDER))
    forge.set_arc_status("Arc 0 complete")
    forge.record_checkpoint("arc0_foundation", "Established the conceptual foundation of compiler construction across all of Arc 0.")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    project = forge.ensure_project()
    st.success("Compiler Forge Project finalized for Arc 0.")
    st.json(project)
    if is_complete(instance_id):
        st.caption("✓ Forge Project holds a complete Arc 0 architecture map.")


# --- Stage 0.6.6: Incident Log -----------------------------------------------


def _render_incident_log(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 Incident #001 — The Black-Box Compiler")
    with st.form(key=f"{instance_id}_form"):
        assumption = st.text_input("Initial assumption", value="The compiler just reshapes text into a different-looking form.")
        evidence = st.text_input("Observed evidence", value="The same program appeared as tokens, three-address code, and target instructions - each requiring real analysis to produce.")
        diagnosis = st.text_input("Diagnosis", value="A compiler must recognize structure and meaning, not just reformat characters.")
        takeaway = st.text_input("Learning takeaway", value="Compilation is a meaning-preserving transformation across representations, driven by real analysis and synthesis.")
        submitted = st.form_submit_button("File Incident #001")
    if submitted and all([assumption.strip(), evidence.strip(), diagnosis.strip(), takeaway.strip()]):
        forge.record_incident("incident_001", "The Black-Box Compiler", assumption, evidence, diagnosis, takeaway)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Incident #001 filed in the Compiler Incident Log.")
    if is_complete(instance_id):
        st.caption("✓ Incident #001 recorded.")


# --- Stage 0.6.7: Integrated Arc Challenge -----------------------------------


def _render_integrated_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_challenge_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🏁 Integrated Arc Challenge")
    st.caption("A mixed, low-stakes check across everything Arc 0 covered - not a long MCQ-only exam.")
    correct_count = 0
    for item in m.INTEGRATED_CHALLENGE_ITEMS:
        st.markdown(f"**{item.prompt}**")
        key = f"{instance_id}_{item.id}"
        choice = st.radio("Your answer", list(item.options), key=key, index=None, label_visibility="collapsed")
        if choice is not None:
            state[item.id] = choice
            if choice == item.correct:
                correct_count += 1
                st.success("Correct.")
            else:
                st.warning(f"Not quite — the correct answer is: {item.correct}")
        st.divider()
    if len(state) == len(m.INTEGRATED_CHALLENGE_ITEMS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.record_checkpoint("arc0_integrated_challenge", f"Completed the Arc 0 integrated challenge ({correct_count}/{len(m.INTEGRATED_CHALLENGE_ITEMS)}).")
        st.info(f"Completed: {correct_count}/{len(m.INTEGRATED_CHALLENGE_ITEMS)}. This is formative practice, not a certifying exam.")
    if is_complete(instance_id):
        st.caption("✓ Completed the integrated Arc 0 challenge.")
