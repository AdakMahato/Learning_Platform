"""Arc 16, Mission 16.3 ("Can One Stack Coordinate This?") - dispatched by
config["mode"]. Uses the real CFL case from `toc_arc16_case_pool`
(disjunctive block-equality) - real CFG construction, real membership
via bounded derivation search, and a real non-regularity pumping attack.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_arc16_case_pool as pool
from components.theory_of_computation import toc_arc16_console as console
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "arc16_stack_coordination"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_SPEC = pool.CASE_CFL
_GRAMMAR = pool._CFL_GRAMMAR


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "inspect_block_structure")
    dispatch = {
        "inspect_block_structure": _inspect_block_structure,
        "generate_discriminating_examples": _generate_discriminating_examples,
        "discover_disjunctive_structure": _discover_disjunctive_structure,
        "isolate_branch_a": _isolate_branch_a,
        "construct_grammar_branch_a": _construct_grammar_branch_a,
        "isolate_branch_b": _isolate_branch_b,
        "construct_grammar_branch_b": _construct_grammar_branch_b,
        "combine_branches": _combine_branches,
        "derive_and_inspect": _derive_and_inspect,
        "inspect_npda_interpretation": _inspect_npda_interpretation,
        "attack_regularity_hypothesis": _attack_regularity_hypothesis,
        "formal_classification": _formal_classification,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown arc16_stack_coordination mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 16")
    renderer(config)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _caption_done(instance_id: str, text: str) -> None:
    if is_complete(instance_id):
        st.caption(f"✓ {text}")


def _inspect_block_structure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "inspect")
    st.markdown("#### \U0001F50D Inspect the Three-Block Structure")
    console.render_case_statement(_SPEC)
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Inspected the block structure.")


def _generate_discriminating_examples(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "discriminate")
    st.markdown("#### \U0001F9EA Generate Discriminating Examples")
    w = st.text_input("Try a string over {0,1,2}:", value="0122", key=f"{instance_id}_w")
    if w:
        st.code(f"membership_predicate({w!r}) -> {_SPEC.membership_predicate(w)}")
        if st.button("Continue", key=f"{instance_id}_ack"):
            _mark(instance_id)
    _caption_done(instance_id, "Generated discriminating examples.")


def _discover_disjunctive_structure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "disjunctive")
    st.markdown("#### \U0001F500 Discover the Disjunctive Structure")
    choice = st.radio("What relationship between i, j, k (for 0^i1^j2^k) seems to govern membership?",
                       ["i = j, OR j = k (either condition alone suffices).",
                        "i = j = k (all three must be equal).",
                        "i + j = k."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("i = j, OR"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider - test 0^2 1^3 2^3 (i≠j but j=k).")
    _caption_done(instance_id, "Discovered the disjunctive structure.")


def _isolate_branch_a(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "branchA")
    st.markdown("#### 1️⃣ Isolate Equality Branch A: i = j")
    st.markdown("Branch A: 0^n 1^n 2^k (k arbitrary).")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Isolated branch A.")


def _construct_grammar_branch_a(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "grammarA")
    st.markdown("#### \U0001F3D7️ Construct Grammar for Branch A")
    st.code("A -> 0 A 1 | ε\nC -> 2 C | ε\n(branch A = A C)")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Constructed the grammar for branch A.")


def _isolate_branch_b(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "branchB")
    st.markdown("#### 2️⃣ Isolate Equality Branch B: j = k")
    st.markdown("Branch B: 0^i 1^n 2^n (i arbitrary).")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Isolated branch B.")


def _construct_grammar_branch_b(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "grammarB")
    st.markdown("#### \U0001F3D7️ Construct Grammar for Branch B")
    st.code("D -> 0 D | ε\nB -> 1 B 2 | ε\n(branch B = D B)")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Constructed the grammar for branch B.")


def _combine_branches(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "combine")
    st.markdown("#### ➕ Combine the Branches")
    st.code("S -> A C | D B")
    if st.button("Continue", key=f"{instance_id}_ack"):
        case_file.set_arc16_construction(_CASE.id, f"CFG (S -> AC | DB) for {_SPEC.id}, union of two block-equality branches.")
        _mark(instance_id)
    _caption_done(instance_id, "Combined both branches into one grammar.")


def _derive_and_inspect(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "derive")
    st.markdown("#### \U0001F333 Derive a String and Inspect It")
    w = st.text_input("String to test membership via real bounded derivation search:", value="0011", key=f"{instance_id}_w")
    if st.button("Derive", key=f"{instance_id}_run"):
        generated = pool.generates(_GRAMMAR, w)
        expected = _SPEC.membership_predicate(w)
        st.code(f"generates(grammar, {w!r}) -> {generated}  (independent predicate: {expected})")
        if generated == expected:
            _mark(instance_id)
    _caption_done(instance_id, "Derived a real string from the grammar and verified it.")


def _inspect_npda_interpretation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "npda")
    st.markdown("#### \U0001F3D7️ Construct/Inspect an NPDA Interpretation")
    st.markdown("Each branch pushes 0s then pops one per matching symbol - exactly the CFG<->PDA correspondence "
                "from Arc 12, applied to a language you have not seen before.")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Inspected the NPDA interpretation.")


def _attack_regularity_hypothesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "attackreg")
    st.markdown("#### ⚔️ Attack the Hypothesis That This Is Regular")
    st.markdown("Witness must be chosen so BOTH branches are broken by pumping - not w=0^p1^p2^p (there, j=k=p "
                "survives pumping the 0-block regardless). Try w = 0^p 1^p 2^(p+2) instead: here i=j (so w is a "
                "member via branch A), but k=p+2 != j, so branch B does NOT independently save it.")
    p = st.slider("Pumping length p:", 2, 6, 4, key=f"{instance_id}_p")
    w = "0" * p + "1" * p + "2" * (p + 2)
    st.code(f"w = {w!r}  (member: {_SPEC.membership_predicate(w)})")
    m = st.slider("Remove this many 0s (any legal |xy|<=p, |y|=m>0 decomposition):", 1, p, 1, key=f"{instance_id}_m")
    pumped = "0" * (p - m) + "1" * p + "2" * (p + 2)
    still_member = _SPEC.membership_predicate(pumped)
    st.code(f"pumped (i=0): {pumped!r}  (member: {still_member})")
    if st.button("Check every legal m from 1 to p", key=f"{instance_id}_checkall"):
        all_break = all(not _SPEC.membership_predicate("0" * (p - mm) + "1" * p + "2" * (p + 2)) for mm in range(1, p + 1))
        if all_break:
            case_file.set_arc16_counterexample(_CASE.id, f"w={w!r}: every legal 0-block pumping (m=1..{p}) breaks membership.")
            _mark(instance_id)
            st.success(f"Confirmed: all {p} legal decompositions break membership - this witness proves non-regularity.")
        else:
            st.error("Unexpected: not all decompositions broke - please report this.")
    _caption_done(instance_id, "Attacked the regularity hypothesis with a witness that survives no legal decomposition.")


def _formal_classification(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "classify")
    st.markdown("#### \U0001F3C1 Formal Classification")
    if st.button("This language is context-free - a valid grammar has been constructed", key=f"{instance_id}_record"):
        case_file.set_arc16_final_classification(_CASE.id, f"{_SPEC.id}: CONTEXT_FREE (real union grammar constructed "
                                                            f"and verified against an independent bounded-derivation oracle).")
        _mark(instance_id)
    _caption_done(instance_id, "Reached the formal classification.")
    case_file.render_summary(_CASE.id)
