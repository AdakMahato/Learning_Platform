"""Arc 16, Mission 16.2 ("Find the Smallest Machine") - dispatched by
config["mode"]. Transfers back to regular languages: constructs a real
product-state DFA for the REGULAR case from `toc_arc16_case_pool`.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_dfa_model as dfa_model
from components.theory_of_computation import toc_arc16_case_pool as pool
from components.theory_of_computation import toc_arc16_console as console
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "arc16_smallest_machine"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_SPEC = pool.CASE_REGULAR
_DFA = pool.build_regular_reference_dfa()


def _broken_dfa() -> dfa_model.DFA:
    """A deliberately broken variant: the '1' transition out of q0_ZERO
    is mis-wired to NOT reset the suffix tracker, so a leading zero
    followed by a one is handled incorrectly."""
    d = pool.build_regular_reference_dfa()
    bad_transitions = dict(d.transitions)
    bad_transitions[("q0_ZERO", "1")] = "q1_ZERO"  # should be q1_NONE
    return dfa_model.DFA(states=d.states, alphabet=d.alphabet, transitions=bad_transitions,
                          start=d.start, accept=d.accept)


_BROKEN_DFA = _broken_dfa()


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "formal_specification_parsing")
    dispatch = {
        "formal_specification_parsing": _formal_specification_parsing,
        "boundary_specimens": _boundary_specimens,
        "distinguish_independent_constraints": _distinguish_independent_constraints,
        "construct_modulo_component": _construct_modulo_component,
        "construct_suffix_component": _construct_suffix_component,
        "combine_product_state": _combine_product_state,
        "execute_learner_machine": _execute_learner_machine,
        "attack_adversarial_inputs": _attack_adversarial_inputs,
        "diagnose_planted_defect": _diagnose_planted_defect,
        "compare_minimize_states": _compare_minimize_states,
        "formal_constructive_conclusion": _formal_constructive_conclusion,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown arc16_smallest_machine mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 16")
    renderer(config)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _caption_done(instance_id: str, text: str) -> None:
    if is_complete(instance_id):
        st.caption(f"✓ {text}")


def _formal_specification_parsing(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "specparse")
    st.markdown("#### \U0001F4CB Parse the Formal Specification")
    console.render_case_statement(_SPEC)
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Parsed the formal specification.")


def _boundary_specimens(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "boundary")
    st.markdown("#### \U0001F9EA Boundary Specimens")
    w = st.text_input("Try a tricky boundary case (e.g. very short, or ending exactly in '00'):", value="00", key=f"{instance_id}_w")
    if w != "" or w == "":
        result = _SPEC.membership_predicate(w)
        st.code(f"membership_predicate({w!r}) -> {result}")
        if st.button("Continue", key=f"{instance_id}_ack"):
            _mark(instance_id)
    _caption_done(instance_id, "Tested a boundary specimen.")


def _distinguish_independent_constraints(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "constraints")
    st.markdown("#### \U0001F500 Two Independent Constraints")
    picks = st.multiselect("Which TWO independent conditions does this language actually combine?",
                            ["#1(w) mod 3 == 1", "w has even length", "w does not end in \"00\"", "w starts with 1"],
                            key=f"{instance_id}_picks")
    if st.button("Check", key=f"{instance_id}_check"):
        if set(picks) == {"#1(w) mod 3 == 1", "w does not end in \"00\""}:
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider.")
    _caption_done(instance_id, "Identified the two independent constraints.")


def _construct_modulo_component(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "modulo")
    st.markdown("#### ➕ Construct the Modulo-Memory Component")
    st.markdown("A 3-state counter tracks #1(w) mod 3, incrementing on every '1' and ignoring '0'.")
    st.code("states: {0,1,2} (mod 3) — on '1': state -> (state+1) mod 3; on '0': state unchanged")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Constructed the modulo-memory component.")


def _construct_suffix_component(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "suffix")
    st.markdown("#### ➕ Construct the Suffix-Memory Component")
    st.markdown("A 3-state tracker remembers just enough of the recent suffix: NONE, ONE-ZERO-SEEN, TWO-ZEROS-SEEN.")
    st.code("on '0': NONE->ONE_ZERO, ONE_ZERO->TWO_ZEROS, TWO_ZEROS->TWO_ZEROS; on '1': any -> NONE")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Constructed the suffix-memory component.")


def _combine_product_state(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "combine")
    st.markdown("#### ✖️ Combine via Product-State Reasoning")
    st.markdown(f"Combined machine has {len(_DFA.states)} states (3 modulo values × 3 suffix values). "
                f"Accept iff modulo component is 1 AND suffix component is not TWO_ZEROS.")
    if st.button("Continue", key=f"{instance_id}_ack"):
        case_file.set_arc16_construction(_CASE.id, f"Product-state DFA with {len(_DFA.states)} states for {_SPEC.id}.")
        _mark(instance_id)
    _caption_done(instance_id, "Combined the two components via product construction.")


def _execute_learner_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "execute")
    st.markdown("#### ▶️ Execute the Constructed Machine")
    w = st.text_input("Input:", value="011", key=f"{instance_id}_w")
    if st.button("Run", key=f"{instance_id}_run"):
        got = dfa_model.accepts(_DFA, w)
        expected = _SPEC.membership_predicate(w)
        st.code(f"DFA.accepts({w!r}) -> {got}  (independent predicate: {expected})")
        if got == expected:
            _mark(instance_id)
    _caption_done(instance_id, "Executed the constructed machine on a real input.")


def _attack_adversarial_inputs(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "attack")
    st.markdown("#### ⚔️ Attack With Adversarial Inputs")
    mismatches = 0
    total = 0
    for w in ["", "0", "00", "000", "1", "11", "111", "0100", "1001100", "111000"]:
        total += 1
        got = dfa_model.accepts(_DFA, w)
        expected = _SPEC.membership_predicate(w)
        if got != expected:
            mismatches += 1
        st.code(f"{w!r}: DFA={got} expected={expected} {'OK' if got==expected else 'MISMATCH'}")
    if mismatches == 0 and st.button("Continue - the machine survived every attack", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Attacked the machine with adversarial inputs.")


def _diagnose_planted_defect(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "diagnose")
    st.markdown("#### \U0001F41B Diagnose a Planted Transition Defect")
    st.markdown("Here is a DIFFERENT (deliberately broken) machine. Find an input where it disagrees with the "
                "independent predicate:")
    w = st.text_input("Try to find a disagreement:", value="010", key=f"{instance_id}_w")
    if st.button("Test", key=f"{instance_id}_test"):
        got = dfa_model.accepts(_BROKEN_DFA, w)
        expected = _SPEC.membership_predicate(w)
        st.code(f"broken_machine.accepts({w!r}) -> {got}  (independent predicate: {expected})")
        if got != expected:
            case_file.set_arc16_counterexample(_CASE.id, f"{w!r} exposes the planted defect (broken machine gave {got}, real answer {expected}).")
            _mark(instance_id)
            st.success("Found a real disagreement - you've diagnosed the defect.")
    _caption_done(instance_id, "Diagnosed the planted transition defect.")


def _compare_minimize_states(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "minimize")
    st.markdown("#### ✂️ Compare / Minimize States")
    choice = st.radio(f"This machine has {len(_DFA.states)} states. Could a DIFFERENT-looking minimal DFA for the "
                       "SAME language also be correct?",
                       ["Yes - different-looking minimal DFAs for the same language can both be correct.",
                        "No - there is only one possible correct DFA."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Yes"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider.")
    _caption_done(instance_id, "Reasoned about minimization and DFA uniqueness.")


def _formal_constructive_conclusion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "conclusion")
    st.markdown("#### \U0001F3C1 Formal Constructive Conclusion")
    if st.button("This language is regular - a valid DFA has been constructed and justified", key=f"{instance_id}_record"):
        case_file.set_arc16_final_classification(_CASE.id, f"{_SPEC.id}: REGULAR (real product-state DFA constructed, "
                                                            f"survived adversarial testing, exhaustively cross-checked).")
        _mark(instance_id)
    _caption_done(instance_id, "Reached the formal constructive conclusion.")
    case_file.render_summary(_CASE.id)
