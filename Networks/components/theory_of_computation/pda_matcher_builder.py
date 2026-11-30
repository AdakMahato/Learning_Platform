"""Arc 9, Mission 9.4 ("Build the Matcher") - dispatched by config["mode"].

The Stack Obligation Builder: instead of "what do you push," every stage
asks "what unfinished obligation must the machine remember" - each stack
symbol A is framed throughout as ONE unmatched 0, created when a 0 is
read and discharged when a matching 1 is read. Built and verified
against the real toc_pda_model.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]
machine throughout - never a scripted narration standing in for execution.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_stack_model as sm
from components.theory_of_computation import pda_stack_view as sv
from components.theory_of_computation import pda_graph
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "pda_matcher_builder"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N
_PDA = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]
_MODE = pm.ACCEPT_EMPTY_STACK


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "identify_and_translate_obligation")
    dispatch = {
        "identify_and_translate_obligation": _render_identify_and_translate,
        "build_push_transition": _render_build_push_transition,
        "enter_second_phase": _render_enter_second_phase,
        "read_pop": _render_read_pop,
        "repeat_matching": _render_repeat_matching,
        "too_many_1s": _render_too_many_1s,
        "too_many_0s": _render_too_many_0s,
        "accept_epsilon_case": _render_accept_epsilon_case,
        "enforce_order": _render_enforce_order,
        "stack_invariant_stage": _render_stack_invariant_stage,
        "build_debug_defend": _render_build_debug_defend,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown pda_matcher_builder mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 9")
    renderer(config)


# --- 9.4.1+9.4.2 (merged): identify required info, translate to stack symbol ---


def _render_identify_and_translate(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "identify")
    st.markdown("#### 🧩 What Obligation Does Each 0 Create?")
    q1 = st.radio("What must the machine remember while reading 0s?",
                   ["The exact position of each 0.", "How many 0s are still unmatched, waiting for a corresponding 1."],
                   key=f"{instance_id}_q1", index=None)
    q2 = st.radio("How should the stack represent 'one unmatched 0'?",
                   ["One stack symbol A, pushed for each 0.", "The literal symbol '0' pushed for each 0 (must match input alphabet)."],
                   key=f"{instance_id}_q2", index=None)
    if st.button("Check", key=f"{instance_id}_check") and q1 and q2:
        if q1.startswith("How many") and q2.startswith("One stack symbol A"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc9_stack_invariant(_CASE.id, "1-reading phase", "A", "one unmatched 0")
            st.success("Correct - each A on the stack is exactly one unmatched 0, an unfinished obligation.")
        else:
            st.warning("Reconsider both answers.")

    if is_complete(instance_id):
        st.caption("✓ Identified the obligation and its stack representation.")


# --- 9.4.3: build the push transition ---------------------------------------


def _render_build_push_transition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "buildpush")
    st.markdown("#### ⬆️ Build the Push Transition")
    st.markdown("Fill in the transition for reading a 0 while the top is the bottom marker Z0:")
    read = st.selectbox("Read:", ["0", "1", "ε"], key=f"{instance_id}_read", index=None)
    top = st.selectbox("Required top:", ["Z0", "A"], key=f"{instance_id}_top", index=None)
    push = st.selectbox("New top after this transition:", ["Z0", "A"], key=f"{instance_id}_push", index=None)
    if st.button("Check", key=f"{instance_id}_check"):
        if read == "0" and top == "Z0" and push == "A":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.record_arc9_transition_rule(_CASE.id, "q_push", "0", "Z0", "q_push", ["Z0", "A"])
            st.success("Correct - this is exactly the real machine's first transition.")
        else:
            st.warning("Reconsider - creating a new obligation means pushing A on top of whatever was there.")

    if is_complete(instance_id):
        st.caption("✓ Built a real push transition.")


# --- 9.4.4: enter second phase ------------------------------------------------


def _render_enter_second_phase(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "secondphase")
    st.markdown("#### 🔀 Entering the 1-Reading Phase")
    choice = st.radio("How does finite control know to switch from 'reading 0s' to 'reading 1s'?",
                       ["It counts symbols internally.", "Reading the FIRST '1' triggers a transition to a new state (q_pop)."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Reading the FIRST"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - finite control's job is exactly this: remember which phase we're in.")
        else:
            st.warning("Reconsider - finite control only needs a small, bounded 'mode', not a count.")

    if is_complete(instance_id):
        st.caption("✓ Understood the phase switch.")


# --- 9.4.5: read and pop -------------------------------------------------------


def _render_read_pop(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "readpop")
    st.markdown("#### ⬇️ Discharge One Obligation")
    stack_before = sm.new_stack("Z0").push("A").push("A")
    sv.render_stack(stack_before, label="Before reading a 1")
    choice = st.selectbox("Reading a 1 with top A should:", ["Push another A.", "Pop the top A (discharge one obligation)."],
                           key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Pop the top A"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            after = stack_before.pop()
            sv.render_stack(after, label="After")
            st.success("Correct - one 1 discharges exactly one obligation.")
        else:
            st.warning("Reconsider - a 1 should REMOVE an unmatched-0 marker, not add one.")

    if is_complete(instance_id):
        st.caption("✓ Discharged one obligation with a real pop.")


# --- 9.4.6: repeat matching ----------------------------------------------------


def _render_repeat_matching(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "repeat")
    st.markdown("#### 🔁 One 1, One Discharge - Every Time")
    run = pm.run_deterministic(_PDA, "000111", _MODE, max_steps=30)
    for i, c in enumerate(run.configurations):
        st.markdown(f"C{i}: state=`{c.state}`, input=`{c.remaining_input or 'ε'}`, stack=`{''.join(c.stack.display_top_to_bottom())}`")
    if st.button("I see the one-to-one correspondence", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Confirmed the one-input-to-one-obligation correspondence.")


# --- 9.4.7: too many 1s -------------------------------------------------------


def _render_too_many_1s(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "toomany1s")
    st.markdown("#### ⚠️ Too Many 1s")
    run = pm.run_deterministic(_PDA, "00111", _MODE, max_steps=30)
    st.markdown(f"On `00111`: final status = **{run.status}**")
    choice = st.radio("Why does this fail?", ["The stack becomes exhausted (only Z0 left) before the input is finished.",
                                                "The machine runs out of states."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("The stack becomes exhausted"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - no transition can fire once the top is Z0 in q_pop, so the machine gets stuck with input remaining.")
        else:
            st.warning("Reconsider - watch the stack, not the state count.")

    if is_complete(instance_id):
        st.caption("✓ Diagnosed the too-many-1s failure.")


# --- 9.4.8: too many 0s -------------------------------------------------------


def _render_too_many_0s(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "toomany0s")
    st.markdown("#### ⚠️ Too Many 0s")
    run = pm.run_deterministic(_PDA, "00011", _MODE, max_steps=30)
    st.markdown(f"On `00011`: final status = **{run.status}**, final stack = `{''.join(run.configurations[-1].stack.display_top_to_bottom())}`")
    choice = st.radio("Why does this fail?", ["Obligations remain on the stack when the input ends.",
                                                "The input alphabet was wrong."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Obligations remain"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - EMPTY_STACK acceptance requires no working symbols left; here, unmatched A's remain.")
        else:
            st.warning("Reconsider - look at the final stack contents above.")

    if is_complete(instance_id):
        st.caption("✓ Diagnosed the too-many-0s failure.")


# --- 9.4.9: accept epsilon case ------------------------------------------------


def _render_accept_epsilon_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "epsiloncase")
    st.markdown("#### ∅ The Empty String (n=0)")
    run = pm.run_deterministic(_PDA, "", _MODE, max_steps=5)
    st.markdown(f"On the empty string: final status = **{run.status}**, stack = `{''.join(run.configurations[-1].stack.display_top_to_bottom())}`")
    choice = st.radio("Why is the empty string accepted, with no special-case transition needed?",
                       ["The start configuration already has just Z0 on the stack and no input - EMPTY_STACK acceptance is satisfied immediately.",
                        "It required a hidden epsilon-to-accept transition."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("The start configuration"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider - check the actual transitions list; there is no such transition here.")

    if is_complete(instance_id):
        st.caption("✓ Explained the n=0 case.")


# --- 9.4.10: enforce order -----------------------------------------------------


def _render_enforce_order(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "enforceorder")
    st.markdown("#### 🚫 Order Must Be Enforced")
    run = pm.run_deterministic(_PDA, "0101", _MODE, max_steps=30)
    st.markdown(f"On `0101` (same counts, wrong order): final status = **{run.status}**")
    choice = st.radio("Why must this be rejected, even though it has 2 zeros and 2 ones?",
                       ["0^n1^n requires ALL 0s before ANY 1s - finite control's phase separation (q_push has no transition on '0' after switching to q_pop) enforces this.",
                        "It shouldn't be rejected - the counts match."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("0^n1^n requires ALL 0s"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct - and indeed the real machine's status here is '{run.status}'.")
        else:
            st.warning("Reconsider - counts matching is not the same as satisfying the language's required ORDER.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed order enforcement via finite control's phase.")


# --- 9.4.11: stack invariant stage ---------------------------------------------


def _render_stack_invariant_stage(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "invariant")
    st.markdown("#### 📜 State the Stack Invariant")
    st.markdown("Complete: \"At the beginning of the 1-phase, the stack contains ______ for each ______.\"")
    blank1 = st.selectbox("First blank:", ["one A", "one 0", "one 1"], key=f"{instance_id}_b1", index=None)
    blank2 = st.selectbox("Second blank:", ["unmatched 0 read so far", "1 read so far", "state visited"], key=f"{instance_id}_b2", index=None)
    if st.button("Check", key=f"{instance_id}_check") and blank1 and blank2:
        if blank1 == "one A" and blank2 == "unmatched 0 read so far":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc9_stack_invariant(_CASE.id, "start of 1-phase", "A", "one unmatched 0 read so far")
            st.success("Correct - this is the stack invariant for this construction.")
        else:
            st.warning("Reconsider both blanks.")

    if is_complete(instance_id):
        st.caption("✓ Stated the stack invariant correctly.")


# --- 9.4.12: build/debug/defend ------------------------------------------------


def _render_build_debug_defend(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "builddefend")
    st.markdown("#### 🏗️ Build, Test, and Defend")
    st.plotly_chart(pda_graph.render_figure(_PDA, current_state=_PDA.start), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Test a string:", ["", "0011", "000111", "0111", "0010", "010"], key=f"{instance_id}_w", index=None)
    if w is not None:
        run = pm.run_deterministic(_PDA, w, _MODE, max_steps=30)
        st.markdown(f"Result: **{run.status}** (real 0^n1^n membership: {fm.zero_n_one_n(w)})")
    finite_role = st.text_input("Finite control's role in this machine:", key=f"{instance_id}_fc")
    stack_role = st.text_input("Stack's role in this machine:", key=f"{instance_id}_stack")
    if st.button("Save defense", key=f"{instance_id}_save") and finite_role.strip() and stack_role.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc9_finite_control_role(_CASE.id, finite_role.strip())
        case_file.set_arc9_stack_role(_CASE.id, stack_role.strip())
        case_file.set_arc9_machine(_CASE.id, "0^n1^n matcher (empty-stack acceptance)", len(_PDA.states), len(_PDA.transitions))
        st.success("Saved.")

    if is_complete(instance_id):
        st.caption("✓ Built, tested, and defended the complete matcher.")
    case_file.render_summary(_CASE.id)
