"""Arc 9, Mission 9.3 ("One Step, One Configuration") - dispatched by
config["mode"].

The Configuration Timeline: every stage here executes the REAL
zero_n_one_n_empty_stack PDA (toc_pda_model) - configurations, steps, and
the debugger all come from genuine machine semantics, never scripted
narration.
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

_NAMESPACE = "configuration_timeline"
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
    mode = config.get("mode", "configuration_intro")
    dispatch = {
        "configuration_intro": _render_configuration_intro,
        "state_and_input_components": _render_state_and_input_components,
        "stack_component": _render_stack_component,
        "read_top_condition": _render_read_top_condition,
        "transition_result": _render_transition_result,
        "epsilon_transition": _render_epsilon_transition,
        "configuration_step": _render_configuration_step,
        "computation_path_notation": _render_computation_path_notation,
        "predict_next_configuration": _render_predict_next_configuration,
        "debugger": _render_debugger,
        "independent_trace": _render_independent_trace,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown configuration_timeline mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 9")
    renderer(config)


# --- 9.3.1: configuration intro ----------------------------------------------


def _render_configuration_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intro")
    st.markdown("#### 📸 The Configuration (q, w, α)")
    cfg = pm.start_configuration(_PDA, "0011")
    sv.render_three_layer(cfg.state, cfg.remaining_input, cfg.stack)
    st.markdown("A **configuration** is a complete snapshot: current state (q), remaining input (w), "
                "and the current stack (α). Every PDA execution is a sequence of these.")
    if st.button("I see the three components", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Introduced the configuration.")


# --- 9.3.2+9.3.3 (merged): state and remaining-input components -------------


def _render_state_and_input_components(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "stateinput")
    st.markdown("#### 🎯 Two of the Three Components")
    cfg = pm.Configuration("q_pop", "11", sm.Stack(("Z0", "A", "A")))
    sv.render_three_layer(cfg.state, cfg.remaining_input, cfg.stack)
    q1 = st.text_input("Current state (q):", key=f"{instance_id}_q")
    q2 = st.text_input("Remaining input (w):", key=f"{instance_id}_w")
    if st.button("Check", key=f"{instance_id}_check"):
        if q1.strip() == "q_pop" and q2.strip() == "11":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider - read the two labeled panels above exactly.")

    if is_complete(instance_id):
        st.caption("✓ Identified the state and remaining-input components.")


# --- 9.3.4: stack component ---------------------------------------------------


def _render_stack_component(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "stackcomp")
    st.markdown("#### 🥞 The Third Component: the Stack")
    cfg = pm.Configuration("q_pop", "11", sm.Stack(("Z0", "A", "A")))
    sv.render_three_layer(cfg.state, cfg.remaining_input, cfg.stack)
    ans = st.text_input("Stack contents, top to bottom, comma-separated:", key=f"{instance_id}_ans")
    if st.button("Check", key=f"{instance_id}_check") and ans:
        parts = [p.strip() for p in ans.split(",") if p.strip()]
        if parts == ["A", "A", "Z0"]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider - top to bottom means the most recently pushed symbol comes first.")

    if is_complete(instance_id):
        st.caption("✓ Identified the stack component.")


# --- 9.3.5: read + top condition ---------------------------------------------


def _render_read_top_condition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "readtop")
    st.markdown("#### 🔍 What a Transition Depends On")
    st.plotly_chart(pda_graph.render_figure(_PDA), use_container_width=True, key=f"{instance_id}_g")
    choice = st.radio("A PDA transition's applicability depends on:",
                       ["Only the current state.",
                        "The current state, PLUS the next input symbol (or epsilon), PLUS the current stack top."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("The current state, PLUS"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - all three conditions must match.")
        else:
            st.warning("Reconsider - look at the graph's edge labels (input, top → replacement).")

    if is_complete(instance_id):
        st.caption("✓ Identified what a transition depends on.")


# --- 9.3.6: transition result -------------------------------------------------


def _render_transition_result(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "result")
    st.markdown("#### ➡️ What a Transition Produces")
    st.markdown("A transition produces: a next state, a new stack, and (if not epsilon) consumes one input symbol.")
    cfg = pm.start_configuration(_PDA, "0011")
    t = pm.applicable_transitions(_PDA, cfg)[0]
    result = pm.apply_transition(cfg, t)
    st.markdown(f"Applying `{pda_graph.transition_label(t)}` to the start configuration:")
    sv.render_three_layer(result.state, result.remaining_input, result.stack, state_label="NEW STATE", input_label="NEW REMAINING INPUT")
    if st.button("I see the three results", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Observed a transition's full result.")


# --- 9.3.7: epsilon transition -------------------------------------------------


def _render_epsilon_transition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "epsilon")
    st.markdown("#### ε Epsilon Transition")
    cfg = pm.Configuration("q_push", "0011", sm.new_stack("Z0"))
    eps_t = pm.PDATransition("q_push", None, "Z0", "q_demo", ("Z0",))
    result = pm.apply_transition(cfg, eps_t)
    st.markdown(f"Before: remaining input = `{cfg.remaining_input}`. After an EPSILON move: remaining input = `{result.remaining_input}`.")
    choice = st.radio("What happened to the remaining input during this epsilon move?",
                       ["It shrank by one symbol.", "It stayed exactly the same - epsilon consumes no input."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("It stayed exactly the same"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - and this is NOT the same thing as an empty stack, which is a separate condition entirely.")
        else:
            st.warning("Reconsider - compare the two remaining-input values shown above.")

    if is_complete(instance_id):
        st.caption("✓ Understood epsilon transitions.")


# --- 9.3.8: configuration step (learner advances one real transition) -------


def _render_configuration_step(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "step")
    st.markdown("#### ▶️ Advance One Step")
    key = f"{_NAMESPACE}_step_{instance_id}"
    if key not in st.session_state:
        st.session_state[key] = pm.start_configuration(_PDA, "0011")
    cfg = st.session_state[key]
    sv.render_three_layer(cfg.state, cfg.remaining_input, cfg.stack)
    if st.button("Step", key=f"{instance_id}_step"):
        result = pm.step_once(_PDA, cfg)
        if result.status == "stepped":
            st.session_state[key] = result.configuration
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        else:
            st.info(f"No further step available (status: {result.status}).")

    if is_complete(instance_id):
        st.caption("✓ Advanced a real configuration by one genuine transition.")


# --- 9.3.9: computation path notation -----------------------------------------


def _render_computation_path_notation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "notation")
    st.markdown("#### 📝 C₀ ⊢ C₁ ⊢ C₂ ...")
    run = pm.run_deterministic(_PDA, "01", _MODE, max_steps=10)
    for i, c in enumerate(run.configurations):
        st.markdown(f"**C{i}:** state=`{c.state}`, input=`{c.remaining_input or 'ε'}`, "
                    f"stack=`{''.join(c.stack.display_top_to_bottom())}`")
        if i < len(run.transitions_used):
            st.caption(f"⊢ (via {pda_graph.transition_label(run.transitions_used[i])})")
    if st.button("I understand the notation", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Understood computation path notation.")


# --- 9.3.10: predict next configuration --------------------------------------


def _render_predict_next_configuration(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "predict")
    st.markdown("#### 🔮 Predict the Next Configuration")
    cfg = pm.Configuration("q_push", "0011", sm.new_stack("Z0"))
    sv.render_three_layer(cfg.state, cfg.remaining_input, cfg.stack)
    st.markdown("Which transition applies, and what is the resulting configuration?")
    next_state = st.selectbox("Next state:", ["q_push", "q_pop"], key=f"{instance_id}_state", index=None)
    next_input = st.text_input("New remaining input:", key=f"{instance_id}_input")
    next_stack = st.text_input("New stack, top to bottom, comma-separated:", key=f"{instance_id}_stack")
    if st.button("Check", key=f"{instance_id}_check"):
        actual = pm.apply_transition(cfg, pm.applicable_transitions(_PDA, cfg)[0])
        actual_stack_str = [s.strip() for s in next_stack.split(",") if s.strip()]
        if (next_state == actual.state and next_input.strip() == actual.remaining_input
                and actual_stack_str == actual.stack.display_top_to_bottom()):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("All three components correct.")
        else:
            st.warning(f"Not quite - the actual next configuration is state={actual.state}, "
                       f"input={actual.remaining_input or 'ε'}, stack={actual.stack.display_top_to_bottom()}.")

    if is_complete(instance_id):
        st.caption("✓ Correctly predicted a full next configuration.")


# --- 9.3.11: debugger ---------------------------------------------------------


def _render_debugger(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "debugger")
    st.markdown("#### 🐞 Debugger: Which Component Is Wrong?")
    broken = pm.faulty_wrong_stack_symbol()
    run = pm.run_deterministic(broken, "01", pm.ACCEPT_EMPTY_STACK, max_steps=10)
    st.markdown("This machine was supposed to be the 0^n1^n matcher, run on `01`:")
    for i, c in enumerate(run.configurations):
        st.markdown(f"C{i}: state=`{c.state}`, input=`{c.remaining_input or 'ε'}`, stack=`{''.join(c.stack.display_top_to_bottom())}`")
    st.markdown(f"Final status: **{run.status}** (should have been accepted).")
    choice = st.radio("Which component was wrong?",
                       ["The state transitions (wrong destination state).",
                        "The input consumption (consumed the wrong symbol).",
                        "The stack action (pushed the wrong symbol, so later transitions can never match)."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("The stack action"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.record_arc9_debug_finding(_CASE.id, "wrong stack symbol pushed, breaking later matches")
            st.success("Correct - it pushed 'B' instead of 'A', so no '1'-transition (which requires top 'A') can ever fire.")
        else:
            st.warning("Look closely at the stack column across the trace above.")

    if is_complete(instance_id):
        st.caption("✓ Diagnosed the injected defect correctly.")


# --- 9.3.12: independent trace -------------------------------------------------


def _render_independent_trace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "indeptrace")
    st.markdown("#### ✍️ Trace It Yourself")
    w = st.selectbox("Choose an input string:", ["", "01", "0011", "001", "0101"], key=f"{instance_id}_w", index=None)
    if w is not None:
        prediction = st.radio("Predict: accepted or rejected?", ["Accepted", "Rejected"], key=f"{instance_id}_pred", index=None)
        if st.button("Reveal", key=f"{instance_id}_reveal") and prediction is not None:
            run = pm.run_deterministic(_PDA, w, _MODE, max_steps=30)
            actual = "Accepted" if run.status == "accepted" else "Rejected"
            st.markdown(f"Actual result for `{w or '(empty)'}`: **{actual}**")
            if prediction == actual:
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.success("Your trace matched the real execution.")
            else:
                st.warning("Retrace carefully - step through each transition by hand.")

    if is_complete(instance_id):
        st.caption("✓ Independently traced a real execution correctly.")
    case_file.render_summary(_CASE.id)
