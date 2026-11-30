"""Arc 12, Mission 12.7 ("Deterministic or Nondeterministic?") -
dispatched by config["mode"]. Contrasts Arc 9's abc_capstone
(deterministic, no guessing needed) against palindrome_wwr (genuinely
nondeterministic) via real choice-point inspection
(toc_pda_choice_points.py) and the real formal classifier
(toc_pda_model.find_nondeterminism) - never a naive outdegree count.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_pda_choice_points as cpp
from components.theory_of_computation import pda_graph
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "dpda_vs_npda_lab"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_MIRROR
_DET_PDA = pm.ALL_REFERENCE_PDAS["abc_capstone"]
_DET_MODE = pm.ACCEPTANCE_MODE_OF_REFERENCE["abc_capstone"]
_NONDET_PDA = pm.ALL_REFERENCE_PDAS["palindrome_wwr"]
_NONDET_MODE = pm.ACCEPTANCE_MODE_OF_REFERENCE["palindrome_wwr"]
_ZERO_N_ONE_N_PDA = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "choice_point_intro")
    dispatch = {
        "choice_point_intro": _render_intro,
        "inspect_configuration_choices": _render_inspect_det,
        "classify_deterministic": _render_classify_det,
        "inspect_configuration_choices_npda": _render_inspect_nondet,
        "classify_nondeterministic": _render_classify_nondet,
        "positive_case_0n1n": _render_positive_case,
        "guessing_case_mirror": _render_guessing_case,
        "nfa_vs_npda_contrast": _render_nfa_contrast,
        "strict_expressive_power_result": _render_strict_result,
        "dpda_conflict_diagnosis": _render_conflict_diagnosis,
        "misconception_recap": _render_recap,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown dpda_vs_npda_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 12")
    renderer(config)


def _render_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intro")
    st.markdown("#### 🔀 Choice Points")
    st.markdown("At any configuration, ask: state, next input symbol, stack top - how many transitions "
                "actually apply RIGHT HERE?")
    if st.button("I understand choice points", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Introduced to choice points.")


def _render_inspect_det(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "inspectdet")
    st.markdown("#### 🔍 Choice Points in abc_capstone")
    config_obj = pm.start_configuration(_DET_PDA, "aabbcc")
    cp = cpp.local_choice_point(_DET_PDA, config_obj)
    st.markdown(f"At the start configuration on `aabbcc`: {len(cp.applicable)} applicable transition(s).")
    for t in cp.applicable:
        st.code(t.label(), language=None)
    if st.button("I've inspected this choice point", key=f"{instance_id}_ack") and cp.is_locally_unique:
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected a real local choice point.")


def _render_classify_det(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "classifydet")
    st.markdown("#### 📋 Classify: abc_capstone")
    is_det, issues = cpp.global_determinism_report(_DET_PDA)
    choice = st.radio("Is this machine GLOBALLY deterministic (checked across every reachable (state,top) pair)?",
                       ["Yes", "No"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if (choice == "Yes") == is_det:
            _mark(instance_id)
            case_file.set_arc12_determinism_analysis(_CASE.id, is_det, "abc_capstone: no guessing needed, a natural deterministic strategy exists.")
            st.success(f"Correct - is_deterministic={is_det}, {len(issues)} conflicts found.")
        else:
            st.warning("Reconsider - check every (state, top) pair, not just one run.")
    if is_complete(instance_id):
        st.caption("✓ Correctly classified abc_capstone.")


def _render_inspect_nondet(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "inspectnondet")
    st.markdown("#### 🔍 Choice Points in palindrome_wwr")
    config_obj = pm.start_configuration(_NONDET_PDA, "0110")
    cp = cpp.local_choice_point(_NONDET_PDA, config_obj)
    st.markdown(f"At the start configuration on `0110`: {len(cp.applicable)} applicable transition(s).")
    for t in cp.applicable:
        st.code(t.label(), language=None)
    if st.button("I've inspected this choice point", key=f"{instance_id}_ack") and cp.is_locally_branching:
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected a genuinely branching choice point.")


def _render_classify_nondet(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "classifynondet")
    st.markdown("#### 📋 Classify: palindrome_wwr")
    is_det, issues = cpp.global_determinism_report(_NONDET_PDA)
    choice = st.radio("Is this machine globally deterministic?", ["Yes", "No"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if (choice == "Yes") == is_det:
            _mark(instance_id)
            st.success(f"Correct - is_deterministic={is_det}, {len(issues)} conflict(s) found.")
        else:
            st.warning("Reconsider.")
    if is_complete(instance_id):
        st.caption("✓ Correctly classified palindrome_wwr.")


def _render_positive_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "positivecase")
    st.markdown("#### ✅ A Natural Deterministic Strategy: 0ⁿ1ⁿ")
    is_det, _ = cpp.global_determinism_report(_ZERO_N_ONE_N_PDA)
    st.markdown("Push while reading 0s, switch at the first 1, pop while reading 1s - no guessing needed anywhere.")
    if st.button("Confirm this machine is deterministic", key=f"{instance_id}_check"):
        if is_det:
            _mark(instance_id)
            st.success("Correct - confirmed by the real structural check.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed a natural deterministic strategy exists for 0ⁿ1ⁿ.")


def _render_guessing_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "guessingcase")
    st.markdown("#### ❓ The Guessing Case: w wᴿ")
    choice = st.radio("At the midpoint of `0110`, must a DPDA commit to one action, or can it branch?",
                       ["A DPDA must commit to exactly one deterministic transition per (state,top,input).",
                        "A DPDA can branch just like an NPDA."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("A DPDA must commit"):
            _mark(instance_id)
            st.success("Correct - this is exactly why w wᴿ resists a natural deterministic strategy.")
        else:
            st.warning("Reconsider what 'deterministic' actually restricts.")
    if is_complete(instance_id):
        st.caption("✓ Understood why DPDAs must commit at the midpoint.")


def _render_nfa_contrast(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "nfacontrast")
    st.markdown("#### 🔁 NFA Nondeterminism vs NPDA Nondeterminism")
    choice = st.radio("Does NFA-vs-DFA nondeterminism affect EXPRESSIVE POWER the same way NPDA-vs-DPDA nondeterminism does?",
                       ["Yes - nondeterminism always has the same effect.",
                        "No - NFA and DFA recognize exactly the same (regular) languages, but NPDA is STRICTLY more powerful than DPDA."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - the SAME word 'nondeterminism' has very different consequences in these two models.")
        else:
            st.warning("Recall Arc 6: every NFA has an equivalent DFA. Is that true here?")
    if is_complete(instance_id):
        st.caption("✓ Contrasted NFA nondeterminism against NPDA nondeterminism.")


def _render_strict_result(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "strictresult")
    st.markdown("#### 📜 The Strict Result")
    st.markdown(
        "**DPDA languages form a proper (strict) subset of the context-free languages.** Some CFLs - like "
        "{w wᴿ} - have NO deterministic pushdown automaton at all, no matter how cleverly constructed."
    )
    if st.button("I understand this is a general theorem, not a one-example claim", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Stated the strict DPDA-versus-CFL result.")


def _render_conflict_diagnosis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "conflictdiag")
    st.markdown("#### 🩺 Diagnose a Conflict")
    test_pda = pm.PDA(
        states=["q"], input_alphabet=["a"], stack_alphabet=["Z0"], bottom_marker="Z0", start="q", accept={"q"},
        transitions=[pm.PDATransition("q", "a", "Z0", "q", ("Z0",)), pm.PDATransition("q", None, "Z0", "q", ("Z0",))],
    )
    is_det, issues = cpp.global_determinism_report(test_pda)
    st.markdown("Machine: reading 'a' with top Z0 goes to q; ALSO an epsilon transition with top Z0 goes to q.")
    choice = st.radio("Is this deterministic?", ["Yes", "No - an epsilon transition competes with a real-symbol transition"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No") == (not is_det):
            _mark(instance_id)
            st.success(f"Correct - {issues[0] if issues else ''}")
        else:
            st.warning("Reconsider - can BOTH transitions fire at the same configuration?")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed a real epsilon-vs-input-symbol conflict.")


def _render_recap(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "recap")
    st.markdown("#### 🔁 Recap")
    st.markdown(
        "- A single local choice point being unique does NOT prove global determinism.\n"
        "- NFA/DFA nondeterminism preserves expressive power; NPDA/DPDA nondeterminism does not.\n"
        "- DPDA languages are a strict subset of the context-free languages."
    )
    if st.button("I've reviewed these points", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Reviewed the mission's key distinctions.")
    case_file.render_summary(_CASE.id)
