"""TOC-4.1: introducing nondeterminism by confronting deterministic
commitment - the machine does not have to choose yet (Arc 4 spec S16).

Modes via config["mode"]:
    "retrieve_determinism"  - recall Arc 3's DFA rule and why it exists.
    "two_destinations"      - q0--a-->q1, q0--a-->q2: what should happen?
    "name_nondeterministic" - name and define the idea.
    "not_random"            - explicitly defeat the "NFA = random" misconception.
    "computation_tree"      - explore a real computation tree (reused,
                              parameterized by config["focus"], for the
                              "watch a branch die" and "watch a branch
                              succeed" stages too - spec S16.16/16.17).
    "consolidate"           - DFA-vs-NFA state-count comparison checkpoint.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import computation_tree_graph as ctg, nfa_graph, toc_nfa_model as n

_NAMESPACE = "toc_nfa_foundations"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "retrieve_determinism": _render_retrieve_determinism,
        "two_destinations": _render_two_destinations,
        "name_nondeterministic": _render_name_nondeterministic,
        "not_random": _render_not_random,
        "computation_tree": _render_computation_tree,
        "consolidate": _render_consolidate,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown nfa_foundations mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Retrieve DFA determinism -------------------------------------------


def _render_retrieve_determinism(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🔁 Retrieve: Exactly One Destination")
    st.markdown("From Arc 3: a DFA has **exactly one** destination for every (state, symbol) pair.")
    choice = st.radio(
        "Why did the DFA need that rule?",
        ["So the machine could run faster",
         "So the machine's next state is always fully determined - never ambiguous"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "never ambiguous" in choice:
            st.success("Right - determinism is about certainty of the next state, not speed.")
        else:
            st.warning("Determinism isn't about speed - it's about never leaving the next state ambiguous.")

    if is_complete(instance_id):
        st.caption("✓ Retrieved why DFA determinism exists.")


# --- Two legal destinations ----------------------------------------------


def _render_two_destinations(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    nfa = n.NFA_INTRO_BRANCHING

    st.markdown("#### 🤔 Two Legal Destinations")
    st.code("q0 --a--> q1\nq0 --a--> q2", language=None)
    fig = nfa_graph.render_figure(nfa, active_states={"START"}, show_formal_labels=True)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")
    st.markdown("**What should happen after reading `a` from the start state?**")

    choice = st.radio(
        "Your answer:",
        ["The machine must pick exactly one of q1 or q2, right now",
         "Both q1 and q2 are genuinely possible - the machine can represent both at once"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "represent both" in choice:
            st.success("Right - this is exactly what a nondeterministic machine allows.")
        else:
            st.warning("A DFA would have to pick one - but this machine doesn't have to yet.")

    if is_complete(instance_id):
        st.caption("✓ Observed two genuinely legal destinations for the same input.")


# --- Name nondeterministic ------------------------------------------------


def _render_name_nondeterministic(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🏷️ Nondeterministic")
    st.info(
        "**Nondeterministic**: a machine may represent more than one possible next state "
        "for the same current state and input symbol."
    )
    choice = st.radio(
        "A nondeterministic machine is best understood as one that:",
        ["Behaves unpredictably, like rolling dice",
         "Can keep more than one possible next state alive for the same situation"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "keep more than one" in choice:
            st.success("Correct.")
        else:
            st.warning("Not dice - the machine represents every allowed possibility, not a random pick.")

    if is_complete(instance_id):
        st.caption("✓ Named nondeterminism precisely.")


# --- Not random -------------------------------------------------------


def _render_not_random(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🎲 Not Random")
    st.markdown("**Does the machine flip a coin to choose q1 or q2?**")
    choice = st.radio(
        "Your answer:",
        ["Yes - it picks one at random and discards the other",
         "No - both possibilities are kept conceptually alive at once"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Reveal", key=f"{instance_id}_reveal") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - nondeterminism is not randomness. No coin flips, no probabilities.")
        else:
            st.warning("The machine never discards a possibility just to pick one - it represents every allowed path.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed nondeterministic does not mean random.")


# --- Computation tree (reused for stages 4.1.5/4.1.6/4.1.7) ---------------


def _render_computation_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    nfa_ref = config.get("nfa_ref", "intro_branching")
    nfa = n.ALL_REFERENCE_NFAS[nfa_ref]
    input_options = config.get("input_options", ["ab", "aa"])
    title = config.get("title", "🌳 Explore the Computation Tree")
    focus = config.get("focus")  # None | "dies" | "succeeds"

    st.markdown(f"#### {title}")
    w = st.selectbox("Choose an input to run:", input_options, key=f"{instance_id}_input")

    if st.button("Build the computation tree", key=f"{instance_id}_build"):
        st.session_state[f"{instance_id}_built"] = w
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    built_w = st.session_state.get(f"{instance_id}_built")
    if built_w is not None:
        tree, truncated = n.build_computation_tree(nfa, built_w)
        fig = ctg.render_tree_figure(tree, nfa.accept, len(built_w))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")
        if truncated:
            st.caption("This tree was too large to show in full - it has been cut off at a safe size.")

        leaves = n.tree_leaf_verdicts(nfa, tree, len(built_w))
        for leaf in leaves:
            icon = {"accept": "✅", "reject": "❌", "dead_end": "💀"}[leaf["verdict"]]
            label = {"accept": "complete path, ACCEPTS", "reject": "complete path, rejects",
                      "dead_end": "dead end (no transition - this possibility disappears)"}[leaf["verdict"]]
            st.markdown(f"{icon} **{leaf['state']}** at position {leaf['position']} - {label}")

        overall = "ACCEPT" if n.accepts(nfa, built_w) else "REJECT"
        st.markdown(f"**Overall result on `{built_w}`: {overall}**")

        if focus == "dies":
            st.info("Notice: one branch above hit a dead end. The other branches are unaffected by that death.")
        elif focus == "succeeds":
            st.success("Notice: one complete branch reached an accepting state after consuming all the input - that alone is enough for the whole machine to accept.")

    if is_complete(instance_id):
        st.caption("✓ Explored a real computation tree.")


# --- Consolidate ------------------------------------------------------


def _render_consolidate(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🧭 One State, or Several")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**DFA**")
        st.markdown("- One current state at a time\n- One destination per symbol")
    with col2:
        st.markdown("**NFA**")
        st.markdown("- Possibly several current states at once\n- Zero, one, or several destinations per symbol")

    choice = st.radio(
        "An NFA is best summarized as:",
        ["A DFA with extra arrows drawn on it",
         "A machine that represents a set of possible computations at once"],
        key=f"{instance_id}_check", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "set of possible computations" in choice:
            st.success("Exactly - hold onto this framing for the rest of the arc.")
        else:
            st.warning("It's not just extra arrows - the whole execution model changes to tracking possibilities.")

    if is_complete(instance_id):
        st.caption("✓ Consolidated the DFA-vs-NFA distinction.")
