"""Arc 14, Mission 14.7 ("Machines That Describe Machines") - dispatched
by config["mode"]. ALSO the "toc_tm_encoding_lab" Sandbox signature system
(mode "sandbox_explore"). The lead-in to universal computation (spec S16):
machine description -> encoded string -> data, built up piece by piece
before Mission 14.8's full Universal Machine.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, tm_graph, toc_tape_view
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_tm_encoding as enc
from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_reference as ref
from components.theory_of_computation import toc_tm_universal as uni

_NAMESPACE = "tm_encoding_lab"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_DEMO = ref.ALL_REFERENCE_MACHINES["flip_first_bit"]


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "transition_rule_as_data")
    dispatch = {
        "transition_rule_as_data": _render_transition_rule_as_data,
        "encode_a_state": _render_encode_a_state,
        "encode_a_symbol": _render_encode_a_symbol,
        "encode_a_transition": _render_encode_a_transition,
        "encode_entire_machine": _render_encode_entire_machine,
        "encode_machine_plus_input": _render_encode_machine_plus_input,
        "interpreter_idea": _render_interpreter_idea,
        "simulate_one_step": _render_simulate_one_step,
        "simulated_tape": _render_simulated_tape,
        "machine_as_data": _render_machine_as_data,
        "compare_direct_and_simulated": _render_compare_direct_and_simulated,
        "universal_machine_concept": _render_universal_machine_concept,
        "sandbox_explore": _render_sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_encoding_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 14")
    renderer(config)


def _render_transition_rule_as_data(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📇 A Transition Rule as Data")
    t = _DEMO.transitions[0]
    st.markdown(f"As a rule: `{toc_tape_view.transition_text(t)}`")
    real = enc.FIELD_SEP.join([t.from_state, t.read_symbol, t.write_symbol, t.direction, t.to_state])
    decoy_a = enc.FIELD_SEP.join([t.to_state, t.read_symbol, t.write_symbol, t.direction, t.from_state])
    decoy_b = enc.FIELD_SEP.join([t.from_state, t.write_symbol, t.read_symbol, t.direction, t.to_state])
    options = sorted({real, decoy_a, decoy_b})
    choice = st.radio("Which string is the correct plain-text encoding of this exact rule "
                       "(field order: from_state, read, write, direction, to_state)?",
                       options, key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == real:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider the required field order.")
    if is_complete(instance_id):
        st.caption("✓ Identified one real transition's correct plain-text encoding.")


def _render_encode_a_state(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔤 Encode a State")
    st.markdown(f"A state is just a name - here, one of: `{enc.ITEM_SEP.join(_DEMO.states)}`")
    st.caption(f"But the encoding scheme reserves certain characters as separators: "
               f"{enc.FIELD_SEP!r} (fields), {enc.ITEM_SEP!r} (items), {enc.SECTION_SEP!r} (sections).")
    candidates = [_DEMO.states[0], f"q{enc.FIELD_SEP}bad", f"q{enc.SECTION_SEP}bad", "q_ok_name"]
    picks = st.multiselect("Which of these would be UNSAFE to use as a real state name under this scheme "
                            "(would break decoding)?", candidates, key=f"{instance_id}_picks")
    unsafe = {c for c in candidates if enc.FIELD_SEP in c or enc.ITEM_SEP in c or enc.SECTION_SEP in c}
    if st.button("Check", key=f"{instance_id}_check"):
        if set(picks) == unsafe:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - a state name may never contain a reserved separator character.")
        else:
            st.warning(f"Reconsider - check each candidate against the reserved separators above.")
    if is_complete(instance_id):
        st.caption("✓ Identified which names are safe to encode.")


def _render_encode_a_symbol(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔡 Encode a Symbol")
    real_alphabet = set(_DEMO.tape_alphabet)
    candidates = sorted(real_alphabet | {"Z", "Q"})
    picks = st.multiselect(f"Which of these are ACTUALLY in this machine's real tape alphabet Γ (some are decoys)?",
                            candidates, key=f"{instance_id}_picks")
    if st.button("Check", key=f"{instance_id}_check"):
        if set(picks) == real_alphabet:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct - Γ = {{{enc.ITEM_SEP.join(_DEMO.tape_alphabet)}}}.")
        else:
            st.warning("Reconsider - check each candidate against the real machine's own tape alphabet.")
    if is_complete(instance_id):
        st.caption("✓ Encoded the tape alphabet as plain text.")


def _render_encode_a_transition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➡️ Encode a Transition")
    t = _DEMO.transitions[1] if len(_DEMO.transitions) > 1 else _DEMO.transitions[0]
    st.markdown(f"Rule: `{toc_tape_view.transition_text(t)}`")
    fields = [t.from_state, t.read_symbol, t.write_symbol, t.direction, t.to_state]
    labels = ["from_state", "read_symbol", "write_symbol", "direction", "to_state"]
    order = []
    remaining = list(zip(labels, fields))
    for i in range(len(fields)):
        pick = st.selectbox(f"Field {i + 1} (separated by {enc.FIELD_SEP!r}):", [""] + [f"{lb}={fv}" for lb, fv in remaining],
                             key=f"{instance_id}_pos{i}")
        if pick:
            order.append(pick.split("=", 1)[1])
            remaining = [(lb, fv) for lb, fv in remaining if f"{lb}={fv}" != pick]
    if st.button("Check order", key=f"{instance_id}_check") and len(order) == len(fields):
        real = enc.FIELD_SEP.join(fields)
        built = enc.FIELD_SEP.join(order)
        if built == real:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct: `{built}`")
        else:
            st.warning("Not the required field order - try again.")
    if is_complete(instance_id):
        st.caption("✓ Encoded one full transition, field by field.")


def _render_encode_entire_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗂️ Encode an Entire Machine")
    encoded = enc.encode(_DEMO)
    st.code(encoded, language=None)
    real_count = len(encoded.split(enc.SECTION_SEP))
    guess = st.number_input(f"How many {enc.SECTION_SEP!r}-delimited sections does this real encoding have "
                             f"(states, input alphabet, tape alphabet, blank, start, accept, reject, transitions)?",
                             min_value=1, max_value=20, step=1, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if int(guess) == real_count:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct - {real_count} sections, verified by actually splitting the real encoded string.")
        else:
            st.warning(f"Recount by literally splitting the string above on {enc.SECTION_SEP!r}.")
    if is_complete(instance_id):
        st.caption("✓ Encoded a complete, real machine as one string and counted its real sections.")


def _render_encode_machine_plus_input(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧾 Encode Machine + Input: ⟨M, w⟩")
    w = st.selectbox("Input w", ["0", "1"], key=f"{instance_id}_w")
    encoded = enc.encode(_DEMO)
    combined = f"{encoded}||{w}"
    st.code(combined, language=None)
    st.caption("⟨M, w⟩ is just the machine's encoding and the input, packaged together as one string.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Packaged a machine and an input together as ⟨M, w⟩.")


def _render_interpreter_idea(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💡 The Interpreter Idea")
    st.caption("A general procedure needs these two steps, but in which order?")
    steps = ["DECODE the encoded machine back into states/transitions",
             "SIMULATE it by looking up the matching transition at every step"]
    first = st.selectbox("Step 1:", [""] + steps, key=f"{instance_id}_first")
    second = st.selectbox("Step 2:", [""] + steps, key=f"{instance_id}_second")
    if st.button("Check", key=f"{instance_id}_check") and first and second:
        if first == steps[0] and second == steps[1]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - decode first, then simulate. Never by already knowing what the machine does.")
        else:
            st.warning("Reconsider the order - can you simulate a machine before decoding what its states/transitions even are?")
    if is_complete(instance_id):
        st.caption("✓ Ordered the two-step interpreter idea correctly.")


def _render_simulate_one_step(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 👣 Simulate One Step")
    st.caption(f"Real machine's own transitions (from the decoded description):")
    for t in _DEMO.transitions:
        st.code(toc_tape_view.transition_text(t), language=None)
    pred = st.selectbox("Which of these real transitions will the interpreter apply on input '1', step 1?",
                         [""] + [toc_tape_view.transition_text(t) for t in _DEMO.transitions], key=f"{instance_id}_pred")
    if st.button("Reveal", key=f"{instance_id}_reveal") and pred:
        encoded = enc.encode(_DEMO)
        result = uni.simulate_universal(encoded, "1", max_steps=1)
        real_text = toc_tape_view.transition_text(result.records[1].interpreted_transition)
        st.code(f"real interpreted transition: {real_text}", language=None)
        if pred == real_text:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Your prediction matched the real interpreted step.")
        else:
            st.warning("Your prediction didn't match - compare the real interpreted transition above.")
    if is_complete(instance_id):
        st.caption("✓ Predicted and verified one real decoded interpreter step.")


def _render_simulated_tape(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📼 The Simulated Tape")
    encoded = enc.encode(_DEMO)
    result = uni.simulate_universal(encoded, "1", max_steps=5)
    step = st.slider("Universal step", 0, len(result.records) - 1, 0, key=f"{instance_id}_step")
    toc_tape_view.render_tape(result.records[step].simulated_configuration)
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected the simulated machine's real tape at a real step.")


def _render_machine_as_data(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📦 Machine as Data")
    choice = st.radio("Once encoded, what IS a machine description?",
                       ["Something fundamentally different from ordinary input", "Just another string - data, exactly like any other input"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "Just another string" in choice:
            st.success("Correct - this realization is the whole conceptual bridge to universal computation.")
        else:
            st.warning("Once encoded under an agreed scheme, a machine description is exactly as ordinary as any other string.")
    if is_complete(instance_id):
        st.caption("✓ Reached the machine-as-data realization explicitly.")


def _render_compare_direct_and_simulated(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🆚 Compare Direct and Simulated Execution")
    w = st.selectbox("Input", ["0", "1"], key=f"{instance_id}_w")
    pred = st.radio("Predict: will direct execution and universal (decode+simulate) execution reach the SAME "
                     "final status on this input?", ["Yes - same final status", "No - they can disagree"],
                     key=f"{instance_id}_pred", index=None)
    if st.button("Run both and reveal", key=f"{instance_id}_reveal") and pred is not None:
        comparison = uni.compare_direct_vs_universal(_DEMO, w)
        st.code(f"direct: {comparison.direct_status} in {comparison.direct_step_count} steps\n"
                f"universal: {comparison.universal_status} in {comparison.universal_step_count} steps\n"
                f"agree: {comparison.agree}", language=None)
        if (pred.startswith("Yes")) == comparison.agree:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct prediction, confirmed by real execution of both.")
        else:
            st.warning("Your prediction didn't match the real comparison above.")
    if is_complete(instance_id):
        st.caption("✓ Predicted and verified direct vs. simulated execution agreement - same result, real overhead.")


def _render_universal_machine_concept(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌐 The Universal Machine Concept")
    st.success("U(⟨M, w⟩): decode M, then simulate it on w. A general procedure that reads any properly-encoded "
               "machine description and simulates it - Mission 14.8 builds and tests this for real.")
    if st.button("Record in the Case File", key=f"{instance_id}_record"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc14_machine_encoding(_CASE_PRESSURE.id, enc.encode(_DEMO))
        case_file.set_arc14_input_encoding(_CASE_PRESSURE.id, "0 or 1 (single-bit input to flip_first_bit)")
    if is_complete(instance_id):
        st.caption("✓ Arrived at the Universal Machine concept.")
    case_file.render_summary(_CASE_PRESSURE.id)


def _render_sandbox_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Encoding Lab")
    st.caption("Encode and decode any reference machine freely.")
    name = st.selectbox("Machine", list(ref.ALL_REFERENCE_MACHINES), key=f"{instance_id}_m")
    machine = ref.ALL_REFERENCE_MACHINES[name]
    encoded = enc.encode(machine)
    st.code(encoded, language=None)
    decoded, error = enc.try_decode(encoded)
    if error:
        st.error(error)
    else:
        st.success(f"Round-trip OK: decoded machine has {len(decoded.states)} states and {len(decoded.transitions)} transitions.")
    if st.button("Mark explored", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explored real machine encodings freely.")
