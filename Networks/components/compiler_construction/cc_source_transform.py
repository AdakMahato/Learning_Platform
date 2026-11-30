"""Mission 0.1 "The Strange Program": the Source Transformation Explorer
(Part 14 visual system #1) plus the mission's structured understanding
check and artifact-initialization stage.

Modes via config["mode"]:
    "source_inspect"     - Stage 0.1.2: select a token in the primary
                            example and see its plain-language role.
    "representations"    - Stage 0.1.3: three simplified, explicitly-
                            labeled representations of the same program.
    "predict_change"     - Stage 0.1.4: guided predictive questions about
                            what changed between representations.
    "black_box"          - Stage 0.1.6: SOURCE -> COMPILER -> TARGET box
                            with a state-driven "Open the Compiler" toggle.
    "trace"              - Stage 0.1.7: step through source -> analysis ->
                            IR -> transformation -> target-oriented form.
    "understanding_check" - Stage 0.1.8: structured claim+evidence task,
                            never plain free-text-only grading.
    "artifact_init"       - Stage 0.1.9: initialize the Compiler Forge
                            Project with this mission's findings.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_forge_state as forge
from components.compiler_construction import cc_model as m

_NAMESPACE = "cc_source_transform"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "source_inspect": _render_source_inspect,
        "representations": _render_representations,
        "predict_change": _render_predict_change,
        "black_box": _render_black_box,
        "trace": _render_trace,
        "understanding_check": _render_understanding_check,
        "artifact_init": _render_artifact_init,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_source_transform mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Stage 0.1.2: Source Inspection -----------------------------------------


def _render_source_inspect(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔍 Source Inspection")
    st.markdown("A small ForgeLang program has arrived at the Foundry:")
    st.code(m.PRIMARY_EXAMPLE, language="c")
    st.markdown(
        "This text is not just a blob of characters - it contains **structured information**. "
        "Select a piece below to see what it represents."
    )
    labels = [f"{i + 1}. `{t['text']}`" for i, t in enumerate(m.PRIMARY_EXAMPLE_TOKENS)]
    choice = st.selectbox("Select a piece of the program", ["— choose —"] + labels, key=f"{instance_id}_pick")
    if choice != "— choose —":
        idx = labels.index(choice)
        token = m.PRIMARY_EXAMPLE_TOKENS[idx]
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info(f"**`{token['text']}`** — {token['role']}")

    seen = st.session_state.setdefault(f"{_NAMESPACE}_seen_instances", {}).setdefault(instance_id, set())
    if choice != "— choose —":
        seen.add(choice)
    st.caption(f"Inspected {len(seen)} of {len(labels)} pieces.")
    if is_complete(instance_id):
        st.caption("✓ You've established that this text contains structured, distinguishable pieces.")


# --- Stage 0.1.3: Representation Evidence -----------------------------------


def _render_representations(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧾 Representation Evidence")
    st.warning(
        "The three panels below are **simplified educational representations** - not a claim "
        "that every real compiler produces exactly these forms."
    )
    tabs = st.tabs(["Representation A", "Representation B", "Representation C"])
    with tabs[0]:
        st.caption("A simplified token-stream style representation.")
        st.code(m.REPRESENTATION_A_TOKEN_STREAM, language=None)
    with tabs[1]:
        st.caption("A simplified three-address-code style representation.")
        st.code(m.REPRESENTATION_B_THREE_ADDRESS, language=None)
    with tabs[2]:
        st.caption("A simplified target-oriented representation.")
        st.code(m.REPRESENTATION_C_TARGET_ORIENTED, language=None)

    if st.button("I've compared all three to the source", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Compared three representations of the same program.")


# --- Stage 0.1.4: What Changed? ---------------------------------------------


_PREDICT_QUESTIONS: tuple[dict[str, Any], ...] = (
    {"id": "q_source_changed", "q": "Did the source program itself change?",
     "options": ["Yes, permanently", "No, it stayed available/unchanged"], "correct": 1,
     "explanation": "The original source is still the source - the representations are additional views, not replacements."},
    {"id": "q_explicit", "q": "Did some details become more explicit (e.g. exact operations) in the later representations?",
     "options": ["Yes", "No"], "correct": 0,
     "explanation": "Representation C spells out LOAD/ADD/PRINT explicitly - detail that was implicit in the source's `print(x + y)`."},
    {"id": "q_human_readable", "q": "Did some human-readable details (like the names 'x' and 'y') disappear in the more target-oriented form?",
     "options": ["Yes", "No"], "correct": 0,
     "explanation": "By representation C, x and y are used as raw locations rather than named identifiers - names are a human convenience, not something a target machine needs."},
    {"id": "q_machine_oriented", "q": "Did machine-oriented details (like explicit LOAD/ADD instructions) appear that weren't in the source?",
     "options": ["Yes", "No"], "correct": 0,
     "explanation": "The source never mentioned LOAD or ADD - those appeared because a transformation process added them."},
    {"id": "q_different_programs", "q": "Are these necessarily different programs, in the sense of computing different things?",
     "options": ["Yes, they compute different results", "No, they represent the same computation, just differently"], "correct": 1,
     "explanation": "Same meaning, different representations - that's the entire point of the transformation."},
)


def _render_predict_change(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_predict_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🤔 What Changed?")
    answered = 0
    for q in _PREDICT_QUESTIONS:
        st.markdown(f"**{q['q']}**")
        key = f"{instance_id}_{q['id']}"
        choice = st.radio("Your answer", q["options"], key=key, index=None, label_visibility="collapsed")
        if choice is not None:
            answered += 1
            is_right = q["options"].index(choice) == q["correct"]
            if is_right:
                st.success(q["explanation"])
            else:
                st.warning(f"Not quite - {q['explanation']}")
        st.divider()
    if answered == len(_PREDICT_QUESTIONS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Reasoned through what changes and what doesn't across representations.")


# --- Stage 0.1.6: Black Box / Open View -------------------------------------


def _black_box_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_box_instances", {}).setdefault(instance_id, {"open": False})


def _render_black_box(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _black_box_state(instance_id)

    st.markdown("#### 📦 Black Box / Open View")
    st.markdown("**SOURCE** → **COMPILER** → **TARGET**")

    if not state["open"]:
        with st.container(border=True):
            st.markdown("🔒 **COMPILER** (closed)")
            st.caption("From the outside, the compiler is just a box that turns source into target.")
        if st.button("🔓 Open the Compiler", key=f"{instance_id}_open"):
            state["open"] = True
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    else:
        with st.container(border=True):
            st.markdown("🔓 **COMPILER** (open)")
            st.markdown("Inside, broad internal responsibilities are already at work:")
            for p in m.PIPELINE:
                st.markdown(f"- **{p.name}** — {p.responsibility}")
            st.caption("You'll open each of these responsibilities one at a time in later missions.")
        if st.button("🔒 Close the Compiler", key=f"{instance_id}_close"):
            state["open"] = False
            st.rerun()

    if is_complete(instance_id):
        st.caption("✓ Looked inside the compiler box.")


# --- Stage 0.1.7: High-Level Transformation Trace ---------------------------


_TRACE_STEPS: tuple[dict[str, str], ...] = (
    {"id": "source", "label": "Source", "explanation": "The original ForgeLang text, exactly as written."},
    {"id": "analysis", "label": "Analysis", "explanation": "The source is examined to determine its structure and meaning."},
    {"id": "ir", "label": "Internal Representation", "explanation": "A uniform internal form captures what was learned, independent of any one target."},
    {"id": "transformation", "label": "Transformation", "explanation": "The internal representation may be improved or reshaped."},
    {"id": "target_oriented", "label": "Target-Oriented Representation", "explanation": "A form suited to actually being executed on a specific target."},
)


def _trace_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_trace_instances", {}).setdefault(instance_id, {"step": 0})


def _render_trace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _trace_state(instance_id)
    step = state["step"]

    st.markdown("#### 🪜 High-Level Transformation Trace")
    cols = st.columns(len(_TRACE_STEPS))
    for i, (col, s) in enumerate(zip(cols, _TRACE_STEPS)):
        marker = "🔵" if i == step else ("✅" if i < step else "⚪")
        col.markdown(f"{marker}\n\n**{s['label']}**")

    current = _TRACE_STEPS[step]
    st.info(f"**{current['label']}**: {current['explanation']}")

    b1, b2, b3 = st.columns(3)
    if b1.button("⬅ Previous", key=f"{instance_id}_prev", disabled=step == 0):
        state["step"] = max(0, step - 1)
        st.rerun()
    if b2.button("Reset", key=f"{instance_id}_reset"):
        state["step"] = 0
        st.rerun()
    if b3.button("Next ➡", key=f"{instance_id}_trace_next", disabled=step == len(_TRACE_STEPS) - 1):
        state["step"] = min(len(_TRACE_STEPS) - 1, step + 1)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if is_complete(instance_id):
        st.caption("✓ Walked the full source-to-target conceptual trace.")


# --- Stage 0.1.8: Understanding Check ---------------------------------------


def _uc_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_uc_instances", {}).setdefault(
        instance_id, {"claims": set(), "evidence": set(), "revealed": False}
    )


def _render_understanding_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _uc_state(instance_id)

    st.markdown("#### 🧠 Understanding Check")
    st.markdown(f"**\"{m.UNDERSTANDING_CHECK_CLAIM}\"**")
    st.caption("Select every key claim that correctly completes this sentence.")
    for c in m.UNDERSTANDING_CHECK_KEY_CLAIMS:
        checked = st.checkbox(c["text"], key=f"{instance_id}_claim_{c['id']}",
                               value=c["id"] in state["claims"], disabled=state["revealed"])
        if checked:
            state["claims"].add(c["id"])
        else:
            state["claims"].discard(c["id"])

    st.caption("Now select the evidence from this mission that supports your claim(s).")
    for e in m.UNDERSTANDING_CHECK_EVIDENCE:
        checked = st.checkbox(e["text"], key=f"{instance_id}_ev_{e['id']}",
                               value=e["id"] in state["evidence"], disabled=state["revealed"])
        if checked:
            state["evidence"].add(e["id"])
        else:
            state["evidence"].discard(e["id"])

    explanation = st.text_area("Optional: explain in your own words", key=f"{instance_id}_explain",
                                disabled=state["revealed"])

    if not state["revealed"]:
        if st.button("Check my reasoning", key=f"{instance_id}_check"):
            state["revealed"] = True
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
    else:
        correct_claims = {c["id"] for c in m.UNDERSTANDING_CHECK_KEY_CLAIMS if c["is_key"]}
        correct_evidence = {e["id"] for e in m.UNDERSTANDING_CHECK_EVIDENCE if e["is_evidence"]}
        claims_ok = state["claims"] == correct_claims
        evidence_ok = state["evidence"] == correct_evidence
        if claims_ok and evidence_ok:
            st.success(
                "Correct. A compiler must recognize structure and meaning (not just reshape text), and its "
                "output must serve a real purpose on a target - both claims are supported by what you saw "
                "in this mission's representations."
            )
        else:
            st.warning(
                "Not quite complete - review which claims are truly KEY (not just surface-level) and which "
                "evidence actually demonstrates them, then continue to the next stage."
            )

    if is_complete(instance_id):
        st.caption("✓ Completed the structured reasoning task.")


# --- Stage 0.1.9: Artifact Update --------------------------------------------


def _render_artifact_init(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📁 Compiler Forge Project — Initialized")
    project = forge.ensure_project()
    forge.record_checkpoint("source_target_distinction", "Distinguished source program from target representation using the Strange Program investigation.")
    forge.record_discovered_concept("compiler")
    forge.record_discovered_concept("source_program")
    forge.record_discovered_concept("target_representation")
    forge.record_discovered_concept("compilation")

    st.success("Your Compiler Forge Project has been initialized.")
    st.json({
        "language": project["language"],
        "checkpoints": [c["id"] for c in project["learning"]["checkpoints"]],
        "discovered_concepts": project["learning"]["discovered_concepts"],
    })
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Compiler Forge Project record created.")
