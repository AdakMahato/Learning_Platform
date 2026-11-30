"""Arc 16, Mission 16.6 ("When No Decider Can Exist") - dispatched by
config["mode"]. Uses the real wrapped-A_TM case K from
`toc_arc16_case_pool`, reusing Arc 15's own recognizer/reduction engines
directly - never a fresh, unrelated undecidability construction.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_reference as ref
from components.theory_of_computation import toc_decidability_model as dm
from components.theory_of_computation import toc_reduction_model as red
from components.theory_of_computation import toc_arc16_case_pool as pool
from components.theory_of_computation import toc_arc16_console as console
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "arc16_no_decider"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_SPEC = pool.CASE_RECOGNIZABLE_UNDECIDABLE


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "parse_machine_input_encoding")
    dispatch = {
        "parse_machine_input_encoding": _parse_machine_input_encoding,
        "identify_operational_question": _identify_operational_question,
        "build_inspect_recognizer_behavior": _build_inspect_recognizer_behavior,
        "observe_nontermination_on_nonmembers": _observe_nontermination_on_nonmembers,
        "distinguish_recognizer_from_decider": _distinguish_recognizer_from_decider,
        "choose_proof_strategy": _choose_proof_strategy,
        "construct_source_problem": _construct_source_problem,
        "construct_mapping_function": _construct_mapping_function,
        "prove_function_computable": _prove_function_computable,
        "verify_membership_equivalence": _verify_membership_equivalence,
        "inspect_broken_reduction": _inspect_broken_reduction,
        "distinguish_reduction_from_rice": _distinguish_reduction_from_rice,
        "formal_classification_and_defense": _formal_classification_and_defense,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown arc16_no_decider mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 16")
    renderer(config)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _caption_done(instance_id: str, text: str) -> None:
    if is_complete(instance_id):
        st.caption(f"✓ {text}")


def _parse_machine_input_encoding(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "parse")
    st.markdown("#### \U0001F50D Parse the Machine/Input Encoding")
    console.render_case_statement(_SPEC, show_examples=False)
    parsed = pool.unwrap_case_k_instance(pool._K_POSITIVE_1)
    st.code(f"unwrap(example) -> machine with {len(parsed[0].states)} states, input {parsed[1]!r}")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Parsed a real wrapped machine/input encoding.")


def _identify_operational_question(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "question")
    st.markdown("#### ❓ Identify the Operational Question")
    choice = st.radio("What does membership in K actually ask?",
                       ["Whether the wrapped machine M accepts the wrapped input w.",
                        "Whether M halts on w, regardless of verdict.",
                        "Whether M has an even number of states."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Whether the wrapped"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider the problem statement.")
    _caption_done(instance_id, "Identified the real operational question.")


def _build_inspect_recognizer_behavior(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "recognizer")
    st.markdown("#### \U0001F916 Build/Inspect Recognizer Behavior")
    if st.button("Run recognizer on a real positive example", key=f"{instance_id}_run"):
        parsed = pool.unwrap_case_k_instance(pool._K_POSITIVE_1)
        v = dm.recognize_a_tm(parsed[0], parsed[1], 500)
        st.code(f"{v.status}: {v.explanation}")
        if v.status == dm.STATUS_ACCEPT:
            _mark(instance_id)
    _caption_done(instance_id, "Built and ran a real recognizer.")


def _observe_nontermination_on_nonmembers(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "nontermination")
    st.markdown("#### ♾️ Observe Possible Nontermination")
    if st.button("Run recognizer on a genuinely looping wrapped instance", key=f"{instance_id}_run"):
        parsed = pool.unwrap_case_k_instance(pool._K_LOOPING)
        v = dm.recognize_a_tm(parsed[0], parsed[1], 200)
        st.code(f"{v.status}: {v.explanation}")
        if v.status == dm.STATUS_STILL_RUNNING:
            _mark(instance_id)
    _caption_done(instance_id, "Observed real nontermination on a non-member.")


def _distinguish_recognizer_from_decider(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "distinguish")
    st.markdown("#### ⚖️ Distinguish Recognizer From Decider")
    choice = st.radio("Is the machine you just ran a decider for K?",
                       ["No - it can run forever on some non-members.", "Yes - it always halts."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider your previous observation.")
    _caption_done(instance_id, "Distinguished recognizer from decider for K.")


def _choose_proof_strategy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "strategy")
    st.markdown("#### \U0001F9F0 Choose Your Proof Strategy")
    st.markdown("You must decide: is K undecidable via a MAPPING REDUCTION, or via RICE'S THEOREM? "
                "Neither is named for you.")
    choice = st.selectbox("Strategy:", console.ALL_PROOF_STRATEGIES, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice:
        if choice == "mapping_reduction":
            case_file.set_arc16_proof_method(_CASE.id, f"{_SPEC.id}: mapping reduction (HALT <=m K)")
            _mark(instance_id)
            st.success("Correct - K is essentially A_TM, reachable directly from HALT.")
        else:
            st.warning("Reconsider - is K's own definition already a semantic property question, or a direct "
                       "acceptance question reducible from something already known undecidable?")
    _caption_done(instance_id, "Chose the mapping-reduction strategy.")


def _construct_source_problem(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "source")
    st.markdown("#### \U0001F3D7️ Construct the Source Problem")
    st.markdown("Source: HALT = {<M,w> : M halts on w} - already proved undecidable in Arc 15.")
    if st.button("Continue", key=f"{instance_id}_ack"):
        case_file.set_arc16_hypothesis(_CASE.id, f"{_SPEC.id}: reducing from HALT.")
        _mark(instance_id)
    _caption_done(instance_id, "Identified the source problem HALT.")


def _construct_mapping_function(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "mapping")
    st.markdown("#### \U0001F517 Construct the Mapping Function")
    machine_key = st.selectbox("M:", ["odd_number_of_ones", "looping_machine"], key=f"{instance_id}_m")
    w = st.text_input("w:", value="0", key=f"{instance_id}_w")
    if st.button("Build f(<M,w>)", key=f"{instance_id}_build"):
        machine = ref.ALL_REFERENCE_MACHINES[machine_key]
        n = red.build_halt_to_atm_machine(machine, w)
        wrapped = pool.wrap_case_k_instance(n, "0")
        st.code(f"f(<M,w>) = wrap(N, x0) - N has {len(n.states)} states. Wrapped length: {len(wrapped)} chars.")
        st.session_state[f"{instance_id}_lastM"] = machine_key
        st.session_state[f"{instance_id}_lastw"] = w
        _mark(instance_id)
    _caption_done(instance_id, "Constructed a real mapping function f(<M,w>).")


def _prove_function_computable(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "computable")
    st.markdown("#### ⚙️ Prove the Function Is Computable")
    st.markdown("f builds N purely from M's transition table and w - a fixed, terminating procedure that never "
                "runs M itself (verified in Arc 15's own reduction engine).")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Confirmed the mapping function is computable.")


def _verify_membership_equivalence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "equivalence")
    st.markdown("#### ✅ Verify Membership Equivalence")
    machine_key = st.selectbox("M:", ["odd_number_of_ones", "looping_machine"], key=f"{instance_id}_m")
    w = st.text_input("w:", value="0", key=f"{instance_id}_w")
    if st.button("Check <M,w> in HALT iff f(<M,w>) in K", key=f"{instance_id}_run"):
        machine = ref.ALL_REFERENCE_MACHINES[machine_key]
        in_halt, in_atm, n_status = red.halt_to_atm_membership(machine, w, "0", 1500)
        st.code(f"<M,w> in HALT: {in_halt}  |  <N,x0> in A_TM (~= f(<M,w>) in K): {in_atm}  (N status: {n_status})")
        if in_halt == in_atm:
            case_file.set_arc16_selected_model(_CASE.id, f"{_SPEC.id}: mapping_reduction (HALT<=m K), equivalence verified for {machine_key}/{w!r}.")
            _mark(instance_id)
    _caption_done(instance_id, "Verified membership equivalence on a real case.")


def _inspect_broken_reduction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "broken")
    st.markdown("#### \U0001F41B Inspect a Deliberately Broken Reduction")
    result = red.check_reduction("HALT", "K", [("case1", True, False)], source_known_undecidable=True)
    st.code(f"Broken reduction (equivalence deliberately violated): conclusion_valid={result.conclusion_valid}")
    st.markdown(result.explanation)
    choice = st.radio("What's wrong with this reduction?",
                       ["Membership equivalence fails - the claimed direction doesn't actually preserve membership.",
                        "Nothing - it's a valid reduction."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Membership"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider.")
    _caption_done(instance_id, "Diagnosed a deliberately broken reduction.")


def _distinguish_reduction_from_rice(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "vsrice")
    st.markdown("#### ⚖️ Reduction vs. Rice's Theorem")
    choice = st.radio("Why is a direct mapping reduction the right tool here, rather than Rice's Theorem?",
                       ["K asks about a SPECIFIC acceptance behavior on a specific wrapped instance - it's most "
                        "directly reached by reduction from HALT/A_TM; Rice generalizes to ARBITRARY semantic "
                        "properties, which is more machinery than this specific case needs.",
                        "Rice's Theorem never applies to any acceptance question."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("K asks"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider.")
    _caption_done(instance_id, "Distinguished the reduction approach from Rice's Theorem.")


def _formal_classification_and_defense(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "defense")
    st.markdown("#### \U0001F3C1 Formal Classification and Defense")
    if st.button("K is recognizable but undecidable (HALT <=m K)", key=f"{instance_id}_record"):
        case_file.set_arc16_final_classification(_CASE.id, f"{_SPEC.id}: RECOGNIZABLE_UNDECIDABLE (real recognizer "
                                                            f"built; HALT <=m K verified via a real constructed reduction).")
        _mark(instance_id)
    _caption_done(instance_id, "Reached the formal classification and defense.")
    case_file.render_summary(_CASE.id)
