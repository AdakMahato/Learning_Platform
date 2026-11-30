"""Arc 16, Mission 16.7 ("The Examination Board") - dispatched by
config["mode"]. Presents sealed cases from `toc_arc16_case_pool.FINAL_CASE_POOL`
(4 cases: REGULAR, CONTEXT_FREE, NON_CONTEXT_FREE_DECIDABLE,
RECOGNIZABLE_UNDECIDABLE) - never labeled - and requires the learner to
determine, case by case, which computational path actually applies.
Cross-stage shared state (spec S28/90): the case chosen in stage 1 must
propagate correctly to every later stage.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_arc16_assessment as assess
from components.theory_of_computation import toc_arc16_case_pool as pool
from components.theory_of_computation import toc_arc16_console as console
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "arc16_examination_board"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_SHARED_KEY = "arc16_167_shared"


def _shared() -> dict[str, Any]:
    return st.session_state.setdefault(_SHARED_KEY, {})


def _current_spec() -> pool.CaseSpec:
    case_id = _shared().get("chosen_case_id", pool.FINAL_CASE_POOL[0].id)
    return pool.ALL_ARC16_CASES[case_id]


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "inspect_case")
    dispatch = {
        "inspect_case": _inspect_case,
        "form_hypothesis": _form_hypothesis,
        "generate_useful_tests": _generate_useful_tests,
        "identify_dependency_structure": _identify_dependency_structure,
        "select_weakest_model": _select_weakest_model,
        "build_model": _build_model,
        "execute_and_inspect": _execute_and_inspect,
        "attack_the_result": _attack_the_result,
        "choose_assemble_proof_strategy": _choose_assemble_proof_strategy,
        "submit_formal_classification": _submit_formal_classification,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown arc16_examination_board mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 16")
    renderer(config)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _caption_done(instance_id: str, text: str) -> None:
    if is_complete(instance_id):
        st.caption(f"✓ {text}")


def _inspect_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "inspect")
    st.markdown("#### \U0001F4C1 Sealed Case Selection")
    case_id = st.selectbox("Choose a sealed case to examine:", [c.id for c in pool.FINAL_CASE_POOL],
                            format_func=lambda cid: pool.ALL_ARC16_CASES[cid].problem_statement, key=f"{instance_id}_choice")
    if st.button("Open this case", key=f"{instance_id}_open"):
        _shared()["chosen_case_id"] = case_id
        case_file.set_arc16_case(_CASE.id, case_id, pool.ALL_ARC16_CASES[case_id].problem_statement)
        _mark(instance_id)
    spec = _current_spec()
    st.info(f"Currently examining: {spec.problem_statement}")
    console.render_case_statement(spec)
    _caption_done(instance_id, "Selected and opened a sealed case.")


def _form_hypothesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "hypothesis")
    spec = _current_spec()
    st.markdown("#### ✍️ Form a Hypothesis")
    st.info(f"Case: {spec.problem_statement}")
    text = st.text_area("Your hypothesis:", key=f"{instance_id}_text")
    if st.button("Save", key=f"{instance_id}_save") and text.strip():
        case_file.set_arc16_hypothesis(_CASE.id, f"[{spec.id}] {text.strip()}")
        _mark(instance_id)
    _caption_done(instance_id, "Formed a hypothesis for this case.")


def _generate_useful_tests(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "tests")
    spec = _current_spec()
    st.markdown("#### \U0001F9EA Generate Useful Tests")
    st.info(f"Case: {spec.problem_statement}")
    w = st.text_input("Test string:", key=f"{instance_id}_w")
    if w:
        result = spec.membership_predicate(w)
        st.code(f"membership_predicate({w!r}) -> {result}")
        if st.button("Record as evidence", key=f"{instance_id}_record"):
            case_file.set_arc16_evidence(_CASE.id, f"[{spec.id}] tested {w!r}")
            _shared().setdefault("tested", []).append((w, result))
            _mark(instance_id)
    _caption_done(instance_id, "Generated a useful test.")


def _identify_dependency_structure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "dependency")
    spec = _current_spec()
    st.markdown("#### \U0001F517 Identify the Dependency Structure")
    st.info(f"Case: {spec.problem_statement}")
    choice = st.radio("Does membership depend on BOUNDED local features, or UNBOUNDED/long-distance structure?",
                       ["Bounded/local (a small amount of memory suffices).",
                        "Unbounded/long-distance (arbitrary information must be tracked or reproduced)."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Record", key=f"{instance_id}_record") and choice:
        _mark(instance_id)
    _caption_done(instance_id, "Identified the dependency structure.")


def _select_weakest_model(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "model")
    spec = _current_spec()
    shared = _shared()
    gate_key = f"model_{spec.id}"
    st.markdown("#### \U0001F3D7️ Select the WEAKEST Sufficient Model")
    st.info(f"Case: {spec.problem_statement}")
    justification = st.text_input("Why is this sufficient (and why would a weaker model NOT suffice)?", key=f"{instance_id}_just")
    accepted = assess.render_commit_gate(
        shared=shared, gate_key=gate_key, label="Model:", options=console.ALL_MODEL_TYPES,
        is_correct=lambda c: c in spec.admissible_model_types, max_attempts=3,
        key_prefix=instance_id, on_pass_message="A valid model for this case.", spec=spec)
    if accepted and justification.strip() and not is_complete(instance_id):
        case_file.set_arc16_selected_model(_CASE.id, f"[{spec.id}] {accepted} - {justification.strip()}")
        _mark(instance_id)
    _caption_done(instance_id, "Selected and justified the weakest sufficient model.")


def _build_model(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "build")
    spec = _current_spec()
    st.markdown("#### \U0001F528 Build/Model")
    st.info(f"Case: {spec.problem_statement}")
    text = st.text_area("Describe the construction you would build (states/productions/machine sketch):", key=f"{instance_id}_text")
    if st.button("Save construction", key=f"{instance_id}_save") and text.strip():
        case_file.set_arc16_construction(_CASE.id, f"[{spec.id}] {text.strip()}")
        _mark(instance_id)
    _caption_done(instance_id, "Described a real construction sketch.")


def _execute_and_inspect(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "execute")
    spec = _current_spec()
    st.markdown("#### ▶️ Execute and Inspect")
    st.info(f"Case: {spec.problem_statement}")
    for ex in spec.reference_examples.get("positive", [])[:2] + spec.reference_examples.get("negative", [])[:2]:
        if isinstance(ex, str) and len(ex) < 80:
            st.code(f"{ex!r} -> {spec.membership_predicate(ex)}")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Executed and inspected real reference examples.")


def _attack_the_result(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "attack")
    spec = _current_spec()
    st.markdown("#### ⚔️ Attack the Result")
    st.info(f"Case: {spec.problem_statement}")
    for ex in spec.counterexample_family:
        if isinstance(ex, str) and len(ex) < 80:
            st.code(f"counterexample candidate {ex!r} -> {spec.membership_predicate(ex)}")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Attacked the result with a real adversarial case.")


def _choose_assemble_proof_strategy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "proof")
    spec = _current_spec()
    shared = _shared()
    gate_key = f"proof_{spec.id}"
    st.markdown("#### \U0001F9F0 Choose and Assemble a Proof Strategy")
    st.info(f"Case: {spec.problem_statement}")
    accepted = assess.render_commit_gate(
        shared=shared, gate_key=gate_key, label="Proof strategy:", options=console.ALL_PROOF_STRATEGIES,
        is_correct=lambda c: c == spec.proof_strategy, max_attempts=3, key_prefix=instance_id,
        on_pass_message="Correct proof strategy for this case.", spec=spec)
    if accepted and not is_complete(instance_id):
        case_file.set_arc16_proof_method(_CASE.id, f"[{spec.id}] {accepted}")
        _mark(instance_id)
    _caption_done(instance_id, "Chose and assembled the correct proof strategy.")


def _submit_formal_classification(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "submit")
    spec = _current_spec()
    shared = _shared()
    gate_key = f"classify_{spec.id}"
    st.markdown("#### \U0001F3C1 Submit Formal Classification")
    st.info(f"Case: {spec.problem_statement}")
    classifications = [pool.REGULAR, pool.CONTEXT_FREE, "NOT_CONTEXT_FREE", "DECIDABLE",
                        pool.RECOGNIZABLE_UNDECIDABLE, pool.NOT_RECOGNIZABLE]
    accepted = assess.render_commit_gate(
        shared=shared, gate_key=gate_key, label="Final classification:", options=classifications,
        is_correct=lambda c: c == spec.expected_classification, max_attempts=2, key_prefix=instance_id,
        on_pass_message="Correct classification.", spec=spec)
    if accepted and not is_complete(instance_id):
        case_file.set_arc16_final_classification(_CASE.id, f"[{spec.id}] {accepted}")
        _mark(instance_id)
    _caption_done(instance_id, "Submitted a formal classification for this sealed case.")
    case_file.render_summary(_CASE.id)
