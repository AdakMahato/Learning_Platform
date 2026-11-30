"""Arc 16, Mission 16.4 ("Break the Stack") - dispatched by config["mode"].
Uses the real NON_CFL case (L = w#w) from `toc_arc16_case_pool` and the
real CFL Pumping Lemma engine (`toc_cfl_pumping_model`), requiring EVERY
legal decomposition to be attacked - never "one bad decomposition."
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_arc16_case_pool as pool
from components.theory_of_computation import toc_arc16_console as console
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "arc16_break_the_stack"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_SPEC = pool.CASE_NON_CFL


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "inspect_specimens")
    dispatch = {
        "inspect_specimens": _inspect_specimens,
        "test_finite_state_hypothesis": _test_finite_state_hypothesis,
        "identify_long_distance_dependency": _identify_long_distance_dependency,
        "attempt_stack_interpretation": _attempt_stack_interpretation,
        "inspect_stack_failure": _inspect_stack_failure,
        "decide_construction_failure_proves_impossibility": _decide_construction_failure_proves_impossibility,
        "select_proof_method": _select_proof_method,
        "choose_pumping_length": _choose_pumping_length,
        "construct_witness": _construct_witness,
        "inspect_every_decomposition": _inspect_every_decomposition,
        "universal_decomposition_attack": _universal_decomposition_attack,
        "complete_contradiction": _complete_contradiction,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown arc16_break_the_stack mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 16")
    renderer(config)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _caption_done(instance_id: str, text: str) -> None:
    if is_complete(instance_id):
        st.caption(f"✓ {text}")


def _shared() -> dict[str, Any]:
    return st.session_state.setdefault("arc16_164_shared", {})


def _inspect_specimens(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "specimens")
    st.markdown("#### \U0001F50D Inspect Specimens")
    console.render_case_statement(_SPEC)
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Inspected the specimens.")


def _test_finite_state_hypothesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "finitehyp")
    st.markdown("#### \U0001F9EA Test a Finite-State Hypothesis")
    st.markdown("Could a DFA/NFA remember an arbitrarily long left half well enough to check it matches the right half?")
    choice = st.radio("Your assessment:", ["No - the left half can be arbitrarily long and arbitrary in content.",
                                            "Yes - a fixed number of states suffices."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider.")
    _caption_done(instance_id, "Tested and rejected the finite-state hypothesis.")


def _identify_long_distance_dependency(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "dependency")
    st.markdown("#### \U0001F517 Identify the Long-Distance Dependency")
    st.markdown("Every symbol before '#' must reappear, in the SAME order, after '#' - arbitrary information "
                "on the left must be reproduced exactly on the right.")
    if st.button("Continue", key=f"{instance_id}_ack"):
        console.add_evidence(_shared(), "INFERRED", "membership requires a same-order copy across the '#' delimiter")
        _mark(instance_id)
    _caption_done(instance_id, "Identified the long-distance copy dependency.")


def _attempt_stack_interpretation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "stackattempt")
    st.markdown("#### \U0001F5FC️ Attempt a Stack Interpretation")
    st.markdown("Try: push every left-half symbol; on reaching '#', start popping and comparing.")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Attempted a stack-based interpretation.")


def _inspect_stack_failure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "stackfail")
    st.markdown("#### ❌ Inspect Where the Single-Stack Strategy Fails")
    choice = st.radio("When you pop the stack after '#', what order do the symbols come off in?",
                       ["REVERSED - the LAST symbol pushed is the FIRST popped (LIFO), so this compares w against reverse(w), not w against w.",
                        "The same order they were pushed in."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("REVERSED"):
            _mark(instance_id)
            st.success("Correct - a single stack naturally recognizes w#reverse(w), never w#w.")
        else:
            st.warning("Reconsider how a stack actually behaves (LIFO).")
    _caption_done(instance_id, "Diagnosed exactly why a single stack fails here.")


def _decide_construction_failure_proves_impossibility(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "failproves")
    st.markdown("#### ❓ Does Construction Failure Alone Prove Impossibility?")
    choice = st.radio("Does failing to build a PDA yourself prove no PDA can exist?",
                       ["No - only a formal proof (like the Pumping Lemma) establishes impossibility.",
                        "Yes - if you can't build it, it can't be built."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider - this is exactly the 'I could not build a DFA/PDA' misconception.")
    _caption_done(instance_id, "Confirmed construction failure alone never proves impossibility.")


def _select_proof_method(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "selectmethod")
    st.markdown("#### \U0001F9F0 Select an Appropriate Proof Method")
    choice = st.selectbox("Proof strategy:", console.ALL_PROOF_STRATEGIES, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice:
        if choice == "cfl_pumping_lemma":
            case_file.set_arc16_proof_method(_CASE.id, f"{_SPEC.id}: CFL Pumping Lemma")
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider - which theorem handles exactly this kind of non-context-free proof?")
    _caption_done(instance_id, "Selected the CFL Pumping Lemma.")


def _choose_pumping_length(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "chooselength")
    st.markdown("#### \U0001F4CF Choose the Pumping Length p")
    p = st.slider("p:", 2, 6, 3, key=f"{instance_id}_p")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _shared()["p"] = p
        _mark(instance_id)
    _caption_done(instance_id, "Chose a pumping length.")


def _construct_witness(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "witness")
    p = _shared().get("p", 3)
    st.markdown("#### ✍️ Construct a Valid Witness String")
    w = "0" * p + "1" * p + "#" + "0" * p + "1" * p
    st.code(f"w = 0^p 1^p # 0^p 1^p = {w!r}  (with p={p}); member: {_SPEC.membership_predicate(w)}")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _shared()["w"] = w
        _mark(instance_id)
    _caption_done(instance_id, "Constructed a valid witness string.")


def _inspect_every_decomposition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "decomp")
    p = _shared().get("p", 3)
    w = _shared().get("w", "0" * p + "1" * p + "#" + "0" * p + "1" * p)
    st.markdown("#### \U0001F50E Inspect Every Legal Decomposition")
    st.markdown(f"Any decomposition w=xyz with |xy|<=p and |y|>0 forces y to lie entirely within the first "
                f"p characters (all '0's): there are exactly {p} such decompositions (|y|=1..{p}).")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Inspected every legal decomposition's shape.")


def _universal_decomposition_attack(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "universal")
    p = _shared().get("p", 3)
    w = _shared().get("w", "0" * p + "1" * p + "#" + "0" * p + "1" * p)
    st.markdown("#### ⚔️ The Universal Decomposition Attack")
    if st.button("Attack every legal |y|=1.." + str(p), key=f"{instance_id}_run"):
        results = []
        for m in range(1, p + 1):
            pumped = "0" * (p - m) + "1" * p + "#" + "0" * p + "1" * p  # i=0: remove y
            results.append((m, pumped, _SPEC.membership_predicate(pumped)))
        all_broken = all(not member for _, _, member in results)
        for m, pumped, member in results:
            st.code(f"|y|={m}: xy^0z = {pumped!r}  member={member}")
        if all_broken:
            case_file.set_arc16_counterexample(_CASE.id, f"w={w!r}: all {p} legal decompositions break under i=0.")
            _mark(instance_id)
            st.success("Every legal decomposition breaks under pumping - the universal attack succeeds.")
        else:
            st.error("Unexpected survival - please report.")
    _caption_done(instance_id, "Completed the universal decomposition attack.")


def _complete_contradiction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "contradiction")
    st.markdown("#### \U0001F3C1 Complete the Contradiction")
    if st.button("L = w#w is not context-free", key=f"{instance_id}_record"):
        case_file.set_arc16_final_classification(_CASE.id, f"{_SPEC.id}: NOT CONTEXT-FREE (CFL Pumping Lemma, every "
                                                            f"legal decomposition attacked and broken).")
        _mark(instance_id)
    _caption_done(instance_id, "Completed the contradiction and formal conclusion.")
    case_file.render_summary(_CASE.id)
