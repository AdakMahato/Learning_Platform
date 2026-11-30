"""Mission 0.3 "Why So Many Steps?": Compiler Phase Pipeline and
Information Ladder (Part 14 visual systems #3 and #4). Also reused,
unchanged, by the Sandbox "Compiler Pipeline Explorer" tool.

Modes via config["mode"]:
    "overwhelm"      - Stage 0.3.1: the impossible one-step compiler.
    "decomposition"  - Stage 0.3.2: group responsibilities by phase.
    "phase_inspector" - Stage 0.3.4: interactive phase cards.
    "information_ladder" - Stage 0.3.5: click through representation rungs.
    "sorting_game"   - Stage 0.3.6: sort activities into phases (practice).
    "remove_phase"   - Stage 0.3.7: remove a phase, inspect consequences.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_model as m

_NAMESPACE = "cc_pipeline"

_RESPONSIBILITIES: tuple[dict[str, str], ...] = (
    {"text": "Recognize that '42' is a number", "phase": "lexical"},
    {"text": "Recognize that 'total' is an identifier", "phase": "lexical"},
    {"text": "Detect malformed syntax, like a missing closing parenthesis", "phase": "syntax"},
    {"text": "Determine that 'x + y' is one addition expression", "phase": "syntax"},
    {"text": "Identify that a variable was used before it was declared", "phase": "semantic"},
    {"text": "Check that an operation's operand types make sense", "phase": "semantic"},
    {"text": "Construct a uniform internal representation of the program", "phase": "ir"},
    {"text": "Translate a structural representation into three-address-style instructions", "phase": "ir"},
    {"text": "Improve a computation without changing its result", "phase": "optimization"},
    {"text": "Avoid recomputing a value that never changes", "phase": "optimization"},
    {"text": "Generate target instructions for a specific machine", "phase": "codegen"},
    {"text": "Decide which register holds which value", "phase": "codegen"},
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "overwhelm": _render_overwhelm,
        "decomposition": _render_decomposition,
        "phase_inspector": _render_phase_inspector,
        "information_ladder": _render_information_ladder,
        "sorting_game": _render_sorting_game,
        "remove_phase": _render_remove_phase,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_pipeline mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Stage 0.3.1: The Impossible One-Step Compiler --------------------------


def _render_overwhelm(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌀 The Impossible One-Step Compiler")
    st.markdown("Imagine a single mental model that must, all at once:")
    for r in ("identify language units", "understand structure", "determine meaning",
              "transform representations", "optimize", "generate target instructions"):
        st.markdown(f"- {r}")
    st.warning(
        "Try to hold all six of these in mind simultaneously while also tracking `x`, `y`, and `print` "
        "in the source program. This is exactly the kind of overwhelming single responsibility real "
        "compiler engineers refuse to build as one undivided task."
    )
    if st.button("I see why this doesn't scale as one responsibility", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Recognized the need for decomposition.")


# --- Stage 0.3.2: Problem Decomposition -------------------------------------


def _render_decomposition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_decomp_instances", {}).setdefault(
        instance_id, {"assigned": {}, "revealed": False}
    )
    st.markdown("#### 🧩 Problem Decomposition")
    st.caption("Group each responsibility by which broad phase it belongs to.")
    phase_labels = {p.id: p.name for p in m.PIPELINE}
    for i, r in enumerate(_RESPONSIBILITIES):
        key = f"{instance_id}_r{i}"
        choice = st.selectbox(r["text"], ["— choose a phase —"] + list(phase_labels.values()), key=key,
                               disabled=state["revealed"])
        state["assigned"][i] = choice

    all_assigned = all(v != "— choose a phase —" for v in state["assigned"].values()) and len(state["assigned"]) == len(_RESPONSIBILITIES)
    if not state["revealed"]:
        if st.button("Check my groupings", key=f"{instance_id}_check", disabled=not all_assigned):
            state["revealed"] = True
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    else:
        correct = 0
        for i, r in enumerate(_RESPONSIBILITIES):
            expected = phase_labels[r["phase"]]
            got = state["assigned"][i]
            if got == expected:
                correct += 1
                st.success(f"'{r['text']}' → {expected} ✓")
            else:
                st.warning(f"'{r['text']}' → you chose {got}, but this belongs to **{expected}**.")
        st.info(f"{correct}/{len(_RESPONSIBILITIES)} correctly grouped.")
    if is_complete(instance_id):
        st.caption("✓ Attempted the decomposition exercise.")


# --- Stage 0.3.4: Phase Inspector -------------------------------------------


def _render_phase_inspector(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔎 Phase Inspector")
    opened = st.session_state.setdefault(f"{_NAMESPACE}_inspector_instances", {}).setdefault(instance_id, set())
    for p in m.PIPELINE:
        with st.container(border=True):
            st.markdown(f"**{p.name}**")
            if st.button(f"Inspect {p.name}", key=f"{instance_id}_{p.id}"):
                opened.add(p.id)
            if p.id in opened:
                st.markdown(f"- **Input:** {p.input}")
                st.markdown(f"- **Output:** {p.output}")
                st.markdown(f"- **Responsibility:** {p.responsibility}")
                st.markdown(f"- **Example:** {p.example}")
                st.caption(f"Provides downstream: {', '.join(p.provides)}")
    if len(opened) == len(m.PIPELINE):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected every phase.")


# --- Stage 0.3.5: Information Ladder ----------------------------------------


def _ladder_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_ladder_instances", {}).setdefault(instance_id, {"rung": 0})


def _render_information_ladder(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _ladder_state(instance_id)
    rung = state["rung"]

    st.markdown("#### 🪜 Information Ladder")
    for i, r in enumerate(m.INFORMATION_LADDER):
        marker = "👉" if i == rung else ("✅" if i < rung else "⬜")
        st.markdown(f"{marker} **{r['label']}**")

    current = m.INFORMATION_LADDER[rung]
    with st.container(border=True):
        st.markdown(f"**{current['label']}**")
        st.markdown(f"*Unlocked by:* {current['unlocked_by']}")
        st.markdown(f"*Helps with:* {current['helps_with']}")

    b1, b2, b3 = st.columns(3)
    if b1.button("⬇ Down a rung", key=f"{instance_id}_down", disabled=rung == 0):
        state["rung"] = rung - 1
        st.rerun()
    if b2.button("Reset", key=f"{instance_id}_reset"):
        state["rung"] = 0
        st.rerun()
    if b3.button("⬆ Up a rung", key=f"{instance_id}_up", disabled=rung == len(m.INFORMATION_LADDER) - 1):
        state["rung"] = rung + 1
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if is_complete(instance_id):
        st.caption("✓ Climbed the full Information Ladder.")


# --- Stage 0.3.6: Phase Sorting Game (practice, not certifying) -------------


def _sorting_pool(instance_id: str) -> list[dict[str, str]]:
    key = f"{_NAMESPACE}_sorting_pool_{instance_id}"
    if key not in st.session_state:
        pool = list(_RESPONSIBILITIES)
        random.Random(instance_id).shuffle(pool)
        st.session_state[key] = pool
    return st.session_state[key]


def _render_sorting_game(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    pool = _sorting_pool(instance_id)
    state = st.session_state.setdefault(f"{_NAMESPACE}_sortgame_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🎮 Phase Sorting Game")
    st.caption("This is practice, not a certification gate - feedback explains the reasoning either way.")
    phase_labels = {p.id: p.name for p in m.PIPELINE}
    score = 0
    for i, r in enumerate(pool):
        key = f"{instance_id}_sg{i}"
        choice = st.selectbox(r["text"], ["— choose —"] + list(phase_labels.values()), key=key)
        if choice != "— choose —":
            state[i] = choice
            if choice == phase_labels[r["phase"]]:
                score += 1
                st.caption(f"✓ Correct — this is {phase_labels[r['phase']]} work.")
            else:
                st.caption(f"↺ Actually {phase_labels[r['phase']]} work: {r['text']}")
    if len(state) == len(pool):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info(f"Practice score: {score}/{len(pool)}. Feel free to keep exploring the reasoning above.")
    if is_complete(instance_id):
        st.caption("✓ Played the sorting game.")


# --- Stage 0.3.7: Remove-a-Phase Experiment ---------------------------------


def _render_remove_phase(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧨 Remove-a-Phase Experiment")
    phase_labels = {p.id: p.name for p in m.PIPELINE}
    removable = ["lexical", "semantic", "ir"]
    choice = st.selectbox("Remove which phase from the conceptual pipeline?",
                           ["— choose —"] + [phase_labels[i] for i in removable],
                           key=f"{instance_id}_removechoice")
    if choice != "— choose —":
        removed_id = next(i for i in removable if phase_labels[i] == choice)
        consequences = m.phase_removal_consequences(removed_id)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.markdown("**Updated pipeline:**")
        remaining = [p for p in m.PIPELINE if p.id != removed_id]
        st.code(" → ".join(p.name for p in remaining), language=None)
        st.error(f"**Information now unavailable:** {', '.join(consequences['lost_information'])}")
        if consequences["blocked_phases"]:
            blocked_names = [phase_labels[b] for b in consequences["blocked_phases"]]
            st.warning(f"**Downstream problem:** {', '.join(blocked_names)} can no longer do its job - it depends on information the removed phase used to provide.")
        else:
            st.info("No downstream phase in this pipeline directly required that information.")
    if is_complete(instance_id):
        st.caption("✓ Ran the phase-removal experiment.")
