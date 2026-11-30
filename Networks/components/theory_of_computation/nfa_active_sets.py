"""TOC-4.2: from "one possible path" to "a set of possible states" - the
active state set as the operational way to think about NFA execution
(Arc 4 spec S17).

Modes via config["mode"]:
    "one_vs_many"       - DFA's single q1 vs NFA's {q1,q3}.
    "name_active_set"   - name the term.
    "frontier_update"   - given an active set and a symbol, predict the
                          resulting set.
    "duplicate_merge"   - two branches landing on the same state merge -
                          true set semantics, never a duplicate.
    "branch_no_transition" - one active state has no transition on the
                          symbol; only that possibility disappears.
    "empty_active_set"  - the active set can become {} - interpret it.
    "consolidate"       - checkpoint.

The "complete execution" stage of this mission (spec S17.7) is deliberately
NOT reimplemented here - it reuses nfa_synchronized_view's "execute" mode
directly (the NFA String Conveyor), exactly as the mission YAML wires it.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_nfa_model as n

_NAMESPACE = "toc_nfa_active_sets"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "one_vs_many": _render_one_vs_many,
        "name_active_set": _render_name_active_set,
        "frontier_update": _render_frontier_update,
        "duplicate_merge": _render_duplicate_merge,
        "branch_no_transition": _render_branch_no_transition,
        "empty_active_set": _render_empty_active_set,
        "consolidate": _render_consolidate,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown nfa_active_sets mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_one_vs_many(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 1️⃣ vs 🔢 One State, or a Set of States")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**DFA, after some input:**")
        st.code("q1", language=None)
    with col2:
        st.markdown("**NFA, after some input:**")
        st.code("{q1, q3}", language=None)

    choice = st.radio(
        "What does the set {q1, q3} represent?",
        ["The machine is confused between q1 and q3",
         "Both q1 and q3 are still possible - two computation paths are still alive"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "still alive" in choice:
            st.success("Right.")
        else:
            st.warning("The machine isn't confused - it is legitimately tracking two live possibilities.")

    if is_complete(instance_id):
        st.caption("✓ Compared a DFA's single state to an NFA's set of states.")


def _render_name_active_set(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🏷️ Active State Set")
    st.info("**Active state set**: the states that currently represent still-possible computations.")
    choice = st.radio(
        "The active state set after reading some input is:",
        ["Every state the machine has ever visited",
         "Exactly the states still reachable as a possible current position, right now"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "right now" in choice:
            st.success("Correct - it's a snapshot of current possibilities, not a history.")
        else:
            st.warning("It's not a history of every visited state - only the ones still possible right now.")

    if is_complete(instance_id):
        st.caption("✓ Named the active state set precisely.")


def _render_frontier_update(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### ➡️ Frontier Update")
    st.markdown("Active set: `{q1, q2}`. Read `a`.")
    st.code("q1 --a--> q3\nq2 --a--> q4", language=None)
    st.markdown("**Predict the new active set:**")
    prediction = st.multiselect("Select every state that should be active afterward:",
                                 ["q1", "q2", "q3", "q4"], key=f"{instance_id}_pred")
    if st.button("Check", key=f"{instance_id}_check_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if set(prediction) == {"q3", "q4"}:
            st.success("Correct - {q3, q4}. Neither q1 nor q2 is active anymore; the input has moved past them.")
        else:
            st.warning("The new active set is {q3, q4} - only the destinations of this step, not the states you started from.")

    if is_complete(instance_id):
        st.caption("✓ Updated the frontier for one input symbol.")


def _render_duplicate_merge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🔗 Duplicate Destinations Merge")
    st.markdown("Active set: `{q1, q2}`. Read `a`.")
    st.code("q1 --a--> q3\nq2 --a--> q3", language=None)
    choice = st.radio(
        "What is the new active set?",
        ["{q3, q3} - one copy for each branch that reached it",
         "{q3} - a set never contains two copies of the same state"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("{q3} "):
            st.success("Correct - {q3}. Sets never contain duplicates, no matter how many branches arrive there.")
        else:
            st.warning("A set cannot contain a repeated element - both branches simply agree the answer is q3.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed duplicate destinations merge into one set entry.")


def _render_branch_no_transition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🕳️ One Branch, No Transition")
    st.markdown("Active set: `{q1, q2}`. Read `a`.")
    st.code("q1: no transition defined on a\nq2 --a--> q3", language=None)
    choice = st.radio(
        "What is the new active set?",
        ["{} - since q1 had no transition, the whole machine fails",
         "{q3} - only q1's possibility disappears; q2's still continues"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("{q3}"):
            st.success("Correct - {q3}. A missing transition only removes that ONE branch's possibility.")
        else:
            st.warning("Only q1's possibility disappears - q2's branch is unaffected and continues to q3.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed one branch's missing transition only removes that branch.")


def _render_empty_active_set(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### ∅ The Empty Active Set")
    st.markdown("Active set: `{q1}`. Read `a`. `q1` has no transition on `a`.")
    st.code("New active set: {}", language=None)
    choice = st.radio(
        "What does an empty active set mean?",
        ["The machine crashed - this is an error",
         "No possible computation survives - the string is rejected"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "rejected" in choice:
            st.success("Correct - an empty active set is a completely normal, well-defined reject, not an error.")
        else:
            st.warning("This isn't a crash - it's simply the case where every possibility has died. That means reject.")

    if is_complete(instance_id):
        st.caption("✓ Interpreted an empty active set correctly.")


def _render_consolidate(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🧭 Thinking in Active Sets")
    st.markdown(
        "An NFA can be understood operationally by carrying forward the SET of states that are "
        "still possible after each input symbol - never a single state, never a full history, "
        "and never more than one copy of the same state."
    )
    if st.button("I understand this model", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Good - this is the operational model the rest of the arc builds on.")

    if is_complete(instance_id):
        st.caption("✓ Consolidated the active-state-set execution model.")
