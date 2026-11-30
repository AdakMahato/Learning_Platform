"""TOC-4.3: precise NFA acceptance semantics - "when a path is enough"
(Arc 4 spec S18). Stages 2-4 (complete success / success+failure / all
failure) and stage 7 (not-random reinforcement) deliberately REUSE
nfa_foundations's "computation_tree" and "not_random" modes directly
(different nfa_ref/input/instance_id) rather than duplicating that logic
here - this module supplies only the genuinely new pieces: the early-accept
misconception, the plain-language existential idea, and the DFA-vs-NFA
acceptance comparison.

Modes via config["mode"]:
    "early_accept"    - an accepting state is active mid-run; the input
                        isn't finished yet, so nothing is decided.
    "existential_idea" - "at least one complete path succeeds," in plain
                        language, with an optional formal ∃ afterward.
    "dfa_vs_nfa_table" - side-by-side acceptance-rule comparison.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import nfa_graph, toc_nfa_model as n

_NAMESPACE = "toc_nfa_acceptance"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "early_accept": _render_early_accept,
        "existential_idea": _render_existential_idea,
        "dfa_vs_nfa_table": _render_dfa_vs_nfa_table,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown nfa_acceptance mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_early_accept(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    nfa = n.NFA_CONTAINS_101
    w = "1011"
    mid = 3  # right after consuming "101"

    st.markdown("#### ⏳ Reached Accepting, But Not Finished")
    trace = n.run_trace(nfa, w)
    mid_active = trace[mid]["active_after_closure"]
    st.markdown(f"Input: `{w}`. After consuming `{w[:mid]}` (not the whole string yet):")
    st.markdown(f"Active states: {{{', '.join(sorted(mid_active))}}}")
    fig = nfa_graph.render_figure(nfa, active_states=mid_active)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")
    st.caption(f"`FOUND` (accepting) is already active - but `{len(w) - mid}` symbol(s) of input remain: `{w[mid:]}`.")

    choice = st.radio(
        f"Is `{w}` accepted at this point?",
        ["Yes - an accepting state is already active", "No - the input has not been fully consumed yet"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Reveal", key=f"{instance_id}_reveal") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - acceptance is only checked after the ENTIRE input is consumed.")
            final_active = trace[-1]["active_after_closure"]
            verdict = "ACCEPT" if final_active & nfa.accept else "REJECT"
            st.info(f"After consuming all of `{w}`: active = {{{', '.join(sorted(final_active))}}} → **{verdict}**.")
        else:
            st.warning("Not yet - reaching an accepting state mid-run means nothing by itself. The input isn't finished.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed acceptance is only checked after the whole input is consumed.")


def _render_existential_idea(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### ∃ At Least One Path Is Enough")
    st.info("**In plain language:** a string is accepted if AT LEAST ONE complete path through the "
            "machine consumes the whole string and ends in an accepting state.")
    choice = st.radio(
        "For an NFA to accept a string:",
        ["Every possible path must end in an accepting state",
         "At least one complete path must end in an accepting state - the rest can fail"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "At least one" in choice:
            st.success("Correct.")
            st.markdown("Formally, this is sometimes written using the existential quantifier **∃** "
                        "(\"there exists\"): *there exists a complete path ending in an accepting state.* "
                        "The symbol is just notation for the plain-language idea above - not a new concept.")
        else:
            st.warning("Not every path needs to succeed - only one complete path has to.")

    if is_complete(instance_id):
        st.caption("✓ Understood existential acceptance.")


def _render_dfa_vs_nfa_table(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 📊 DFA vs NFA Acceptance")
    st.markdown(
        "| | DFA | NFA |\n"
        "|---|---|---|\n"
        "| Current information | one state | a set of possible states |\n"
        "| On one symbol | exactly one destination | zero, one, or several destinations |\n"
        "| Execution | one path | possibly many paths at once |\n"
        "| Acceptance | inspect the one final state | at least one complete path ends accepting |\n"
    )
    choice = st.radio(
        "Compared to a DFA, an NFA's acceptance rule is:",
        ["The same rule, just applied to a bigger machine",
         "Genuinely different - it asks whether at least one possibility succeeded, not what the one final state is"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "Genuinely different" in choice:
            st.success("Correct.")
        else:
            st.warning("It's a different question entirely - existence of a successful path, not inspection of one final state.")

    if is_complete(instance_id):
        st.caption("✓ Compared DFA and NFA acceptance rules directly.")
