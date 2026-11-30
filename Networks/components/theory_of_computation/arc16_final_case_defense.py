"""Arc 16, Mission 16.8 ("The Case You Haven't Seen") - dispatched by
config["mode"]. MODE B: final independent assessment. A single fully
unfamiliar case is selected deterministically (once per session, from
`toc_arc16_case_pool.FINAL_CASE_POOL`) and never re-rolled; every later
stage reads state written by an earlier one via the shared session key
`arc16_168_shared` (never a local variable) - the exact propagation
discipline spec S28/90 requires, mirroring Arc 15's
`arc15_capstone_shared` pattern. No class/model/theorem/direction is
ever revealed by this module's own text.
"""

from __future__ import annotations

import random
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_arc16_assessment as assess
from components.theory_of_computation import toc_arc16_case_pool as pool
from components.theory_of_computation import toc_arc16_console as console
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "arc16_final_case_defense"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_SHARED_KEY = "arc16_168_shared"

_CLASSIFICATIONS = [pool.REGULAR, pool.CONTEXT_FREE, "NOT_CONTEXT_FREE", "DECIDABLE",
                     pool.RECOGNIZABLE_UNDECIDABLE, pool.NOT_RECOGNIZABLE]


def _shared() -> dict[str, Any]:
    return st.session_state.setdefault(_SHARED_KEY, {})


def _current_spec() -> pool.CaseSpec:
    shared = _shared()
    if "case_id" not in shared:
        seed_key = "arc16_168_seed"
        if seed_key not in st.session_state:
            st.session_state[seed_key] = random.randint(0, 1_000_000_000)
        rng = random.Random(st.session_state[seed_key])
        shared["case_id"] = rng.choice([c.id for c in pool.FINAL_CASE_POOL])
    return pool.ALL_ARC16_CASES[shared["case_id"]]


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "receive_case")
    dispatch = {
        "receive_case": _receive_case,
        "formalize_the_question": _formalize_the_question,
        "form_hypothesis": _form_hypothesis,
        "run_experiments": _run_experiments,
        "select_model": _select_model,
        "construct_the_artifact": _construct_the_artifact,
        "execute_and_attack": _execute_and_attack,
        "diagnose_and_repair": _diagnose_and_repair,
        "select_proof_strategy": _select_proof_strategy,
        "assemble_proof_and_classification": _assemble_proof_and_classification,
        "final_defense": _final_defense,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown arc16_final_case_defense mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 16")
    renderer(config)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _caption_done(instance_id: str, text: str) -> None:
    if is_complete(instance_id):
        st.caption(f"✓ {text}")


def _receive_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "receive")
    spec = _current_spec()
    st.markdown("#### \U0001F4E5 Receive the Case")
    st.warning("This is the final, fully unfamiliar case. No hints, labels, or prior classification will be shown.")
    console.render_case_statement(spec)
    if st.button("Accept this case", key=f"{instance_id}_accept"):
        case_file.set_arc16_case(_CASE.id, spec.id, spec.problem_statement)
        _mark(instance_id)
    _caption_done(instance_id, "Accepted the final case.")


def _formalize_the_question(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "formalize")
    spec = _current_spec()
    st.markdown("#### \U0001F4CB Formalize the Question")
    st.info(f"Case: {spec.problem_statement}")
    text = st.text_area("State precisely what must be determined about this language (input alphabet, membership question):",
                         key=f"{instance_id}_text")
    if st.button("Save", key=f"{instance_id}_save") and text.strip():
        _shared()["formalization"] = text.strip()
        _mark(instance_id)
    _caption_done(instance_id, "Formalized the question precisely.")


def _form_hypothesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "hypothesis")
    spec = _current_spec()
    st.markdown("#### ✍️ Form a Hypothesis")
    if "formalization" in _shared():
        st.caption(f"Your formalization: {_shared()['formalization']}")
    text = st.text_area("Your initial hypothesis about this language's class:", key=f"{instance_id}_text")
    if st.button("Save", key=f"{instance_id}_save") and text.strip():
        _shared()["hypothesis"] = text.strip()
        case_file.set_arc16_hypothesis(_CASE.id, f"[{spec.id}] {text.strip()}")
        _mark(instance_id)
    _caption_done(instance_id, "Formed a hypothesis.")


def _run_experiments(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "experiments")
    spec = _current_spec()
    st.markdown("#### \U0001F9EA Run Experiments")
    st.caption(f"Hypothesis on record: {_shared().get('hypothesis', '(none yet)')}")
    w = st.text_input("Test string:", key=f"{instance_id}_w")
    tested = _shared().setdefault("tested", [])
    if w and st.button("Test", key=f"{instance_id}_test"):
        result = spec.membership_predicate(w)
        tested.append((w, result))
        st.code(f"membership_predicate({w!r}) -> {result}")
        console.add_evidence(_shared(), "OBSERVED", f"{w!r} -> {result}")
    for w, result in tested[-5:]:
        st.caption(f"tested: {w!r} -> {result}")
    if len(tested) >= 3 and st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Ran at least 3 real experiments.")


def _select_model(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "model")
    spec = _current_spec()
    st.markdown("#### \U0001F3D7️ Select a Model")
    st.caption(f"Experiments on record: {len(_shared().get('tested', []))}")
    choice = st.selectbox("Model type:", console.ALL_MODEL_TYPES, key=f"{instance_id}_choice", index=None)
    if st.button("Save", key=f"{instance_id}_save") and choice:
        _shared()["selected_model"] = choice
        case_file.set_arc16_selected_model(_CASE.id, f"[{spec.id}] {choice}")
        _mark(instance_id)
    _caption_done(instance_id, "Selected a model.")


def _construct_the_artifact(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "construct")
    spec = _current_spec()
    st.markdown("#### \U0001F528 Construct the Artifact")
    st.caption(f"Model selected: {_shared().get('selected_model', '(none)')}")
    text = st.text_area("Describe the construction that implements your selected model for this case:", key=f"{instance_id}_text")
    if st.button("Save", key=f"{instance_id}_save") and text.strip():
        _shared()["construction"] = text.strip()
        case_file.set_arc16_construction(_CASE.id, f"[{spec.id}] {text.strip()}")
        _mark(instance_id)
    _caption_done(instance_id, "Constructed a real artifact description.")


def _execute_and_attack(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "attack")
    spec = _current_spec()
    st.markdown("#### ⚔️ Execute and Attack")
    st.caption(f"Construction on record: {_shared().get('construction', '(none)')}")
    results = []
    for w in spec.counterexample_family:
        if isinstance(w, str) and len(w) < 80:
            results.append((w, spec.membership_predicate(w)))
            st.code(f"attack candidate {w!r} -> {results[-1][1]}")
    if results and st.button("Record attack results", key=f"{instance_id}_record"):
        _shared()["attack_results"] = results
        case_file.set_arc16_counterexample(_CASE.id, f"[{spec.id}] {len(results)} attack candidates tested.")
        _mark(instance_id)
    _caption_done(instance_id, "Executed the construction and attacked it with real candidates.")


def _diagnose_and_repair(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "diagnose")
    spec = _current_spec()
    st.markdown("#### \U0001F527 Diagnose and Repair")
    attack_results = _shared().get("attack_results", [])
    st.caption(f"Attack candidates on record: {len(attack_results)}")
    text = st.text_area("Did any attack candidate reveal a flaw in your model or construction? "
                         "Explain your diagnosis (or confirm none was found):", key=f"{instance_id}_text")
    if st.button("Save", key=f"{instance_id}_save") and text.strip():
        _shared()["diagnosis"] = text.strip()
        _mark(instance_id)
    _caption_done(instance_id, "Diagnosed the construction against the attack results.")


def _select_proof_strategy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "proofstrategy")
    spec = _current_spec()
    st.markdown("#### \U0001F9F0 Select a Formal Proof Strategy")
    st.caption(f"Diagnosis on record: {_shared().get('diagnosis', '(none)')}")
    choice = st.selectbox("Proof strategy:", console.ALL_PROOF_STRATEGIES, key=f"{instance_id}_choice", index=None)
    if st.button("Save", key=f"{instance_id}_save") and choice:
        _shared()["proof_strategy"] = choice
        case_file.set_arc16_proof_method(_CASE.id, f"[{spec.id}] {choice}")
        _mark(instance_id)
    _caption_done(instance_id, "Selected a formal proof strategy.")


def _assemble_proof_and_classification(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "assemble")
    spec = _current_spec()
    shared = _shared()
    gate_key = f"classify_{spec.id}"
    st.markdown("#### \U0001F9E9 Assemble the Proof and Classification")
    st.caption(f"Proof strategy on record: {shared.get('proof_strategy', '(none)')}")
    limitations = st.text_area("State any limitations of your evidence/proof (reference a real string you "
                                "tested, or a real symbol from this case's alphabet):", key=f"{instance_id}_limits")
    accepted = assess.render_commit_gate(
        shared=shared, gate_key=gate_key, label="Final classification:", options=_CLASSIFICATIONS,
        is_correct=lambda c: c == spec.expected_classification, max_attempts=2, key_prefix=instance_id,
        on_pass_message="Classification accepted.", spec=spec)
    valid_limitations = assess.defense_text_references_case(limitations, spec, shared.get("tested"))
    if limitations.strip() and not valid_limitations:
        st.caption("Reference something specific to this case (a string you tested, a real alphabet symbol, or "
                   "your chosen model/proof strategy) - generic text alone will not be accepted below.")
    if accepted and valid_limitations and not is_complete(instance_id):
        shared["classification"] = accepted
        shared["limitations"] = limitations.strip()
        _mark(instance_id)
    _caption_done(instance_id, "Assembled a classification with stated limitations.")


def _final_defense(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "defense")
    spec = _current_spec()
    st.markdown("#### \U0001F3C1 Final Defense")
    shared = _shared()
    required = ["formalization", "hypothesis", "tested", "selected_model", "construction",
                "attack_results", "diagnosis", "proof_strategy", "classification", "limitations"]
    missing = [k for k in required if not shared.get(k)]
    if missing:
        st.warning(f"Incomplete defense - missing: {', '.join(missing)}. Return to the earlier stages.")
        return
    st.markdown("**Claim:** " + shared["classification"])
    st.markdown("**Evidence:** " + f"{len(shared['tested'])} experiments; {len(shared['attack_results'])} attack candidates")
    st.markdown("**Model:** " + shared["selected_model"])
    st.markdown("**Construction:** " + shared["construction"])
    st.markdown("**Attack/Diagnosis:** " + shared["diagnosis"])
    st.markdown("**Proof Method:** " + shared["proof_strategy"])
    st.markdown("**Limitations:** " + shared["limitations"])
    # By this stage the classification was already gated (attempt-limited,
    # evidence-reviewed on lockout) in _assemble_proof_and_classification -
    # this is a real consequence check, not a second independent guess.
    correct = shared["classification"] == spec.expected_classification
    if st.button("Submit Final Defense", key=f"{instance_id}_submit"):
        defense = (f"CLAIM: {shared['classification']} | MODEL: {shared['selected_model']} | "
                   f"PROOF METHOD: {shared['proof_strategy']} | LIMITATIONS: {shared['limitations']} | "
                   f"CORRECT: {correct}")
        case_file.set_arc16_final_defense(_CASE.id, f"[{spec.id}] {defense}")
        case_file.set_arc16_final_classification(_CASE.id, f"[{spec.id}] {shared['classification']}")
        _mark(instance_id)
        if correct:
            st.success("Final defense submitted and matches the correct classification.")
        else:
            st.error("Final defense submitted, but the classification does not match the evidence gathered. "
                      "This is recorded honestly in your Case File.")
    _caption_done(instance_id, "Submitted a complete final defense.")
    case_file.render_summary(_CASE.id)
