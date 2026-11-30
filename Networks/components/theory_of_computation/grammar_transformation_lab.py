"""Arc 11, Mission 11.1 ("Why Change the Rules?") - dispatched by
config["mode"].

Motivates grammar normalization BEFORE teaching any specific conversion
rule: two grammars generating the SAME language via different rule
structures (spec's own example: S->A, A->B, B->0C, C->1 vs a direct
S->0S1-shaped equivalent). Every "same language" claim here is backed by
a real `toc_cfg_engine.generate_bounded`/`generates_string` call and
explicitly labeled bounded evidence, never asserted from a hardcoded
"Language preserved!" message.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_transform as t
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "grammar_transformation_lab"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N

# The spec's own opening example: a chain grammar generating exactly {"01"}
_G_CHAIN = m.build_grammar(["S", "A", "B", "C"], ["0", "1"], [("S", ["A"]), ("A", ["B"]), ("B", ["0", "C"]), ("C", ["1"])], "S")[0]
# The simpler, direct equivalent
_G_DIRECT = m.build_grammar(["S"], ["0", "1"], [("S", ["0", "1"])], "S")[0]


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "intro_two_grammars")
    dispatch = {
        "intro_two_grammars": _render_intro_two_grammars,
        "compare_generation": _render_compare_generation,
        "same_destination_different_route": _render_same_destination,
        "why_algorithm_prefers_structure": _render_why_algorithm_prefers_structure,
        "transform_lab_apply": _render_transform_lab_apply,
        "inspect_evidence_after": _render_inspect_evidence_after,
        "identify_invariant": _render_identify_invariant,
        "misconception_check": _render_misconception_check,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown grammar_transformation_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 11")
    renderer(config)


def _render_intro_two_grammars(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intro")
    st.markdown("#### 🔀 Two Grammars, One Question")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Grammar G (a chain of rules):**")
        for p in _G_CHAIN.productions:
            st.code(p.text(), language=None)
    with col2:
        st.markdown("**Grammar G' (direct):**")
        for p in _G_DIRECT.productions:
            st.code(p.text(), language=None)
    st.markdown("Both grammars are given to you already built. Look closely at their shapes before continuing.")
    if st.button("I've inspected both grammars", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected two structurally different grammars.")


def _render_compare_generation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "compare")
    st.markdown("#### 🧪 Do They Generate the Same Thing?")
    gen_chain = e.generate_bounded(_G_CHAIN, max_depth=6, max_states=200, max_results=10)
    gen_direct = e.generate_bounded(_G_DIRECT, max_depth=6, max_states=200, max_results=10)
    st.markdown(f"G's bounded sample: {', '.join(f'`{s}`' for s in gen_chain.strings) or '(none)'}")
    st.markdown(f"G''s bounded sample: {', '.join(f'`{s}`' for s in gen_direct.strings) or '(none)'}")
    choice = st.radio("Based on this bounded evidence, do G and G' appear to generate the same language?",
                       ["Yes, same bounded sample", "No, different bounded sample"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        same = set(gen_chain.strings) == set(gen_direct.strings)
        if (choice.startswith("Yes")) == same:
            _mark(instance_id)
            st.success("Correct - this is bounded evidence, not a proof, but it's a strong signal.")
        else:
            st.warning("Compare the two bounded samples directly, symbol by symbol.")
    if is_complete(instance_id):
        st.caption("✓ Compared bounded generation evidence between two grammars.")


def _render_same_destination(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "samedest")
    st.markdown("#### 🛣️ Same Destination, Different Route")
    choice = st.radio(
        "G uses 4 productions across 4 nonterminals; G' uses 1 production with 1 nonterminal. Do they use the SAME rules?",
        ["Yes, the rules are identical.", "No - different rules, but (based on our evidence) the same destination string."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - same destination, different route.")
        else:
            st.warning("Look at the productions themselves - they are not the same rules at all.")
    if is_complete(instance_id):
        st.caption("✓ Recognized 'same destination, different route.'")


def _render_why_algorithm_prefers_structure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "whystructure")
    st.markdown("#### 🤖 Would a Generic Algorithm Care?")
    choice = st.radio(
        "Would a generic algorithm rather work with arbitrary chains of rules, or a restricted, predictable structural shape?",
        ["Arbitrary chains - more rules give an algorithm more to work with.",
         "A restricted, predictable shape - a systematic algorithm can rely on knowing exactly what to expect."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("A restricted"):
            _mark(instance_id)
            st.success("Correct - this is exactly why this arc spends so much effort reshaping grammars before computing with them.")
        else:
            st.warning("Think about what makes writing a general-purpose algorithm easier: fewer shapes to handle, or more?")
    if is_complete(instance_id):
        st.caption("✓ Motivated why a restricted structural shape helps a generic algorithm.")


def _render_transform_lab_apply(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "applytransform")
    st.markdown("#### 🔧 Grammar Transformation Lab")
    st.markdown("Apply a real transformation to G and watch it change, live.")
    state = _state(instance_id)
    if "history" not in state:
        state["history"] = t.initial_state(_G_CHAIN)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Before:**")
        for p in state["history"].grammar.productions:
            st.code(p.text(), language=None)
    if st.button("Simplify (unit-elimination)", key=f"{instance_id}_apply"):
        state["history"] = t.apply_unit_elimination(state["history"])
        _mark(instance_id)
        st.rerun()
    with col2:
        st.markdown("**After:**")
        for p in state["history"].grammar.productions:
            st.code(p.text(), language=None)
    if state["history"].transformation_type.name != "ORIGINAL":
        st.info(state["history"].explanation)
    if is_complete(instance_id):
        st.caption("✓ Applied a real transformation and watched the grammar change.")


def _render_inspect_evidence_after(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "evidenceafter")
    st.markdown("#### 🔍 Evidence After Transformation")
    hist = t.apply_unit_elimination(t.initial_state(_G_CHAIN))
    before_gen = e.generate_bounded(_G_CHAIN, max_depth=6, max_states=200, max_results=10)
    after_gen = e.generate_bounded(hist.grammar, max_depth=6, max_states=200, max_results=10)
    st.markdown(f"Before: {', '.join(f'`{s}`' for s in before_gen.strings)}")
    st.markdown(f"After: {', '.join(f'`{s}`' for s in after_gen.strings)}")
    choice = st.radio("Did the bounded-evidence sample change after the transformation?", ["Yes", "No"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        changed = set(before_gen.strings) != set(after_gen.strings)
        if (choice == "Yes") == changed:
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Compare the two bounded samples directly.")
    if is_complete(instance_id):
        st.caption("✓ Inspected bounded evidence before and after a real transformation.")


def _render_identify_invariant(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "invariant")
    st.markdown("#### ⚖️ What Changed, What Stayed the Same?")
    changed = st.multiselect("Select everything that CHANGED during the transformation:",
                              ["The productions", "The number of nonterminals", "The language generated"],
                              key=f"{instance_id}_changed")
    preserved = st.multiselect("Select everything that was PRESERVED:",
                                ["The productions", "The number of nonterminals", "The language generated"],
                                key=f"{instance_id}_preserved")
    if st.button("Check", key=f"{instance_id}_check"):
        changed_ok = set(changed) == {"The productions", "The number of nonterminals"}
        preserved_ok = set(preserved) == {"The language generated"}
        if changed_ok and preserved_ok:
            _mark(instance_id)
            st.success("Correct - the representation changed; the language is the invariant.")
        else:
            st.warning("The productions and nonterminal count changed; only the language generated is the invariant.")
    if is_complete(instance_id):
        st.caption("✓ Identified the transformation invariant.")


def _render_misconception_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "misconception")
    st.markdown("#### ⚠️ Does Normalization Change the Language?")
    choice = st.radio("A correctly-applied grammar transformation changes the language it describes:", ["True", "False"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "False":
            _mark(instance_id)
            case_file.set_arc11_final_conclusion(_CASE.id, "A grammar transformation can change its representation while preserving the language it describes.")
            st.success("Correct - a transformation can change representation while preserving language.")
        else:
            st.warning("Re-examine the evidence from the previous stages: did the bounded sample actually change after simplification?")
    if is_complete(instance_id):
        st.caption("✓ Confirmed the central invariant: representation can change, meaning is preserved.")
