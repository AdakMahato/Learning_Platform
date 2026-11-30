"""Arc 11, Mission 11.3 ("Remove the Redundancy") - dispatched by
config["mode"].

The "Grammar Cleaning Conveyor": turns Mission 11.2's individual cleanup
ideas into ONE systematic pipeline (epsilon-elimination -> unit-
elimination -> useless-symbol removal - spec section 13's verified
order, never assumed), with real learner decisions at each stage before
the engine verifies them - never a pure "click through and watch."
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_transform as t
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "grammar_cleaning_conveyor"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_MIRROR

# A deliberately awkward grammar exercising all three cleanup steps AND
# their order-dependency at once: S -> AC has NO unit production to begin
# with, but once C's nullability is discovered and eliminated, S -> AC
# leaves behind a BRAND-NEW unit production S -> A (dropping the nullable
# C) - concretely demonstrating why epsilon-elimination must run BEFORE
# unit-elimination, never merely asserting it. U is reachable from
# nowhere, demonstrating the useless-symbol-removal step too.
_G_AWKWARD = m.build_grammar(
    ["S", "A", "C", "U"], ["a", "c", "u"],
    [("S", ["A", "C"]), ("A", ["a"]), ("C", ["c"]), ("C", ["ε"]), ("U", ["u"])],
    "S",
)[0]


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "conveyor_intro")
    dispatch = {
        "conveyor_intro": _render_conveyor_intro,
        "pipeline_nullable_decision": _render_pipeline_nullable_decision,
        "pipeline_epsilon_result": _render_pipeline_epsilon_result,
        "pipeline_unit_decision": _render_pipeline_unit_decision,
        "pipeline_unit_result": _render_pipeline_unit_result,
        "pipeline_productivity_decision": _render_pipeline_productivity_decision,
        "pipeline_reachability_decision": _render_pipeline_reachability_decision,
        "pipeline_final_clean": _render_pipeline_final_clean,
        "transformation_order_check": _render_transformation_order_check,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown grammar_cleaning_conveyor mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 11")
    renderer(config)


def _render_conveyor_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intro")
    st.markdown("#### 🏭 The Grammar Cleaning Conveyor")
    st.markdown("Original grammar: " + " · ".join(f"`{p.text()}`" for p in _G_AWKWARD.productions))
    st.markdown(
        "This grammar has a unit production (`B → A`) AND an unreachable symbol (`U`). "
        "We'll clean it in one systematic pipeline: **epsilon → unit → useless-symbol removal**."
    )
    if st.button("I see the pipeline stages ahead", key=f"{instance_id}_ack"):
        _mark(instance_id)
        case_file.set_arc11_original_grammar(_CASE.id, list(_G_AWKWARD.terminals), list(_G_AWKWARD.nonterminals), _G_AWKWARD.start, len(_G_AWKWARD.productions))
    if is_complete(instance_id):
        st.caption("✓ Introduced to the systematic cleaning pipeline.")


def _render_pipeline_nullable_decision(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "nulldecision")
    st.markdown("#### 1️⃣ Nullable Analysis")
    choice = st.multiselect("Which symbols in the original grammar are nullable?", sorted(_G_AWKWARD.nonterminals), key=f"{instance_id}_choice")
    if st.button("Verify with the engine", key=f"{instance_id}_verify"):
        actual = t.compute_nullable(_G_AWKWARD)
        if set(choice) == set(actual):
            _mark(instance_id)
            case_file.set_arc11_nullable_set(_CASE.id, sorted(actual))
            st.success(f"Correct - nullable set: {sorted(actual) or '(empty)'}.")
        else:
            st.warning(f"The engine's real nullable set is {sorted(actual) or '(empty)'} - compare against your selection.")
    if is_complete(instance_id):
        st.caption("✓ Made a real nullable-set decision, then verified it against the engine.")


def _render_pipeline_epsilon_result(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "epsresult")
    st.markdown("#### 🔍 Epsilon-Removal Step")
    s0 = t.initial_state(_G_AWKWARD)
    s1 = t.apply_epsilon_elimination(s0)
    st.markdown(f"Productions removed: {len(s1.productions_removed)}; added: {len(s1.productions_added)}")
    st.markdown(f"Explanation: {s1.explanation}")
    if st.button("I've inspected the diff", key=f"{instance_id}_ack"):
        _mark(instance_id)
        case_file.set_arc11_epsilon_removal_result(_CASE.id, len(s0.grammar.productions), len(s1.grammar.productions))
    if is_complete(instance_id):
        st.caption("✓ Inspected the epsilon-removal step's before/after diff and its explanation.")


def _render_pipeline_unit_decision(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "unitdecision")
    st.markdown("#### 2️⃣ Unit-Production Analysis")
    s1 = t.apply_epsilon_elimination(t.initial_state(_G_AWKWARD))
    choice = st.multiselect("Which productions in the current grammar are unit productions?",
                            [p.text() for p in s1.grammar.productions], key=f"{instance_id}_choice")
    if st.button("Verify with the engine", key=f"{instance_id}_verify"):
        actual = {p.text() for p in s1.grammar.productions if t.is_unit_production(s1.grammar, p)}
        if set(choice) == actual:
            _mark(instance_id)
            case_file.set_arc11_unit_production_analysis(_CASE.id, sorted(actual))
            st.success(f"Correct - unit productions: {sorted(actual) or '(none)'}.")
        else:
            st.warning(f"The engine found: {sorted(actual) or '(none)'}.")
    if is_complete(instance_id):
        st.caption("✓ Identified unit productions on the pipeline's current grammar.")


def _render_pipeline_unit_result(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "unitresult")
    st.markdown("#### 🔍 Unit-Removal Step")
    s1 = t.apply_epsilon_elimination(t.initial_state(_G_AWKWARD))
    s2 = t.apply_unit_elimination(s1)
    st.markdown(f"Productions removed: {len(s2.productions_removed)}; added: {len(s2.productions_added)}")
    for p in s2.productions_removed:
        st.code(f"removed: {p.text()}", language=None)
    for p in s2.productions_added:
        st.code(f"added: {p.text()}", language=None)
    if st.button("I've inspected the diff", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected the unit-removal step's before/after diff.")


def _render_pipeline_productivity_decision(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "proddecision")
    st.markdown("#### 3️⃣ Productivity Check")
    s2 = t.apply_unit_elimination(t.apply_epsilon_elimination(t.initial_state(_G_AWKWARD)))
    choice = st.multiselect("Which symbols in the current grammar are productive?", sorted(s2.grammar.nonterminals), key=f"{instance_id}_choice")
    if st.button("Verify with the engine", key=f"{instance_id}_verify"):
        actual = t.compute_productive(s2.grammar)
        if set(choice) == set(actual):
            _mark(instance_id)
            case_file.set_arc11_productive_symbols(_CASE.id, sorted(actual))
            st.success(f"Correct - productive: {sorted(actual)}.")
        else:
            st.warning(f"The engine found: {sorted(actual)}.")
    if is_complete(instance_id):
        st.caption("✓ Made a real productivity decision on the pipeline's current grammar.")


def _render_pipeline_reachability_decision(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reachdecision")
    st.markdown("#### 4️⃣ Reachability Check")
    s2 = t.apply_unit_elimination(t.apply_epsilon_elimination(t.initial_state(_G_AWKWARD)))
    unreachable_candidates = sorted(s2.grammar.nonterminals)
    choice = st.multiselect("Which symbols are UNREACHABLE from the start symbol?", unreachable_candidates, key=f"{instance_id}_choice")
    if st.button("Verify with the engine", key=f"{instance_id}_verify"):
        reachable = t.compute_reachable(s2.grammar)
        actual_unreachable = set(s2.grammar.nonterminals) - reachable
        if set(choice) == actual_unreachable:
            _mark(instance_id)
            case_file.set_arc11_reachable_symbols(_CASE.id, sorted(reachable))
            st.success(f"Correct - unreachable: {sorted(actual_unreachable) or '(none)'}. This is exactly `U`.")
        else:
            st.warning(f"The engine found unreachable = {sorted(actual_unreachable) or '(none)'}.")
    if is_complete(instance_id):
        st.caption("✓ Made a real reachability decision, correctly flagging U as unreachable.")


def _render_pipeline_final_clean(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "finalclean")
    st.markdown("#### ✅ The Fully Cleaned Grammar")
    history = t.simplify_grammar(_G_AWKWARD)
    final = history.final().grammar
    st.markdown("Final grammar: " + " · ".join(f"`{p.text()}`" for p in final.productions))
    useless = t.useless_nonterminals(_G_AWKWARD)
    choice = st.radio("Does the final grammar still contain U?", ["Yes", "No"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if (choice == "No") == ("U" not in final.nonterminals):
            _mark(instance_id)
            case_file.set_arc11_useless_symbols(_CASE.id, sorted(useless))
            case_file.set_arc11_simplified_grammar(_CASE.id, len(final.productions))
            st.success("Correct - U was removed by the pipeline's final useless-symbol-removal step.")
        else:
            st.warning("Check the final grammar's nonterminal list directly.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed the pipeline fully removed the useless symbol.")


def _render_transformation_order_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "ordercheck")
    st.markdown("#### 🔢 Why This Specific Order?")
    choice = st.radio(
        "Why does this pipeline run epsilon-elimination BEFORE unit-elimination, rather than the reverse?",
        ["The order doesn't actually matter - any order gives the same result.",
         "Epsilon-elimination can turn some productions into NEW unit productions (e.g. dropping a nullable symbol from S → AB "
         "can leave S → B) - so unit-elimination needs to run on the grammar epsilon-elimination already produced."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Epsilon-elimination can turn"):
            _mark(instance_id)
            case_file.record_arc11_transformation_step(_CASE.id, "simplify_grammar", "Verified order-sensitivity: epsilon before unit before useless-symbol removal.")
            st.success("Correct - this pipeline's order is not arbitrary; each step can create new work for the next one.")
        else:
            st.warning("Think back to Mission 11.2: dropping a nullable symbol from a longer production can leave behind a brand-new unit production.")
    if is_complete(instance_id):
        st.caption("✓ Verified why the simplification pipeline's order matters, rather than assuming it.")
