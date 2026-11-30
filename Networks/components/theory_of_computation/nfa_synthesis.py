"""TOC-4.6: synthesizing NFA and epsilon-NFA execution into one coherent
model (Arc 4 spec S21). Stages 1-3 (frontier as a set / branch
disappearance / branch merging) deliberately REUSE nfa_active_sets'
existing modes via the mission YAML (fresh instance_ids) rather than
duplicating that teaching here - this module supplies only the genuinely
new synthesis pieces: walking one input symbol through the full
closure -> consume -> closure cycle explicitly, the epsilon-vs-symbol
input-position contrast, and the final acceptance/synthesis checkpoints.

Modes via config["mode"]:
    "full_cycle_walkthrough" - one input symbol, explicitly split into its
                              three moments: ε-closure before, consuming
                              the symbol, ε-closure after.
    "position_contrast"     - symbol transitions advance the input
                              position; ε-transitions never do - shown
                              side by side for the SAME machine.
    "final_acceptance"      - the closing rule: accept iff the final
                              active set intersects F.
    "synthesis"             - the arc's culminating statement (spec S89).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import nfa_graph, toc_nfa_model as n

_NAMESPACE = "toc_nfa_synthesis"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "full_cycle_walkthrough": _render_full_cycle_walkthrough,
        "position_contrast": _render_position_contrast,
        "final_acceptance": _render_final_acceptance,
        "synthesis": _render_synthesis,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown nfa_synthesis mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_full_cycle_walkthrough(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    nfa = n.NFA_ALTERNATIVE
    w = "a"

    st.markdown("#### 🔁 One Step, Three Moments")
    trace = n.run_trace(nfa, w)
    initial = trace[0]["active_after_closure"]
    step = trace[1]

    st.markdown(f"**Moment 1 — ε-closure of the start state:** {{{', '.join(sorted(initial))}}}")
    fig1 = nfa_graph.render_figure(nfa, active_states=initial)
    st.plotly_chart(fig1, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig1")

    st.markdown(f"**Moment 2 — consume `{w}`, BEFORE closure:** {{{', '.join(sorted(step['active_after_symbol'])) or '∅'}}}")
    fig2 = nfa_graph.render_figure(nfa, active_states=step["active_after_symbol"])
    st.plotly_chart(fig2, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig2")

    st.markdown(f"**Moment 3 — ε-closure again, AFTER consuming `{w}`:** {{{', '.join(sorted(step['active_after_closure']))}}}")
    fig3 = nfa_graph.render_figure(nfa, active_states=step["active_after_closure"])
    st.plotly_chart(fig3, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig3")

    if st.button("I see all three moments", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("This closure → consume → closure cycle repeats for every symbol in the input.")

    if is_complete(instance_id):
        st.caption("✓ Walked through one full closure-consume-closure cycle.")


def _render_position_contrast(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 📍 Symbol Moves the Input. ε Never Does.")
    st.markdown(
        "| | Symbol transition | ε-transition |\n"
        "|---|---|---|\n"
        "| Input position | advances by one | unchanged |\n"
        "| Consumes input | yes | no |\n"
        "| Changes machine state | yes, based on the symbol | yes, for free |\n"
    )
    choice = st.radio(
        "Across an entire run, which moves account for input position advancing?",
        ["Both symbol and ε moves advance it equally", "Only symbol moves ever advance it - ε moves never do"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("Only symbol"):
            st.success("Correct.")
        else:
            st.warning("ε moves never advance the input position, no matter how many of them fire.")

    if is_complete(instance_id):
        st.caption("✓ Contrasted symbol-moves against ε-moves on input position.")


def _render_final_acceptance(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🏁 The Closing Rule")
    st.code("accept  iff  (final active state set) ∩ F ≠ ∅\nreject  iff  (final active state set) ∩ F = ∅", language=None)
    choice = st.radio(
        "At the end of a run, the machine accepts when:",
        ["Every state in the final active set is accepting",
         "At least one state in the final active set is accepting"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "At least one" in choice:
            st.success("Correct - the final active set only needs to intersect F, not be a subset of it.")
        else:
            st.warning("It doesn't need to be every state - just at least one accepting state has to be in the final active set.")

    if is_complete(instance_id):
        st.caption("✓ Stated the final acceptance rule precisely.")


def _render_synthesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🧭 Synthesis")
    st.info(
        "A DFA keeps one possible state at a time.\n\n"
        "An NFA can keep several possible states alive.\n\n"
        "A failed path does not kill the other possibilities.\n\n"
        "A string is accepted when at least one complete path ends in an accepting state.\n\n"
        "An ε-transition changes the machine's state without consuming input.\n\n"
        "So an NFA is best understood as a finite-state machine that represents a set of "
        "possible computations."
    )
    if st.button("This is my understanding too", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("This is exactly the mental model the rest of the course will build on.")

    if is_complete(instance_id):
        st.caption("✓ Reached the arc's synthesis statement.")
