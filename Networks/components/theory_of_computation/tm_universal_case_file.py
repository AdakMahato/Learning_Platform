"""Arc 14, Mission 14.8 ("The Universal Case File") - dispatched by
config["mode"]. ALSO the "toc_tm_universal_machine" Sandbox signature
system (mode "sandbox_explore"). The capstone: combines machine
construction, tape reasoning, execution, debugging, encoding, and
simulation into one final investigation - the "Level 1/2/3" Universal
Machine visualization (spec S19) plus an unfamiliar machine the learner
has not seen before.

CAPSTONE LANGUAGE CHOICE: the capstone's "unfamiliar machine" is a small
new transformer (`build_reverse_first_two`, defined locally - never used
in any earlier Arc 14 mission) rather than a recognizer, so the capstone
exercises the recognition/transformation distinction one more time under
a genuinely new case.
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

_NAMESPACE = "tm_universal_case_file"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N

# TOC-14.8's stages each get their OWN instance_id (for per-stage widget-key and
# completion-tracking isolation), but "choose a machine" / "choose an input" /
# "encode it" must carry across ALL of those stages within one mission run - so
# that cross-stage state is keyed on this fixed shared prefix instead, never on
# any individual stage's own instance_id.
_SHARED = "toc148_shared"


def _build_reverse_first_two() -> tm.TM:
    """Swaps the symbols at positions 0 and 1, then halts - a genuinely
    new small transformer never used earlier in Arc 14, chosen so the
    capstone's 'unfamiliar machine' stage is real, not a repeat.

    Construction: remember the first symbol F in the STATE (finite
    control) as `q_saw_F`; at position 1, write F there (overwriting the
    second symbol S), remembering S in turn as `q1_write_S`; move back
    left and write S into position 0. Every write is driven by which
    STATE the machine is in, never by re-reading a symbol that has
    already been overwritten."""
    q0, qa, qr = "q0", "qa", "qr"
    q_saw_0, q_saw_1 = "q_saw_0", "q_saw_1"
    q1_write_0, q1_write_1 = "q1_write_0", "q1_write_1"
    transitions = [
        tm.TMTransition(q0, "0", "0", tm.RIGHT, q_saw_0),
        tm.TMTransition(q0, "1", "1", tm.RIGHT, q_saw_1),
        tm.TMTransition(q0, "_", "_", tm.STAY, qr),

        tm.TMTransition(q_saw_0, "0", "0", tm.LEFT, q1_write_0),  # F=0, S=0: write F=0 at pos1, remember S=0
        tm.TMTransition(q_saw_0, "1", "0", tm.LEFT, q1_write_1),  # F=0, S=1: write F=0 at pos1, remember S=1
        tm.TMTransition(q_saw_0, "_", "_", tm.STAY, qa),          # only one symbol present - nothing to swap

        tm.TMTransition(q_saw_1, "0", "1", tm.LEFT, q1_write_0),  # F=1, S=0: write F=1 at pos1, remember S=0
        tm.TMTransition(q_saw_1, "1", "1", tm.LEFT, q1_write_1),  # F=1, S=1: write F=1 at pos1, remember S=1
        tm.TMTransition(q_saw_1, "_", "_", tm.STAY, qa),

        tm.TMTransition(q1_write_0, "0", "0", tm.STAY, qa),  # write remembered S=0 at pos0 (F may have been 0 or 1)
        tm.TMTransition(q1_write_0, "1", "0", tm.STAY, qa),
        tm.TMTransition(q1_write_1, "0", "1", tm.STAY, qa),  # write remembered S=1 at pos0
        tm.TMTransition(q1_write_1, "1", "1", tm.STAY, qa),
    ]
    return tm.TM(
        states=[q0, q_saw_0, q_saw_1, q1_write_0, q1_write_1, qa, qr],
        input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"],
        blank="_", start=q0, accept_state=qa, reject_state=qr, transitions=transitions,
        meanings={q0: "reading the first symbol", q_saw_0: "first symbol was 0", q_saw_1: "first symbol was 1",
                  q1_write_0: "writing the remembered second symbol (0) into position 0",
                  q1_write_1: "writing the remembered second symbol (1) into position 0"},
    )


_UNFAMILIAR = _build_reverse_first_two()


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "choose_machine")
    dispatch = {
        "choose_machine": _render_choose_machine,
        "encode_it": _render_encode_it,
        "choose_input": _render_choose_input,
        "run_direct": _render_run_direct,
        "run_universal": _render_run_universal,
        "compare_behaviors": _render_compare_behaviors,
        "modify_encoded_machine": _render_modify_encoded_machine,
        "test_unfamiliar_machine": _render_test_unfamiliar_machine,
        "final_case_file_conclusion": _render_final_conclusion,
        "sandbox_explore": _render_sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_universal_case_file mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 14")
    renderer(config)


def _selected_machine() -> tm.TM:
    name = st.session_state.get(f"{_SHARED}_chosen", "flip_first_bit")
    return ref.ALL_REFERENCE_MACHINES[name]


def _render_choose_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 1️⃣ Choose a Machine")
    name = st.selectbox("Machine to simulate universally", list(ref.ALL_REFERENCE_MACHINES), key=f"{instance_id}_pick")
    st.session_state[f"{_SHARED}_chosen"] = name
    st.plotly_chart(tm_graph.render_figure(ref.ALL_REFERENCE_MACHINES[name]), use_container_width=True, key=f"{instance_id}_g")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Chose a real machine to investigate.")


def _render_encode_it(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 2️⃣ Encode It")
    machine = _selected_machine()
    encoded = enc.encode(machine)
    st.session_state[f"{_SHARED}_encoded"] = encoded
    st.code(encoded, language=None)
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Encoded the chosen machine.")


def _render_choose_input(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 3️⃣ Choose an Input")
    w = st.text_input("Input w", value="0", key=f"{instance_id}_w")
    st.session_state[f"{_SHARED}_input"] = w
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Chose an input for the simulation.")


def _render_run_direct(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 4️⃣ Run M(w) Directly")
    machine = _selected_machine()
    w = st.session_state.get(f"{_SHARED}_input", "0")
    result = tm.run_deterministic(machine, w, max_steps=1000)
    st.session_state[f"{instance_id}_direct_result"] = result
    toc_tape_view.render_tape(result.configurations[-1])
    st.markdown(f"Status: **{toc_tape_view.status_label(result.status)}**")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Ran the machine directly.")


def _render_run_universal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 5️⃣ Run U(⟨M, w⟩)")
    encoded = st.session_state.get(f"{_SHARED}_encoded") or enc.encode(_selected_machine())
    w = st.session_state.get(f"{_SHARED}_input", "0")
    result = uni.simulate_universal(encoded, w, max_steps=1000)
    st.session_state[f"{instance_id}_universal_result"] = result
    st.markdown("**LEVEL 1 — Universal Machine**")
    st.caption("interpreting the encoded description below")
    st.markdown("**LEVEL 2 — Encoded Machine**")
    st.code(encoded[:120] + ("…" if len(encoded) > 120 else ""), language=None)
    st.markdown("**LEVEL 3 — Simulated Machine Tape**")
    toc_tape_view.render_tape(result.final_configuration)
    st.markdown(f"Universal status: **{toc_tape_view.status_label(result.status)}**  ·  universal steps: {len(result.records) - 1}")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Ran the Universal Machine's simulation.")


def _render_compare_behaviors(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 6️⃣ Compare Behaviors")
    machine = _selected_machine()
    w = st.session_state.get(f"{_SHARED}_input", "0")
    comparison = uni.compare_direct_vs_universal(machine, w, max_steps=1000)
    st.code(f"direct:    {comparison.direct_status} ({comparison.direct_step_count} steps)\n"
            f"universal: {comparison.universal_status} ({comparison.universal_step_count} steps)\n"
            f"AGREE: {comparison.agree}", language=None)
    if comparison.agree:
        st.success("SIMULATED CONFIGURATION MATCHES the direct execution's result.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc14_simulation_trace(_CASE_PRESSURE.id,
            f"direct={comparison.direct_status}/{comparison.direct_step_count} steps, universal={comparison.universal_status}/{comparison.universal_step_count} steps, agree={comparison.agree}")
        case_file.set_arc14_universal_machine(_CASE_PRESSURE.id, "U(<M,w>) decodes M then simulates via the real engine")
    if is_complete(instance_id):
        st.caption("✓ Verified direct and universal execution agree.")
    case_file.render_summary(_CASE_PRESSURE.id)


def _render_modify_encoded_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 7️⃣ Modify the Encoded Machine")
    st.markdown("Edit the raw encoding directly, then re-run the Universal Machine on it - the same real "
                 "'machine description is data' demonstration from Mission 14.7.")
    default_encoded = st.session_state.get(f"{_SHARED}_encoded") or enc.encode(_selected_machine())
    edited = st.text_area("Encoded machine (editable)", value=default_encoded, key=f"{instance_id}_edited", height=100)
    w = st.session_state.get(f"{_SHARED}_input", "0")
    if st.button("Run Universal Machine on the EDITED encoding", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        result = uni.simulate_universal(edited, w, max_steps=1000)
        if result.status == uni.STATUS_INVALID_ENCODING:
            st.error(f"Invalid encoding: {result.decode_error}")
        else:
            st.markdown(f"Result on the edited machine: **{toc_tape_view.status_label(result.status)}**")
    if is_complete(instance_id):
        st.caption("✓ Modified an encoded machine and observed the Universal Machine follow the new data.")


def _render_test_unfamiliar_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 8️⃣ Test an Unfamiliar Machine")
    st.markdown("A machine you have not seen anywhere earlier in this arc - `_build_reverse_first_two`: "
                 "swaps the symbols at positions 0 and 1.")
    st.plotly_chart(tm_graph.render_figure(_UNFAMILIAR), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Test input", ["01", "10", "00", "11"], key=f"{instance_id}_w")
    comparison = uni.compare_direct_vs_universal(_UNFAMILIAR, w, max_steps=100)
    st.code(f"direct final tape: {comparison.direct_final_tape_str!r}\nuniversal final tape: {comparison.universal_final_tape_str!r}\nagree: {comparison.agree}", language=None)
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Applied the full construct-encode-simulate-compare pipeline to an unfamiliar machine.")


def _render_final_conclusion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📁 Final Case File Conclusion")
    st.info(
        "The stack gave unbounded memory with restricted, LIFO access. The tape gives unbounded memory with "
        "free, revisitable access - enough to recognize 0ⁿ1ⁿ2ⁿ, which no PDA or CFG could. Turing machines can "
        "be encoded as data, and a Universal Machine can simulate any properly-encoded machine on any input."
    )
    if st.button("Record final conclusion", key=f"{instance_id}_record"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc14_final_conclusion(
            _CASE_PRESSURE.id,
            "A Turing machine's writable, revisitable tape let a real machine recognize 0ⁿ1ⁿ2ⁿ "
            "(proved beyond every PDA/CFG in Arc 13). Machines can be encoded as data, and a Universal "
            "Machine correctly simulates any properly-encoded machine on any input.",
        )
        st.success("Recorded. Case #015's investigation now spans Arc 8 through Arc 14.")
    if is_complete(instance_id):
        st.caption("✓ Arc 14 capstone complete.")
    case_file.render_summary(_CASE_PRESSURE.id)


def _render_sandbox_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Universal Machine")
    st.caption("Encode any reference machine, edit the encoding, and run the Universal Machine on any input.")
    name = st.selectbox("Machine", list(ref.ALL_REFERENCE_MACHINES), key=f"{instance_id}_m")
    machine = ref.ALL_REFERENCE_MACHINES[name]
    encoded = st.text_area("Encoding (editable)", value=enc.encode(machine), key=f"{instance_id}_enc", height=100)
    w = st.text_input("Input", value="0", key=f"{instance_id}_w")
    if st.button("Run Universal Machine", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        result = uni.simulate_universal(encoded, w, max_steps=1000)
        if result.status == uni.STATUS_INVALID_ENCODING:
            st.error(f"Invalid encoding: {result.decode_error}")
        else:
            st.markdown(f"Status: **{toc_tape_view.status_label(result.status)}**")
            toc_tape_view.render_tape(result.final_configuration)
    if is_complete(instance_id):
        st.caption("✓ Explored the Universal Machine freely.")
