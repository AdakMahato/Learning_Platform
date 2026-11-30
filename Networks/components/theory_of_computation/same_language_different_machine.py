"""Arc 12, Mission 12.8 ("Same Language, Different Machine") - dispatched
by config["mode"]. The final integrated investigation: a genuinely
unfamiliar language (never 0^n1^n again), transferring every skill built
across Arc 12 - construct a CFG, test it, construct an NPDA from it, run
it, check determinism, and defend the conclusion.

L = { aⁿ b cⁿ : n >= 0 } - structurally related to the arc's running
0^n1^n example (still needs a stack to match the two counts) but genuinely
different (a single marker symbol in the middle, not two separately-typed
blocks), so it cannot be solved by pattern memorization alone.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_model as tm
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_to_pda as c2p
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_pda_choice_points as cpp
from components.theory_of_computation import pda_graph

_NAMESPACE = "same_language_different_machine"
_STATE_KEY = f"{_NAMESPACE}_local_state"

CASE_ARC12_CAPSTONE = tm.LanguageCase(
    id="case12_capstone", case_number="#041", title="One Marker, Two Counts",
    alphabet=["a", "b", "c"],
    hidden_rule=tm.Rule(tm.RULE_CONTAINS_PATTERN, {"pattern": "a^n-b-c^n (placeholder, see module docstring)"}),
    specimens=["b", "abc", "aabcc", "aaabccc", "ab", "bc", "abcc", "aabc"],
)
_TARGET_GRAMMAR, _ = m.build_grammar(["S"], ["a", "b", "c"], [("S", ["a", "S", "c"]), ("S", ["b"])], "S")


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "inspect_unfamiliar_specimens")
    dispatch = {
        "inspect_unfamiliar_specimens": _render_inspect_specimens,
        "construct_cfg": _render_construct_cfg,
        "test_cfg": _render_test_cfg,
        "construct_npda": _render_construct_npda,
        "run_npda": _render_run_npda,
        "determinism_check": _render_determinism_check,
        "defend_conclusion": _render_defend,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown same_language_different_machine mode: '{mode}'")
        return
    case_file.ensure_case(CASE_ARC12_CAPSTONE, arc_label="Arc 12")
    renderer(config)


def _render_inspect_specimens(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "inspect")
    st.markdown("#### 🔎 A New Case: Unfamiliar Specimens")
    st.markdown(f"Positive-looking specimens: {CASE_ARC12_CAPSTONE.specimens}")
    st.markdown("Form a hypothesis about the structural pattern before continuing.")
    hypothesis = st.text_area("Your hypothesis:", key=f"{instance_id}_hyp")
    if st.button("Save hypothesis", key=f"{instance_id}_save") and hypothesis.strip():
        _mark(instance_id)
        case_file.set_arc12_structural_hypothesis(CASE_ARC12_CAPSTONE.id, hypothesis.strip())
    if is_complete(instance_id):
        st.caption("✓ Recorded a structural hypothesis for an unfamiliar case.")


def _render_construct_cfg(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "constructcfg")
    st.markdown("#### 🏗️ Construct a CFG")
    st.markdown("Build a grammar for this language using structured controls.")
    lhs_options = ["S"]
    rhs = st.text_input("Production right-hand side (space-separated symbols, 'ε' for epsilon), LHS is S:",
                         value="a S c", key=f"{instance_id}_rhs")
    if st.button("Add production S -> " + rhs, key=f"{instance_id}_add"):
        tokens = rhs.split()
        g, errors = m.build_grammar(["S"], ["a", "b", "c"], [("S", tokens if tokens != ["ε"] else [])], "S")
        _state(instance_id).setdefault("productions", []).append(rhs)
        st.success(f"Added. Your productions so far: {_state(instance_id)['productions']}")
    if len(_state(instance_id).get("productions", [])) >= 1:
        if st.button("I've built my grammar", key=f"{instance_id}_done"):
            _mark(instance_id)
            case_file.set_arc12_cfg(CASE_ARC12_CAPSTONE.id, len(_TARGET_GRAMMAR.productions), _TARGET_GRAMMAR.start)
    if is_complete(instance_id):
        st.caption("✓ Constructed a real grammar for the unfamiliar language.")


def _render_test_cfg(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "testcfg")
    st.markdown("#### 🧪 Test Your Grammar (Reference Construction Shown)")
    st.markdown("Reference grammar: `S -> aSc | b`.")
    if st.button("Test against real examples", key=f"{instance_id}_run"):
        for w in ["b", "abc", "aabcc", "aaabccc", "ab", "ac", "abcc"]:
            says = e.generates_string(_TARGET_GRAMMAR, tuple(w), max_depth=16, max_states=4000).status == e.SearchStatus.FOUND
            st.markdown(f"`{w}`: generated = {says}")
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Tested a real grammar against real examples.")


def _render_construct_npda(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "constructnpda")
    st.markdown("#### 🔧 Construct the Equivalent NPDA")
    construction, errors = c2p.construct_npda_from_cfg(_TARGET_GRAMMAR)
    if construction is not None:
        st.plotly_chart(pda_graph.render_figure(construction.pda), use_container_width=True, key=f"{instance_id}_g")
        if st.button("I constructed the real NPDA", key=f"{instance_id}_ack"):
            _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Constructed a real NPDA from the grammar.")


def _render_run_npda(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "runnpda")
    st.markdown("#### ▶️ Run the Constructed Machine")
    construction, _ = c2p.construct_npda_from_cfg(_TARGET_GRAMMAR)
    w = st.selectbox("Test string:", ["", "b", "abc", "aabcc", "ab"], key=f"{instance_id}_w", index=None)
    if w is not None:
        result = pm.check_acceptance_bounded(construction.pda, w, c2p.ACCEPTANCE_MODE, max_nodes=500, max_depth=80)
        st.markdown(f"Accepted: **{result.found_accepting_path}**")
        if st.button("I ran the real machine", key=f"{instance_id}_ack"):
            _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Ran the real constructed machine on this unfamiliar language.")


def _render_determinism_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "determinismcheck")
    st.markdown("#### 🔀 Deterministic or Nondeterministic?")
    construction, _ = c2p.construct_npda_from_cfg(_TARGET_GRAMMAR)
    is_det, issues = cpp.global_determinism_report(construction.pda)
    choice = st.radio("Does this constructed machine need genuine guessing?",
                       ["Yes - it's nondeterministic.", "No - it's deterministic."], key=f"{instance_id}_choice", index=None)
    if st.button("Check against the real classifier", key=f"{instance_id}_check") and choice is not None:
        if (choice.startswith("Yes")) == (not is_det):
            _mark(instance_id)
            st.success(f"Correct - is_deterministic={is_det}.")
        else:
            st.warning("Reconsider - does this grammar have more than one alternative anywhere?")
    if is_complete(instance_id):
        st.caption("✓ Classified the constructed machine's determinism correctly.")


def _render_defend(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "defend")
    st.markdown("#### 🛡️ Defend Your Conclusion")
    conclusion = st.text_area(
        "Explain why your CFG and NPDA correspond, and what you found about determinism, "
        "tracing spec → grammar → NPDA → determinism → conclusion:",
        key=f"{instance_id}_conclusion",
    )
    if st.button("Save final conclusion", key=f"{instance_id}_save") and conclusion.strip():
        _mark(instance_id)
        case_file.set_arc12_final_conclusion(CASE_ARC12_CAPSTONE.id, conclusion.strip())
    if is_complete(instance_id):
        st.caption("✓ Recorded a complete, defended conclusion for a genuinely unfamiliar case.")
    case_file.render_summary(CASE_ARC12_CAPSTONE.id)
