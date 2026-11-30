"""Arc 16, Mission 16.1 ("Open the Case") - dispatched by config["mode"].
Investigation-training mode (spec S5 MODE A): scaffolded, but genuine
reasoning is still required at every step. Uses the real REGULAR case
from `toc_arc16_case_pool` - never revealing its classification.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_arc16_case_pool as pool
from components.theory_of_computation import toc_arc16_console as console
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "arc16_open_the_case"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_SPEC = pool.CASE_REGULAR


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "identify_input_universe")
    dispatch = {
        "identify_input_universe": _identify_input_universe,
        "identify_alphabet_valid_strings": _identify_alphabet_valid_strings,
        "generate_positive_examples": _generate_positive_examples,
        "generate_negative_examples": _generate_negative_examples,
        "identify_membership_dependency": _identify_membership_dependency,
        "estimate_required_memory": _estimate_required_memory,
        "choose_candidate_model": _choose_candidate_model,
        "distinguish_evidence_from_proof": _distinguish_evidence_from_proof,
        "write_first_hypothesis": _write_first_hypothesis,
        "formulate_investigation_plan": _formulate_investigation_plan,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown arc16_open_the_case mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 16")
    renderer(config)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _caption_done(instance_id: str, text: str) -> None:
    if is_complete(instance_id):
        st.caption(f"✓ {text}")


def _identify_input_universe(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "universe")
    st.markdown("#### \U0001F575️ Open a New Case")
    console.render_case_statement(_SPEC, show_examples=False)
    choice = st.radio("What kind of object is a single 'input' to this problem?",
                       ["A finite string over a fixed alphabet.", "A pair of machines.", "A grammar."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("A finite string"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider - look at the problem statement again.")
    _caption_done(instance_id, "Identified the input universe.")


def _identify_alphabet_valid_strings(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "alphabet")
    st.markdown("#### \U0001F524 Alphabet and Valid Strings")
    console.render_case_statement(_SPEC, show_examples=False)
    picks = st.multiselect("Which symbols actually appear in this problem's alphabet?",
                            ["0", "1", "2", "a", "b", "#"], key=f"{instance_id}_picks")
    if st.button("Check", key=f"{instance_id}_check"):
        if set(picks) == set(_SPEC.alphabet):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider - check the problem statement's own symbols.")
    _caption_done(instance_id, "Identified the real alphabet.")


def _generate_positive_examples(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "posex")
    st.markdown("#### ➕ Generate Positive Examples")
    w = st.text_input("Enter a string you believe IS in the set:", key=f"{instance_id}_w")
    if w:
        result = _SPEC.membership_predicate(w)
        st.code(f"membership_predicate({w!r}) -> {result}")
        if result and st.button("Record as OBSERVED evidence", key=f"{instance_id}_add"):
            shared = _shared()
            console.add_evidence(shared, "OBSERVED", f"{w!r} is a member")
            case_file.set_arc16_evidence(_CASE.id, f"Member examples include {w!r}.")
            _mark(instance_id)
    _caption_done(instance_id, "Generated a real positive example.")


def _generate_negative_examples(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "negex")
    st.markdown("#### ➖ Generate Negative Examples")
    w = st.text_input("Enter a string you believe is NOT in the set:", key=f"{instance_id}_w")
    if w:
        result = _SPEC.membership_predicate(w)
        st.code(f"membership_predicate({w!r}) -> {result}")
        if not result and st.button("Record as OBSERVED evidence", key=f"{instance_id}_add"):
            console.add_evidence(_shared(), "OBSERVED", f"{w!r} is NOT a member")
            _mark(instance_id)
    _caption_done(instance_id, "Generated a real negative example.")


def _identify_membership_dependency(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "dependency")
    st.markdown("#### \U0001F50D What Does Membership Depend On?")
    picks = st.multiselect("Based on your examples, membership seems to depend on:",
                            ["The total length of w.", "Some count of a symbol, modulo a small number.",
                             "What the string ends with.", "Whether w is a palindrome."],
                            key=f"{instance_id}_picks")
    if st.button("Record this inference", key=f"{instance_id}_record") and picks:
        console.add_evidence(_shared(), "INFERRED", "; ".join(picks))
        _mark(instance_id)
    _caption_done(instance_id, "Recorded an inference about membership dependency.")


def _estimate_required_memory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "memory")
    st.markdown("#### \U0001F9E0 Estimate Required Memory")
    choice = st.radio("Does answering this question seem to require UNBOUNDED memory, or a FIXED, finite amount?",
                       ["A fixed, finite amount - a small counter and a short memory of recent symbols suffice.",
                        "Unbounded - you'd need to remember the whole string."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("A fixed"):
            _mark(instance_id)
            st.success("Correct - modulo counting and a short suffix memory are both bounded.")
        else:
            st.warning("Reconsider - re-examine what your inference from the previous stage actually requires.")
    _caption_done(instance_id, "Estimated the required memory.")


def _choose_candidate_model(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "candidate")
    st.markdown("#### \U0001F3D7️ Choose a Candidate Model")
    choice = st.selectbox("Candidate computational model:", console.ALL_MODEL_TYPES, key=f"{instance_id}_choice", index=None)
    if st.button("Record this choice", key=f"{instance_id}_record") and choice:
        case_file.set_arc16_selected_model(_CASE.id, f"Candidate model for {_SPEC.id}: {choice}")
        _mark(instance_id)
    _caption_done(instance_id, "Chose a candidate computational model.")


def _distinguish_evidence_from_proof(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "evidenceproof")
    st.markdown("#### ⚖️ Evidence vs. Proof")
    st.markdown("You've now tested several strings and they all agreed with your inference.")
    choice = st.radio("Have you PROVEN your hypothesis?",
                       ["No - every test agreeing is evidence, not a proof of the general rule.",
                        "Yes - enough passing tests constitute a proof."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - this is exactly the trap: what theorem have you actually established? None yet.")
        else:
            st.warning("Reconsider - testing enough strings never proves correctness.")
    _caption_done(instance_id, "Distinguished evidence from proof.")


def _write_first_hypothesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "hypothesis")
    st.markdown("#### ✍️ Write Your First Hypothesis")
    text = st.text_area("State your current hypothesis about this language, in your own words:", key=f"{instance_id}_text")
    if st.button("Save hypothesis", key=f"{instance_id}_save") and text.strip():
        case_file.set_arc16_hypothesis(_CASE.id, text.strip())
        console.add_evidence(_shared(), "INFERRED", f"Hypothesis: {text.strip()}")
        _mark(instance_id)
    _caption_done(instance_id, "Wrote a first hypothesis.")


def _formulate_investigation_plan(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "plan")
    st.markdown("#### \U0001F5FA️ Formulate an Investigation Plan")
    st.markdown("Review your Evidence Board before moving on:")
    console.render_evidence_board(_shared())
    if st.button("I have a plan - continue the investigation", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Formulated an investigation plan.")
    case_file.render_summary(_CASE.id)


def _shared() -> dict[str, Any]:
    return st.session_state.setdefault("arc16_161_shared", {})
