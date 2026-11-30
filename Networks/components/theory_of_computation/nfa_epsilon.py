"""TOC-4.4: epsilon-transitions and epsilon-closure - "move without
reading" (Arc 4 spec S19). Also supplies the dedicated ε-Closure Explorer
(spec S12, S37), reused unchanged as a Sandbox tool.

Modes via config["mode"]:
    "retrieve_epsilon"       - recall ε = the empty string, from Arc 1.
    "epsilon_transition_intro" - q0--ε-->q1: a state change with no input consumed.
    "input_cursor_unchanged"  - the signature visual: cursor position
                                before/after a symbol move vs an ε move.
    "not_alphabet_symbol"    - ε is not itself an input symbol.
    "zero_or_more"           - why the start state is included in its own closure.
    "name_closure"           - name and define ε-closure.
    "epsilon_cycle_demo"     - a real ε-cycle, closure still terminates.
    "closure_of_set"         - ε-closure of a whole set, not just one state.
    "closure_explorer"       - step-by-step BFS expansion of ε-closure,
                              reused unmodified as the Sandbox "ε-Closure
                              Explorer" tool.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import nfa_graph, toc_nfa_model as n

_NAMESPACE = "toc_nfa_epsilon"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "retrieve_epsilon": _render_retrieve_epsilon,
        "epsilon_transition_intro": _render_epsilon_transition_intro,
        "input_cursor_unchanged": _render_input_cursor_unchanged,
        "not_alphabet_symbol": _render_not_alphabet_symbol,
        "zero_or_more": _render_zero_or_more,
        "name_closure": _render_name_closure,
        "epsilon_cycle_demo": _render_epsilon_cycle_demo,
        "closure_of_set": _render_closure_of_set,
        "closure_explorer": _render_closure_explorer,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown nfa_epsilon mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_retrieve_epsilon(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🔁 Retrieve: ε")
    st.markdown("From Arc 1: **ε** is the empty string - the one string with no symbols at all.")
    choice = st.radio("ε is:", ["A special input symbol", "The empty string - zero symbols"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "empty string" in choice:
            st.success("Right - hold onto this exact meaning; it's about to get a machine-transition role too.")
        else:
            st.warning("ε is not a symbol you'd find in an alphabet - it's the empty string itself.")

    if is_complete(instance_id):
        st.caption("✓ Retrieved ε's exact meaning from Arc 1.")


def _render_epsilon_transition_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    nfa = n.NFA(states=["Q0", "Q1"], alphabet=["a"], epsilon_transitions={"Q0": {"Q1"}},
                start="Q0", accept={"Q1"}, meanings={"Q0": "Before any ε-move.", "Q1": "After following the ε-transition."})

    st.markdown("#### ⚡ ε-Transition")
    st.code("q0 --ε--> q1", language=None)
    fig = nfa_graph.render_figure(nfa, active_states={"Q0"})
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")
    st.markdown("The machine can change state **without consuming an input symbol.**")

    choice = st.radio(
        "Taking this ε-transition:",
        ["Consumes one input symbol, just like any other move",
         "Consumes nothing - the machine's state changes, but no input is read"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "Consumes nothing" in choice:
            st.success("Correct.")
        else:
            st.warning("An ε-transition never consumes input - that's exactly what makes it different from every other move.")

    if is_complete(instance_id):
        st.caption("✓ Introduced the ε-transition.")


def _render_input_cursor_unchanged(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 📍 The Input Cursor Does Not Move")
    w = "abb"
    st.markdown("Input:")
    st.code(" ".join(f"[{ch}]" for ch in w), language=None)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Before taking a symbol transition:**")
        st.code("^ a  b  b   (position 0)", language=None)
        st.markdown("**After reading `a`:**")
        st.code("a ^ b  b   (position 1)", language=None)
        st.caption("The cursor moved forward by one.")
    with col2:
        st.markdown("**Before taking an ε-transition:**")
        st.code("^ a  b  b   (position 0)", language=None)
        st.markdown("**After the ε-transition:**")
        st.code("^ a  b  b   (position 0)", language=None)
        st.caption("The cursor did not move - the machine's state changed anyway.")

    choice = st.radio(
        "After an ε-transition, the input position is:",
        ["Advanced by one symbol, same as any move", "Exactly where it was before"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("Exactly"):
            st.success("Correct - the machine moved, but the input did not.")
        else:
            st.warning("An ε-transition never advances the input position - only symbol transitions do.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed the input cursor never moves on an ε-transition.")


def _render_not_alphabet_symbol(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🚫 ε Is Not an Alphabet Symbol")
    st.markdown("Alphabet: Σ = {a, b}")
    choice = st.radio(
        "Is ε one of the symbols the machine reads from the input?",
        ["Yes - ε is just another symbol like a or b", "No - ε is a special kind of move, not a symbol from Σ"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - ε-transitions are a separate mechanism, never a member of the alphabet.")
        else:
            st.warning("ε never appears in Σ - it labels a special no-input move, not a real symbol.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed ε is not an alphabet symbol.")


def _render_zero_or_more(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 0️⃣➕ Zero or More ε-Transitions")
    st.markdown("ε-closure is defined using **zero or more** ε-transitions - not \"one or more.\"")
    choice = st.radio(
        "Is a state always included in its own ε-closure, even with no ε-transitions at all?",
        ["No - it needs at least one ε-move to be included", "Yes - zero moves is allowed, so the state includes itself"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("Yes"):
            st.success("Correct - every state is ε-reachable from itself using zero moves.")
        else:
            st.warning("Zero moves counts - a state is always part of its own ε-closure.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed a state is always in its own ε-closure.")


def _render_name_closure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    nfa = n.NFA_EPSILON_CHAIN

    st.markdown("#### 🏷️ ε-Closure")
    st.info("**ε-closure(q)**: all states reachable from q using zero or more ε-transitions (including q itself).")
    st.code("q0 --ε--> q1\nq1 --ε--> q2\nq1 --ε--> q3", language=None)
    closure = n.epsilon_closure(nfa, "Q0")
    st.markdown(f"ε-closure(Q0) = {{{', '.join(sorted(closure))}}}")
    fig = nfa_graph.render_figure(nfa, active_states=closure)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")

    choice = st.radio(
        "ε-closure(Q0) includes Q2 and Q3 because:",
        ["Q2 and Q3 happen to be accepting states", "Both are reachable from Q0 by following one or more ε-transitions"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "reachable" in choice:
            st.success("Correct - reachability by ε-transitions, nothing to do with acceptance.")
        else:
            st.warning("Closure is about ε-reachability, not about which states happen to be accepting.")

    if is_complete(instance_id):
        st.caption("✓ Named and computed a real ε-closure.")


def _render_epsilon_cycle_demo(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    nfa = n.NFA_EPSILON_CYCLE

    st.markdown("#### 🔄 ε-Cycle")
    st.code("Q1 --ε--> Q2\nQ2 --ε--> Q1", language=None)
    fig = nfa_graph.render_figure(nfa, active_states={"Q1"})
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")

    if st.button("Compute ε-closure(Q1)", key=f"{instance_id}_compute"):
        st.session_state[f"{instance_id}_computed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if st.session_state.get(f"{instance_id}_computed"):
        closure = n.epsilon_closure(nfa, "Q1")
        st.success(f"ε-closure(Q1) = {{{', '.join(sorted(closure))}}} - finite, even though the states point to each other in a cycle.")
        st.caption("The computation tracks which states have already been visited, so it never loops forever.")

    if is_complete(instance_id):
        st.caption("✓ Computed an ε-closure through a cycle safely.")


def _render_closure_of_set(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    nfa = n.NFA_EPSILON_CHAIN

    st.markdown("#### ➕ ε-Closure of a Set")
    st.markdown("So far: ε-closure of one state. What about a whole active SET at once?")
    options = nfa.states
    picked = st.multiselect("Pick a starting set:", options, default=["Q1"], key=f"{instance_id}_picked")
    if st.button("Compute ε-closure of this set", key=f"{instance_id}_compute") and picked:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        closure = n.epsilon_closure_of_set(nfa, set(picked))
        st.success(f"ε-closure({{{', '.join(picked)}}}) = {{{', '.join(sorted(closure))}}}")
        st.caption("The closure of a set is just the union of each member's own closure.")

    if is_complete(instance_id):
        st.caption("✓ Computed the ε-closure of a whole set.")


# --- ε-Closure Explorer (also a Sandbox tool, spec S12/S37) ---------------


def _explorer_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_explorer_state", {}).setdefault(instance_id, {"step": 0})


def _closure_levels(nfa: n.NFA, start_states: set[str]) -> list[set[str]]:
    """Cumulative ε-closure levels: level 0 is the starting set itself,
    level k adds whatever became newly ε-reachable at that hop - exactly
    spec S12's "Step 0: q0 / Step 1: q0,q1 / Step 2: ..." presentation."""
    closure = set(start_states)
    levels = [set(closure)]
    frontier = set(closure)
    while frontier:
        next_frontier: set[str] = set()
        for s in frontier:
            for dest in nfa.epsilon_destinations(s):
                if dest not in closure:
                    next_frontier.add(dest)
        if not next_frontier:
            break
        closure |= next_frontier
        levels.append(set(closure))
        frontier = next_frontier
    return levels


def _render_closure_explorer(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    nfa_ref = config.get("nfa_ref", "epsilon_chain")
    nfa = n.ALL_REFERENCE_NFAS[nfa_ref]
    state = _explorer_state(instance_id)

    st.markdown("#### 🔎 ε-Closure Explorer")
    start_states = st.multiselect("Starting state(s):", nfa.states, default=[nfa.start] if nfa.start else [], key=f"{instance_id}_start")
    if not start_states:
        st.caption("Choose at least one starting state.")
        return

    levels = _closure_levels(nfa, set(start_states))
    step = max(0, min(state["step"], len(levels) - 1))
    state["step"] = step
    current = levels[step]

    st.markdown(f"**Step {step}:** {{{', '.join(sorted(current))}}}")
    fig = nfa_graph.render_figure(nfa, active_states=current)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")

    col1, col2, col3 = st.columns(3)
    if col1.button("◀ Previous step", key=f"{instance_id}_prev", disabled=step == 0):
        state["step"] = step - 1
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if col2.button("Next step ▶", key=f"{instance_id}_next", disabled=step == len(levels) - 1):
        state["step"] = step + 1
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if col3.button("Jump to full closure", key=f"{instance_id}_jump"):
        state["step"] = len(levels) - 1
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if step == len(levels) - 1:
        st.success(f"Full ε-closure reached: {{{', '.join(sorted(current))}}}")

    if is_complete(instance_id):
        st.caption("✓ Stepped through ε-closure expansion one hop at a time.")
