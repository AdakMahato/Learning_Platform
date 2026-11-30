"""Arc 9, Mission 9.2 ("Meet the Stack") - dispatched by config["mode"].

The Stack Console: a real interactive stack backed directly by
toc_stack_model.Stack - every push/pop/replace here is a genuine
operation, never faked, and every invalid attempt is genuinely rejected
by toc_stack_model.apply_operation, never silently allowed.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_stack_model as sm
from components.theory_of_computation import pda_stack_view as sv
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "stack_console"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "stack_anatomy")
    dispatch = {
        "stack_anatomy": _render_stack_anatomy,
        "input_vs_stack_alphabet": _render_input_vs_stack_alphabet,
        "push_experiment": _render_push_experiment,
        "pop_experiment": _render_pop_experiment,
        "top_only_access_challenge": _render_top_only_access_challenge,
        "replacement": _render_replacement,
        "separate_operations_and_conditions": _render_separate_operations_and_conditions,
        "invalid_stack_action": _render_invalid_stack_action,
        "stack_operation_prediction": _render_stack_operation_prediction,
        "formalize_stack_semantics": _render_formalize_stack_semantics,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown stack_console mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 9")
    renderer(config)


def _console_stack(instance_id: str) -> sm.Stack:
    return st.session_state.setdefault(f"{_NAMESPACE}_console_{instance_id}", sm.new_stack("Z0"))


def _set_console_stack(instance_id: str, stack: sm.Stack) -> None:
    st.session_state[f"{_NAMESPACE}_console_{instance_id}"] = stack


# --- 9.2.1: stack anatomy ----------------------------------------------------


def _render_stack_anatomy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "anatomy")
    st.markdown("#### 🏗️ Stack Anatomy")
    demo = sm.new_stack("Z0").push("A").push("A")
    sv.render_stack(demo, label="A stack with two working symbols")
    labels = {"Z0": "bottom marker - marks the bottom, never a real working symbol",
              "A": "stack symbol - a real working symbol the machine pushed"}
    picks = []
    for sym in ["Z0", "A"]:
        pick = st.selectbox(f"What is `{sym}`?", list(labels.values()), key=f"{instance_id}_{sym}", index=None)
        picks.append(pick)
    if st.button("Check", key=f"{instance_id}_check"):
        if picks == [labels["Z0"], labels["A"]]:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider which symbol is the bottom marker.")

    if is_complete(instance_id):
        st.caption("✓ Identified the parts of a stack.")


# --- 9.2.2: input alphabet vs stack alphabet --------------------------------


def _render_input_vs_stack_alphabet(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "alphabets")
    st.markdown("#### 🔤 Two Different Alphabets")
    st.markdown("Input alphabet Σ = {0, 1}. Stack alphabet Γ = {A, Z0}. These need not match at all.")
    choice = st.radio("Must the stack alphabet contain the same symbols as the input alphabet?",
                       ["Yes, they must always be identical.",
                        "No - the stack alphabet is chosen independently; it can use entirely different symbols."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - Σ and Γ are two separate, independently chosen alphabets.")
        else:
            st.warning("Reconsider the example: Γ = {A, Z0} shares nothing with Σ = {0, 1}.")

    if is_complete(instance_id):
        st.caption("✓ Distinguished the input alphabet from the stack alphabet.")


# --- 9.2.3: push experiment --------------------------------------------------


def _render_push_experiment(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "pushexp")
    st.markdown("#### ⬆️ Push")
    stack = _console_stack(instance_id)
    sv.render_stack(stack)
    if st.button("Push 'A'", key=f"{instance_id}_push"):
        _set_console_stack(instance_id, stack.push("A"))
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if is_complete(instance_id):
        st.caption("✓ Pushed a real symbol onto the stack.")


# --- 9.2.4: pop experiment ---------------------------------------------------


def _render_pop_experiment(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "popexp")
    st.markdown("#### ⬇️ Pop")
    key = f"{_NAMESPACE}_console_{instance_id}"
    if key not in st.session_state:
        st.session_state[key] = sm.new_stack("Z0").push("A").push("A")
    stack = st.session_state[key]
    sv.render_stack(stack)
    if st.button("Pop the top symbol", key=f"{instance_id}_pop"):
        if len(stack) > 1:
            st.session_state[key] = stack.pop()
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.rerun()
        else:
            st.warning("Nothing left but the bottom marker.")

    if is_complete(instance_id):
        st.caption("✓ Popped a real symbol from the stack.")


# --- 9.2.5: top-only access challenge ----------------------------------------


def _render_top_only_access_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "toponly")
    st.markdown("#### 🔒 Top-Only Access")
    demo = sm.new_stack("Z0").push("A").push("B").push("C")
    sv.render_stack(demo, label="A stack, three symbols deep")
    choice = st.radio("Can the machine directly inspect the symbol third from the top ('A', at the bottom here)?",
                       ["Yes, a PDA can look at any position in the stack.",
                        "No - a PDA can only ever see and act on the CURRENT TOP symbol."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - to reach 'A', the machine would have to pop 'C' and 'B' off first, which uses them up.")
        else:
            st.warning("Reconsider - this is the whole point of a stack's restricted access discipline.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed top-only access.")


# --- 9.2.6: replacement -------------------------------------------------------


def _render_replacement(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "replace")
    st.markdown("#### 🔁 Replacement")
    st.markdown("Replacing the top X with a string γ removes X, then places γ so its LAST symbol becomes the new top.")
    stack = sm.new_stack("Z0").push("X")
    sv.render_stack(stack, label="Before: top is X")
    choice = st.selectbox("If we replace X with 'AB', what is the new top?", ["X", "A", "B"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "B":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - the LAST symbol written ('B') is the one closest to the top.")
        else:
            st.warning("Reconsider the documented orientation: the last symbol of the replacement is the new top.")

    if is_complete(instance_id):
        st.caption("✓ Understood replacement orientation.")


# --- 9.2.7+9.2.8 (merged): operations vs input are separate; empty input vs empty stack ---


def _render_separate_operations_and_conditions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "separate")
    st.markdown("#### ↔️ Separate Operations, Separate Conditions")
    st.markdown("**Part 1: stack actions and input consumption are independent.**")
    q1 = st.radio("A transition can change the stack WITHOUT reading any input symbol. True or false?",
                   ["True - an epsilon transition can push/pop/replace while consuming no input.", "False"],
                   key=f"{instance_id}_q1", index=None)
    st.markdown("**Part 2: 'remaining input is empty' and 'stack has no working symbols' are different facts.**")
    q2 = st.radio("Can a PDA have consumed all its input while working symbols still sit on the stack?",
                   ["Yes - these are two independent conditions.", "No - they always happen at the same time."],
                   key=f"{instance_id}_q2", index=None)
    if st.button("Check", key=f"{instance_id}_check") and q1 is not None and q2 is not None:
        if q1.startswith("True") and q2.startswith("Yes"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct on both counts.")
        else:
            st.warning("Reconsider both parts - neither condition implies the other.")

    if is_complete(instance_id):
        st.caption("✓ Separated stack actions from input consumption, and input exhaustion from stack exhaustion.")


# --- 9.2.9: invalid stack action ---------------------------------------------


def _render_invalid_stack_action(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "invalid")
    st.markdown("#### ⚠️ An Invalid Action")
    stack = sm.new_stack("Z0").push("A")
    sv.render_stack(stack, label="Current stack (top is A)")
    if st.button("Attempt: pop, but only if the top is 'B'", key=f"{instance_id}_attempt"):
        result = sm.apply_operation(stack, required_top="B", replacement=())
        st.code(f"valid={result.valid}\nreason={result.reason}", language=None)
        if not result.valid:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("The operation was correctly rejected - the actual top ('A') did not match the required top ('B').")
        else:
            st.error("Unexpected: this should have been rejected.")

    if is_complete(instance_id):
        st.caption("✓ Observed a genuinely rejected, invalid stack action.")


# --- 9.2.10: stack operation prediction --------------------------------------


def _render_stack_operation_prediction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "predict")
    st.markdown("#### 🔮 Predict the Result")
    start_stack = sm.new_stack("Z0").push("A").push("A")
    sv.render_stack(start_stack, label="Current stack")
    st.markdown("Operation: replace the top 'A' with 'AA' (push another A).")
    prediction = st.text_input("Predicted new stack, top to bottom, one symbol per line (e.g. 'A,A,A,Z0'):",
                                key=f"{instance_id}_pred")
    if st.button("Check", key=f"{instance_id}_check") and prediction:
        expected = start_stack.replace_top(("A", "A"))
        predicted_syms = [s.strip() for s in prediction.split(",") if s.strip()]
        if predicted_syms == expected.display_top_to_bottom():
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning(f"Not quite - the actual result (top to bottom) is: {expected.display_top_to_bottom()}")

    if is_complete(instance_id):
        st.caption("✓ Correctly predicted a stack operation's result.")


# --- 9.2.11: formalize stack semantics ---------------------------------------


def _render_formalize_stack_semantics(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "formalize")
    st.markdown("#### 📐 Formal Stack Semantics")
    st.markdown(
        "A stack transition acts on the top symbol X: it requires X to match a specific expected symbol, "
        "then replaces X with some string γ (possibly empty) whose LAST symbol becomes the new top."
    )
    if st.button("I understand the formal semantics", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc9_stack_alphabet(_CASE.id, ["A", "Z0"], "Z0")
        st.success("Recorded. Next: the full PDA configuration.")

    if is_complete(instance_id):
        st.caption("✓ Formalized stack semantics.")
    case_file.render_summary(_CASE.id)
