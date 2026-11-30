"""Arc 14, Mission 14.5 ("Program a Computation") - dispatched by
config["mode"]. ALSO the "toc_tm_program_lab" and "toc_tm_execution_debugger"
Sandbox signature systems (modes "sandbox_explore"/"sandbox_debugger").
Moves beyond recognizers into TRANSFORMERS (spec S11), and establishes the
honest non-halting/execution-limit vocabulary (spec S12/S31/S61) before
Mission 14.6 ever needs it.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_tape_view
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_reference as ref

_NAMESPACE = "tm_program_lab"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "recognizer_vs_transformer")
    dispatch = {
        "recognizer_vs_transformer": _render_recognizer_vs_transformer,
        "unary_increment": _render_unary_increment,
        "copy_duplicate_region": _render_copy_duplicate_region,
        "separator_handling": _render_separator_handling,
        "scan_mark_return_abstraction": _render_scan_mark_return_abstraction,
        "algorithmic_macro_idea": _render_algorithmic_macro_idea,
        "macro_expansion": _render_macro_expansion,
        "debug_macro": _render_debug_macro,
        "intentionally_looping_machine": _render_intentionally_looping,
        "accept_reject_continue": _render_accept_reject_continue,
        "simulation_bound_vs_behavior": _render_simulation_bound_vs_behavior,
        "trace_analysis": _render_trace_analysis,
        "open_ended_mini_task": _render_open_ended_mini_task,
        "sandbox_explore": _render_sandbox_explore,
        "sandbox_debugger": _render_sandbox_debugger,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_program_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 14")
    renderer(config)


def _render_recognizer_vs_transformer(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🆚 Recognizer vs. Transformer")
    st.markdown("**Recognition:** input → accept/reject.  **Transformation:** input → modified tape.")
    choice = st.radio("Is unary increment (1ⁿ → 1ⁿ⁺¹) a recognizer or a transformer?",
                       ["Recognizer - it accepts or rejects", "Transformer - it is judged by its final tape, not by accept/reject"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "Transformer" in choice:
            st.success("Correct.")
        else:
            st.warning("It always halts in the accept state - the actual interesting output is what ends up written on the tape.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished recognition from transformation.")


def _render_unary_increment(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➕ Unary Increment")
    machine = ref.ALL_REFERENCE_MACHINES["unary_increment"]
    n = st.slider("n", 0, 5, 3, key=f"{instance_id}_n")
    w = "1" * n
    result = tm.run_deterministic(machine, w, max_steps=50)
    final_tape = result.configurations[-1].tape
    lo, hi = final_tape.bounds()
    output = final_tape.to_string(0, max(hi, 0))
    st.markdown(f"Input: `{w or 'ε'}`  →  Output: `{output}`")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc14_transformation_program(_CASE_PRESSURE.id, "Unary increment: 1^n -> 1^(n+1) by scanning right past all 1s then writing one more")
    if is_complete(instance_id):
        st.caption("✓ Ran a real transformer and inspected its output tape.")
    case_file.render_summary(_CASE_PRESSURE.id)


def _render_copy_duplicate_region(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 Copy / Duplicate a Region")
    from components.theory_of_computation import toc_tm_variants as var
    machine = var.MultiTapeTM(
        num_tapes=2, states=["q_copy", "qa", "qr"], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"],
        blank="_", start="q_copy", accept_state="qa", reject_state="qr",
        transitions=[
            var.MultiTapeTransition("q_copy", ("0", "_"), ("0", "0"), (tm.RIGHT, tm.RIGHT), "q_copy"),
            var.MultiTapeTransition("q_copy", ("1", "_"), ("1", "1"), (tm.RIGHT, tm.RIGHT), "q_copy"),
            var.MultiTapeTransition("q_copy", ("_", "_"), ("_", "_"), (tm.STAY, tm.STAY), "qa"),
        ],
    )
    w = st.text_input("Region to copy", value="0110", key=f"{instance_id}_w")
    if all(c in "01" for c in w):
        result = var.run_multi_tape(machine, w, max_steps=100)
        st.code(var.encode_multitape_snapshot(result.configurations[-1]), language=None)
        st.caption("Tape 0 (input, unchanged) alongside Tape 1 (the copy) - a real 2-tape execution.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched a real region get duplicated onto a second tape.")


def _render_separator_handling(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➗ Separator Handling")
    st.markdown("A separator symbol (like `#`) lets one tape hold multiple logical fields without ambiguity.")
    cfg = tm.Configuration("q0", tm.tape_from_string("011#101"), 3, 0)
    toc_tape_view.render_tape(cfg)
    st.caption("Position 3 holds `#` - the boundary between two logical regions on the same physical tape.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Identified a separator symbol's role.")


def _render_scan_mark_return_abstraction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧠 The Scan/Mark/Return Abstraction")
    st.markdown("Every algorithm you've built so far decomposes into: **SCAN** (move, checking each cell), "
                 "**MARK** (write a signal), **RETURN** (walk back to a recognizable feature).")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Named the recurring abstraction across every machine built so far.")


def _render_algorithmic_macro_idea(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💡 The Macro Idea")
    st.info("A **macro** like `SCAN-RIGHT-TO-BLANK` is a LEARNER/DESIGN convenience for talking about a group "
            "of real transitions - it is not a new kind of primitive the machine itself has. The true semantic "
            "source is always the individual transitions it expands into.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Understood that a macro is a design abstraction, never a new machine primitive.")


def _render_macro_expansion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔧 Macro Expansion")
    st.markdown("`SCAN-RIGHT-TO-BLANK` from state `q` expands into real transitions:")
    st.code("q,0 -> q,0,R\nq,1 -> q,1,R\nq,_ -> next_state,_,S", language=None)
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched a macro expand into its real underlying transitions.")


def _render_debug_macro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🐛 Debug a Macro Expansion")
    st.markdown("This expansion of `SCAN-RIGHT-TO-BLANK` is missing a case:")
    st.code("q,0 -> q,0,R\nq,_ -> next_state,_,S", language=None)
    choice = st.radio("What happens if the scanned region contains a '1'?", ["Nothing goes wrong", "No transition applies - the machine implicitly rejects (undefined transition)"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "implicitly rejects" in choice:
            st.success("Correct - a missing case in a macro expansion is a real, silent bug.")
        else:
            st.warning("This engine's convention: an undefined transition means implicit reject - check what case is missing above.")
    if is_complete(instance_id):
        st.caption("✓ Found a missing case in a macro's real expansion.")


def _render_intentionally_looping(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ♾️ An Intentionally Looping Machine")
    machine = ref.ALL_REFERENCE_MACHINES["looping_machine"]
    result = tm.run_deterministic(machine, "01", max_steps=40)
    step = st.slider("Step", 0, len(result.configurations) - 1, len(result.configurations) - 1, key=f"{instance_id}_step")
    toc_tape_view.render_tape(result.configurations[step])
    st.warning(f"Status after {len(result.configurations) - 1} steps: {toc_tape_view.status_label(result.status)}")
    st.caption("This machine genuinely never halts - it just keeps moving right forever.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Observed a genuinely non-halting machine honestly labeled.")


def _render_accept_reject_continue(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚦 Accept / Reject / Continue, Revisited")
    st.markdown("Three real statuses this engine reports - never collapsed into two:")
    for status in [tm.STATUS_ACCEPTED, tm.STATUS_REJECTED, tm.STATUS_TRUNCATED]:
        st.markdown(f"- {toc_tape_view.status_label(status)}")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Reviewed all three honest execution statuses.")


def _render_simulation_bound_vs_behavior(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⏱️ Simulation Bound vs. Machine Behavior")
    st.error("A step-limit reached message means: **this simulator stopped watching** - never that the machine "
             "was rejected, and never that it will provably run forever.")
    choice = st.radio("If a run hits the execution limit, what can we honestly conclude?",
                       ["The machine rejects the input", "The machine will never halt", "Only that it did not halt within the observed bound"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "did not halt within" in choice:
            st.success("Correct - this is the one honest conclusion.")
        else:
            st.warning("Both other options claim more than a bounded simulation can actually prove.")
    if is_complete(instance_id):
        st.caption("✓ Committed to the one honest conclusion a truncated run supports.")


def _render_trace_analysis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔬 Trace Analysis")
    machine = ref.ALL_REFERENCE_MACHINES["unary_increment"]
    result = tm.run_deterministic(machine, "11", max_steps=20)
    for i, (before, after, t) in enumerate(zip(result.configurations, result.configurations[1:], result.transitions_used)):
        st.code(f"step {i+1}: {toc_tape_view.transition_text(t)}", language=None)
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Analyzed a complete real execution trace, transition by transition.")


def _render_open_ended_mini_task(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 Open-Ended Mini Task")
    st.markdown("Predict the output of unary increment on a specific input before running it.")
    w = st.text_input("Input (1s only)", value="11", key=f"{instance_id}_w")
    prediction = st.text_input("Your predicted output", key=f"{instance_id}_pred")
    if st.button("Check my prediction", key=f"{instance_id}_btn") and w and prediction:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = ref.expected_unary_increment(w)
        if prediction == actual:
            st.success(f"Correct - {actual!r}.")
        else:
            st.warning(f"Actual output: {actual!r}.")
    if is_complete(instance_id):
        st.caption("✓ Predicted and verified a transformer's output.")


def _render_sandbox_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Program Lab")
    st.caption("Run any reference machine on any input and inspect its full trace.")
    name = st.selectbox("Machine", list(ref.ALL_REFERENCE_MACHINES), key=f"{instance_id}_m")
    w = st.text_input("Input", value="11", key=f"{instance_id}_w")
    max_steps = st.slider("Max steps", 5, 200, 50, key=f"{instance_id}_max")
    result = tm.run_deterministic(ref.ALL_REFERENCE_MACHINES[name], w, max_steps=max_steps)
    st.markdown(f"Status: **{toc_tape_view.status_label(result.status)}**")
    step = st.slider("Step", 0, len(result.configurations) - 1, len(result.configurations) - 1, key=f"{instance_id}_step")
    toc_tape_view.render_tape(result.configurations[step])
    if st.button("Mark explored", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explored a machine's execution freely.")


def _render_sandbox_debugger(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Execution Debugger")
    st.caption("Step through any broken flagship variant one transition at a time.")
    bug_key = st.selectbox("Broken variant", list(ref.ALL_FAULTY_VARIANTS), key=f"{instance_id}_bug")
    w = st.text_input("Input", value="001122", key=f"{instance_id}_w")
    result = tm.run_deterministic(ref.ALL_FAULTY_VARIANTS[bug_key], w, max_steps=500)
    step = st.slider("Step", 0, len(result.configurations) - 1, 0, key=f"{instance_id}_step")
    if step > 0:
        toc_tape_view.render_before_after(result.configurations[step - 1], result.transitions_used[step - 1], result.configurations[step])
    else:
        toc_tape_view.render_tape(result.configurations[0])
    if st.button("Mark explored", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Stepped through a broken machine's real trace.")
