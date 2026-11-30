"""Mission 1.7 "The Language Review": integrated assessment and transfer,
closing Arc 1 and bridging to Arc 2.

Modes via config["mode"]:
    "review_brief"          - Stage 1.7.1.
    "spec_reconstruction"   - Stage 1.7.2: reconstruct from memory.
    "classification_challenge" - Stage 1.7.3.
    "rule_conflict_investigation" - Stage 1.7.4.
    "repair_broken_language" - Stage 1.7.5.
    "mini_language_design"  - Stage 1.7.6: transfer assessment.
    "concept_explanation"   - Stage 1.7.7.
    "integrated_review"     - Stage 1.7.8.
    "artifact_finalization" - Stage 1.7.9.
    "incident_and_handoff"  - Stage 1.7.10.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc1_model as m
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_language_review"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "review_brief": _render_review_brief,
        "spec_reconstruction": _render_spec_reconstruction,
        "classification_challenge": _render_classification_challenge,
        "rule_conflict_investigation": _render_rule_conflict_investigation,
        "repair_broken_language": _render_repair_broken_language,
        "mini_language_design": _render_mini_language_design,
        "concept_explanation": _render_concept_explanation,
        "integrated_review": _render_integrated_review,
        "artifact_finalization": _render_artifact_finalization,
        "incident_and_handoff": _render_incident_and_handoff,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_language_review mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Stage 1.7.1: Review Brief --------------------------------------------------


def _render_review_brief(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 Review Brief")
    st.markdown(
        "**Is ForgeLang V0 precise enough for a lexer engineer to implement recognition rules "
        "without asking what you meant?**"
    )
    if st.button("Begin the review", key=f"{instance_id}_begin"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Review brief accepted.")


# --- Stage 1.7.2: Specification Reconstruction ----------------------------------


_RECONSTRUCTION_FIELDS: tuple[dict[str, str], ...] = (
    {"id": "keyword_rule", "prompt": "Reconstruct the keyword rule"},
    {"id": "identifier_rule", "prompt": "Reconstruct the identifier convention"},
    {"id": "literal_rule", "prompt": "Reconstruct the literal category"},
    {"id": "comment_rule", "prompt": "Reconstruct the comment convention"},
    {"id": "case_rule", "prompt": "Reconstruct the case convention"},
    {"id": "op_delim_rule", "prompt": "Reconstruct the operator/delimiter categories"},
)


def _render_spec_reconstruction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_reconstruct_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🧩 Specification Reconstruction")
    st.caption("From memory - reconstruct each piece of the language contract, without viewing the original.")
    for field in _RECONSTRUCTION_FIELDS:
        answer = st.text_area(field["prompt"], key=f"{instance_id}_{field['id']}")
        if answer.strip():
            state[field["id"]] = answer.strip()
    if len(state) == len(_RECONSTRUCTION_FIELDS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Reconstruction complete.")
    if is_complete(instance_id):
        st.caption("✓ Reconstructed the ForgeLang V0 specification from memory.")


# --- Stage 1.7.3: Classification Challenge --------------------------------------


_CHALLENGE_FRAGMENTS = ("int", "integer", "int2", "_print", "2print", "print", "Print", "25", "25abc", "+", "*", "//", ";")


def _render_classification_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_challenge_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🎯 Classification Challenge")
    categories = ("KEYWORD", "IDENTIFIER", "INTEGER_LITERAL", "OPERATOR", "DELIMITER", "COMMENT_START", "INVALID")
    correct = 0
    for frag in _CHALLENGE_FRAGMENTS:
        key = f"{instance_id}_{frag}"
        choice = st.selectbox(f"`{frag}`", ["— choose —"] + list(categories), key=key)
        if choice != "— choose —":
            state[frag] = choice
            if choice == m.classify_lexeme(frag):
                correct += 1
    if len(state) == len(_CHALLENGE_FRAGMENTS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info(f"{correct}/{len(_CHALLENGE_FRAGMENTS)} correct. All of these ARE lexically classifiable from ForgeLang V0's specification alone.")
    if is_complete(instance_id):
        st.caption("✓ Completed the classification challenge.")


# --- Stage 1.7.4: Rule Conflict Investigation -----------------------------------


_UNFAMILIAR_FRAGMENTS = ("intX", "printX2", "-=", "/*", "  ")


def _render_rule_conflict_investigation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_conflict_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🔎 Rule Conflict Investigation")
    for frag in _UNFAMILIAR_FRAGMENTS:
        key = f"{instance_id}_{frag}"
        answer = st.text_input(f"Which specification rule is relevant to `{frag}`?", key=key)
        if answer.strip():
            state[frag] = answer.strip()
            analysis = m.analyze_fragment(frag) if frag.strip() else None
            if analysis:
                st.caption(f"Model says: {analysis.final_classification} — {'; '.join(analysis.candidate_notes)}")
    if len(state) == len(_UNFAMILIAR_FRAGMENTS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Investigated unfamiliar fragments against the specification.")


# --- Stage 1.7.5: Repair a Broken Language --------------------------------------


def _render_repair_broken_language(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_repair_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🔧 Repair a Broken Language")
    st.markdown("**Broken contract:** \"Keywords: set, show. Identifiers: any text. No comment rule stated.\"")
    missing = st.text_input("1. Identify a missing rule", key=f"{instance_id}_missing")
    correction = st.text_area("2. Propose a correction", key=f"{instance_id}_correction")
    boundary = st.text_input("3. Provide at least one boundary test", key=f"{instance_id}_boundary")
    if missing.strip() and correction.strip() and boundary.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Repair complete.")
    if is_complete(instance_id):
        st.caption("✓ Repaired the broken language contract.")


# --- Stage 1.7.6: Design a Mini Language (transfer) -----------------------------


def _render_mini_language_design(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_mini_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🌱 Design a Mini Language")
    st.markdown(
        "**Keywords:** `set`, `show` · **Operators:** `:` `+` · **Delimiter:** `;` · plus integer literals.\n\n"
        "Specify your own identifier convention for this language."
    )
    identifier_rule = st.text_area("Your identifier convention for this mini language", key=f"{instance_id}_id_rule")
    valid_ex = st.text_input("One valid example fragment", key=f"{instance_id}_valid")
    invalid_ex = st.text_input("One invalid example fragment", key=f"{instance_id}_invalid")
    if identifier_rule.strip() and valid_ex.strip() and invalid_ex.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Mini language contract drafted - this is a transfer assessment, independently validated by your own reasoning rather than a fixed answer key.")
    if is_complete(instance_id):
        st.caption("✓ Designed a compact contract for an unfamiliar mini language.")


# --- Stage 1.7.7: Concept Explanation -------------------------------------------


_EXPLAIN_TERMS = ("symbol", "string", "language", "lexeme", "token category", "keyword", "identifier")


def _render_concept_explanation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_explain_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🗣️ Concept Explanation")
    st.caption("Explain each term in your own words - this checks conceptual discrimination, not memorization.")
    for term in _EXPLAIN_TERMS:
        answer = st.text_area(f"Explain: {term}", key=f"{instance_id}_{term}")
        if answer.strip():
            state[term] = answer.strip()
    if len(state) == len(_EXPLAIN_TERMS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explained every core Arc 1 concept.")


# --- Stage 1.7.8: Integrated Language Review ------------------------------------


def _render_integrated_review(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_integrated_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🏁 Integrated Language Review")
    st.caption("Mixed task formats - construction, classification, repair, evidence, transfer.")

    st.markdown("**1. Classify:** `_print`")
    c1 = st.selectbox("Category", ["— choose —", "IDENTIFIER", "KEYWORD", "INVALID"], key=f"{instance_id}_c1")
    if c1 != "— choose —":
        state["c1"] = c1

    st.markdown("**2. Construct:** write a valid ForgeLang V0 statement using `int`, an identifier, and `;`")
    c2 = st.text_input("Your construction", key=f"{instance_id}_c2")
    if c2.strip():
        state["c2"] = c2.strip()

    st.markdown("**3. Repair:** \"Whitespace is meaningful.\" — what's wrong, and what's the fix?")
    c3 = st.text_area("Your repair", key=f"{instance_id}_c3")
    if c3.strip():
        state["c3"] = c3.strip()

    st.markdown("**4. Evidence:** which example proves identifiers cannot start with a digit?")
    c4 = st.selectbox("Evidence", ["— choose —", "2x is rejected", "x is accepted", "int is a keyword"], key=f"{instance_id}_c4")
    if c4 != "— choose —":
        state["c4"] = c4

    if len(state) == 4:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        correct_c1 = state.get("c1") == m.classify_lexeme("_print")
        correct_c4 = state.get("c4") == "2x is rejected"
        st.info(f"Task 1: {'✓' if correct_c1 else '↺ review'} · Task 4: {'✓' if correct_c4 else '↺ review'}")
    if is_complete(instance_id):
        st.caption("✓ Completed the integrated language review.")


# --- Stage 1.7.9: Artifact Finalization -----------------------------------------


def _render_artifact_finalization(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📁 Compiler Forge Project — Arc 1 Finalized")
    forge.record_checkpoint("arc1_language_review_complete", "Completed the integrated Arc 1 review: reconstruction, classification, repair, transfer, and concept explanation.")
    forge.set_arc_status("Arc 1 complete")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    project = forge.ensure_project()
    st.success("ForgeLang V0 is finalized and ready for lexical analysis.")
    st.json({
        "language": project["language"],
        "language_contract_status": project["language_contract"]["status"],
        "arc_status": project["arc_status"],
    })
    if is_complete(instance_id):
        st.caption("✓ Arc 1 artifact finalized.")


# --- Stage 1.7.10: Incident Update + Handoff ------------------------------------


def _render_incident_and_handoff(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📖 Incident Log + Arc Handoff")
    log = forge.ensure_log()
    for incident in log["incidents"]:
        with st.container(border=True):
            st.markdown(f"**{incident['title']}**")
            st.caption(incident["learning_takeaway"])
    st.divider()
    st.markdown(
        "**\"We know what our language contains. Now we need to teach the compiler how to recognize it.\"**"
    )
    st.caption("Next assignment: Teaching the Compiler to Read.")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Reviewed the Incident Log and received the Arc 2 handoff.")
