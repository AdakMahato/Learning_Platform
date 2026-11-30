"""Arc 12, Mission 12.5 ("The Equivalence Investigation") - dispatched by
config["mode"]. Reveals the theorem: CFGs and NPDAs characterize the same
language family - via BOTH real, executable directions the learner has
already built, plus a structured (never free-text-graded) proof-assembly
activity for each direction.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_to_pda as c2p
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_pda_transform as pt
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "equivalence_board"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N
_GRAMMAR = m.GRAMMAR_ANBN
_PDA = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]
_MODE = pm.ACCEPTANCE_MODE_OF_REFERENCE["zero_n_one_n_empty_stack"]


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "show_both_directions")
    dispatch = {
        "show_both_directions": _render_show_both,
        "cfg_to_npda_recap": _render_cfg_to_npda_recap,
        "npda_to_cfg_recap": _render_npda_to_cfg_recap,
        "test_strings_both_directions": _render_test_both,
        "evidence_vs_proof": _render_evidence_vs_proof,
        "formalize_equivalence_theorem": _render_formalize,
        "qualify_the_claim": _render_qualify,
        "structured_proof_cfg_to_npda": _render_proof_cfg_to_npda,
        "structured_proof_npda_to_cfg": _render_proof_npda_to_cfg,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown equivalence_board mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 12")
    renderer(config)


def _render_show_both(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "showboth")
    st.markdown("#### ⚖️ The Equivalence Investigation Board")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**CFG -> NPDA** (Missions 12.2-12.3)")
        st.markdown("A real, general construction you built and ran.")
    with col2:
        st.markdown("**NPDA -> CFG** (Mission 12.4)")
        st.markdown("A real, general construction you built and ran, too.")
    if st.button("I've reviewed both directions", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Reviewed both real constructions.")


def _render_cfg_to_npda_recap(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "cfgrecap")
    st.markdown("#### 🔁 CFG -> NPDA, Recapped")
    construction, _ = c2p.construct_npda_from_cfg(_GRAMMAR)
    w = st.selectbox("Test:", ["", "01", "0011", "010"], key=f"{instance_id}_w", index=None)
    if w is not None:
        result = pm.check_acceptance_bounded(construction.pda, w, c2p.ACCEPTANCE_MODE, max_nodes=300, max_depth=60)
        st.markdown(f"Constructed NPDA accepts: **{result.found_accepting_path}**")
        if st.button("Recapped", key=f"{instance_id}_ack"):
            _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Recapped CFG -> NPDA on a real example.")


def _render_npda_to_cfg_recap(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "npdarecap")
    st.markdown("#### 🔁 NPDA -> CFG, Recapped")
    construction = pt.construct_cfg_from_pda(_PDA, _MODE)
    result = e.generate_bounded(construction.grammar, max_depth=8, max_states=4000, max_results=6)
    st.markdown(f"Constructed CFG generates (bounded): {sorted(result.strings, key=len)}")
    if st.button("Recapped", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Recapped NPDA -> CFG on a real example.")


def _render_test_both(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "testboth")
    st.markdown("#### 🧪 Test the Same Strings Through Both Constructions")
    if st.button("Run the comparison", key=f"{instance_id}_run"):
        cfg_to_npda, _ = c2p.construct_npda_from_cfg(_GRAMMAR)
        npda_to_cfg = pt.construct_cfg_from_pda(_PDA, _MODE)
        for w in ["", "01", "0011", "010", "0110"]:
            a = pm.check_acceptance_bounded(cfg_to_npda.pda, w, c2p.ACCEPTANCE_MODE, max_nodes=300, max_depth=60).found_accepting_path
            b = e.generates_string(npda_to_cfg.grammar, tuple(w), max_depth=14, max_states=4000).status == e.SearchStatus.FOUND
            st.markdown(f"`{w or 'ε'}`: original-grammar-derived-NPDA={a}, original-PDA-derived-grammar={b}")
            case_file.record_arc12_equivalence_evidence(_CASE.id, w, b, a)
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Tested strings through both constructions.")


def _render_evidence_vs_proof(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "evidenceproof")
    st.markdown("#### ⚠️ Evidence, Not Proof")
    choice = st.radio("Does testing 5 strings and seeing agreement PROVE the two constructions always agree?",
                       ["Yes, that's a complete proof.", "No - it's strong evidence; the GENERAL construction itself is the actual proof."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - never say 'N test strings passed, therefore equivalent.'")
        else:
            st.warning("Reconsider - could there be a string outside your test set that disagrees?")
    if is_complete(instance_id):
        st.caption("✓ Distinguished empirical evidence from a formal guarantee.")


def _render_formalize(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "formalize")
    st.markdown("#### 📜 The Equivalence Theorem")
    st.markdown(
        "**Every context-free grammar has an equivalent nondeterministic pushdown automaton, and every "
        "nondeterministic pushdown automaton has an equivalent context-free grammar.** Together, this means "
        "CFGs and NPDAs characterize exactly the same family of languages: the context-free languages."
    )
    if st.button("I understand the theorem", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Stated the equivalence theorem formally.")


def _render_qualify(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "qualify")
    st.markdown("#### ⚖️ Qualifying the Claim")
    choice = st.radio("Which is the more careful statement?",
                       ["CFG = PDA - they're the same thing.",
                        "CFGs and NPDAs are different formal models with EQUIVALENT EXPRESSIVE POWER for context-free languages."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("CFGs and NPDAs are different"):
            _mark(instance_id)
            st.success("Correct - a grammar generates; a machine recognizes. They're equally powerful, not identical.")
        else:
            st.warning("Reconsider - a grammar and a machine are structurally very different objects.")
    if is_complete(instance_id):
        st.caption("✓ Correctly qualified the equivalence claim.")


def _render_proof_cfg_to_npda(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "proofcfg")
    st.markdown("#### 🧱 Assemble the Proof: Every CFG Has an Equivalent NPDA")
    pieces = ["grammar production", "stack expansion", "terminal matching", "accepting computation"]
    order = st.multiselect("Select the pieces IN ORDER (click in the order they should appear):",
                            pieces, key=f"{instance_id}_order")
    if st.button("Check order", key=f"{instance_id}_check"):
        if order == pieces:
            _mark(instance_id)
            st.success("Correct order.")
        else:
            st.warning("Reconsider the logical order - what has to happen first?")
    if is_complete(instance_id):
        st.caption("✓ Assembled the CFG -> NPDA proof outline.")


def _render_proof_npda_to_cfg(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "proofnpda")
    st.markdown("#### 🧱 Assemble the Proof: Every NPDA Has an Equivalent CFG")
    pieces = ["summarize stack computation", "grammar variable", "production", "generated string"]
    order = st.multiselect("Select the pieces IN ORDER:", pieces, key=f"{instance_id}_order")
    if st.button("Check order", key=f"{instance_id}_check"):
        if order == pieces:
            _mark(instance_id)
            st.success("Correct order.")
        else:
            st.warning("Reconsider the logical order.")
    if is_complete(instance_id):
        st.caption("✓ Assembled the NPDA -> CFG proof outline.")
    case_file.render_summary(_CASE.id)
