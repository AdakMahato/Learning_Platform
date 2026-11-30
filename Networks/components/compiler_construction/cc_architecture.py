"""Mission 0.4 "Behind the Compiler": Front/Middle/Back Architecture
Explorer, Phase vs Pass, and the IR Meeting-Point visualization (Part 14
visual systems #5, #6, #7). Also reused by the Sandbox "Compiler
Architecture Builder" tool.

Modes via config["mode"]:
    "reveal"       - Stage 0.4.1: progressively reveal front/middle/back.
    "front_end"    - Stage 0.4.2.
    "middle_end"   - Stage 0.4.3.
    "back_end"     - Stage 0.4.4.
    "analysis_synthesis" - Stage 0.4.5.
    "phase_vs_pass" - Stage 0.4.6.
    "ir_meeting_point" - Stage 0.4.7: select a target, see generated code.
    "challenge"    - Stage 0.4.8: architecture challenge scenario.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_model as m

_NAMESPACE = "cc_architecture"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "reveal": _render_reveal,
        "front_end": lambda c: _render_end_section(c, "front"),
        "middle_end": lambda c: _render_end_section(c, "middle"),
        "back_end": lambda c: _render_end_section(c, "back"),
        "analysis_synthesis": _render_analysis_synthesis,
        "phase_vs_pass": _render_phase_vs_pass,
        "ir_meeting_point": _render_ir_meeting_point,
        "challenge": _render_challenge,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_architecture mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Stage 0.4.1: Compiler Architecture Reveal ------------------------------


def _render_reveal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    revealed = st.session_state.setdefault(f"{_NAMESPACE}_reveal_instances", {}).setdefault(instance_id, set())
    st.markdown("#### 🏗️ Compiler Architecture Reveal")
    st.markdown("SOURCE → **?** → TARGET")
    cols = st.columns(3)
    ends = ("front", "middle", "back")
    for col, end in zip(cols, ends):
        with col:
            if end in revealed:
                st.success(m.END_LABELS[end])
                st.caption(", ".join(p.name for p in m.phases_by_end(end)))
            else:
                if st.button(f"Reveal {m.END_LABELS[end]}", key=f"{instance_id}_{end}"):
                    revealed.add(end)
                    st.rerun()
    if len(revealed) == 3:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Revealed the full front/middle/back architecture.")


# --- Stages 0.4.2-0.4.4: Front / Middle / Back ------------------------------


def _render_end_section(config: dict[str, Any], end: str) -> None:
    instance_id = config.get("instance_id", "default")
    icon = {"front": "🔡", "middle": "🔄", "back": "🎯"}[end]
    st.markdown(f"#### {icon} {m.END_LABELS[end]}")
    st.markdown(f"**Core question:** {m.END_QUESTIONS[end]}")
    for p in m.phases_by_end(end):
        st.markdown(f"- **{p.name}** — {p.responsibility}")
    if end == "middle":
        st.caption("A relatively target-independent representation can be reused across multiple back ends - see the IR Meeting Point stage.")
    elif end == "back":
        st.caption("This is where register/resource decisions and real target instructions are produced.")
    if st.button(f"I understand the {m.END_LABELS[end]}'s role", key=f"{instance_id}_ack_{end}"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption(f"✓ {m.END_LABELS[end]} explored.")


# --- Stage 0.4.5: Analysis vs Synthesis --------------------------------------


def _render_analysis_synthesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_as_instances", {}).setdefault(instance_id, {})
    st.markdown("#### ⚖️ Analysis vs Synthesis")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**ANALYSIS**")
        st.caption("What properties does the program have?")
        for p in m.phases_by_activity("analysis"):
            st.markdown(f"- {p.name}")
    with c2:
        st.markdown("**SYNTHESIS**")
        st.caption("What representation should the compiler construct?")
        for p in m.phases_by_activity("synthesis"):
            st.markdown(f"- {p.name}")
    st.caption("Real compilers can mix these activities - this is a useful conceptual lens, not a rigid wall.")

    st.markdown("**Quick check:** classify Code Generation.")
    choice = st.radio("Code Generation is primarily:", ["Analysis", "Synthesis"], key=f"{instance_id}_quiz", index=None)
    if choice is not None:
        state["answered"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice == "Synthesis":
            st.success("Correct — it constructs a new representation (target instructions).")
        else:
            st.warning("Code Generation CONSTRUCTS target instructions, which makes it synthesis, not analysis.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished analysis from synthesis.")


# --- Stage 0.4.6: Phase vs Pass ----------------------------------------------


def _render_phase_vs_pass(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    seen = st.session_state.setdefault(f"{_NAMESPACE}_pvp_instances", {}).setdefault(instance_id, set())
    st.markdown("#### 🔁 Phase vs Pass")
    st.markdown("**Phase** = a conceptual responsibility. **Pass** = a concrete processing/traversal organization.")
    for ex in m.PHASE_VS_PASS_EXAMPLES:
        with st.container(border=True):
            st.markdown(f"**{ex['title']}**")
            st.caption(ex["description"])
            if st.button("Got it", key=f"{instance_id}_{ex['id']}"):
                seen.add(ex["id"])
            if ex["id"] in seen:
                st.info(f"Phases involved: {', '.join(ex['phases_involved'])}. Pass count in this example: {ex['pass_count']}.")
    st.warning("Not every compiler uses the same phase/pass arrangement - these are two illustrative examples, not a universal rule.")
    if len(seen) == len(m.PHASE_VS_PASS_EXAMPLES):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Distinguished phase from pass with two examples.")


# --- Stage 0.4.7: IR as a Meeting Point --------------------------------------


def _render_ir_meeting_point(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🕸️ IR as a Meeting Point")
    st.markdown("Source Language → **Front End** → **IR** ↙↘ Target A / Target B → Code A / Code B")
    target = st.radio("Select a target to generate code for:",
                       [t["label"] for t in m.IR_MEETING_POINT_TARGETS],
                       key=f"{instance_id}_target", index=None)
    if target is not None:
        chosen = next(t for t in m.IR_MEETING_POINT_TARGETS if t["label"] == target)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.code(chosen["code"], language=None)
        st.caption(
            "Notice the front end's work (recognizing structure and meaning) never had to be redone - "
            "only the back end changed to produce this target's instructions."
        )
    if is_complete(instance_id):
        st.caption("✓ Explored the IR meeting point with a real target selection.")


# --- Stage 0.4.8: Architecture Challenge --------------------------------------


def _render_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_challenge_instances", {}).setdefault(
        instance_id, {"selected": None, "explained": False}
    )
    st.markdown("#### 🎯 Architecture Challenge")
    st.markdown(f"**Scenario:** {m.ARCHITECTURE_CHALLENGE_SCENARIO}")
    choice = st.radio("Choose the best architecture:",
                       [o["label"] for o in m.ARCHITECTURE_CHALLENGE_OPTIONS],
                       key=f"{instance_id}_choice", index=None)
    explanation = st.text_area(
        "Explain your choice, mentioning front end reuse, IR, and target-specific back end where relevant.",
        key=f"{instance_id}_explain",
    )
    if choice is not None and st.button("Submit", key=f"{instance_id}_submit"):
        chosen = next(o for o in m.ARCHITECTURE_CHALLENGE_OPTIONS if o["label"] == choice)
        mentioned = [
            e for e in m.ARCHITECTURE_CHALLENGE_KEY_ELEMENTS
            if e.replace("_", " ").split()[0] in explanation.lower() or e in explanation.lower()
        ]
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if chosen["is_best"] and len(mentioned) >= 1:
            st.success("Correct architecture, and your explanation references real elements of the design.")
        elif chosen["is_best"]:
            st.warning("Correct architecture choice - but try to explicitly mention front-end reuse, the shared IR, and target-specific back ends in your explanation.")
        else:
            st.warning(f"A separate compiler per target duplicates the front end's work. The strongest choice reuses one front end and one IR across targets: {[o['label'] for o in m.ARCHITECTURE_CHALLENGE_OPTIONS if o['is_best']][0]}")
    if is_complete(instance_id):
        st.caption("✓ Completed the architecture challenge.")
