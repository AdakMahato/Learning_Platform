"""TOC-3.1: turning Arc 2's semantic memory into an actual deterministic
transition system - retrieval, update rules, assembling the graph, and
discovering determinism itself (Arc 3 spec S12).

Modes via config["mode"]:
    "retrieve_memory"   - retrieval (not reteaching) of Arc 2's EVEN/ODD
                          memory, explicitly reconnected to the Case File.
    "update_memory"     - guided EVEN/ODD update rules with the "0 never
                          changes parity, 1 always toggles it" reasoning.
    "graph_the_memory"  - the learner fills in all four transitions
                          themselves, then sees the assembled graph.
    "discover_determinism" - the broken "EVEN+1 -> ODD or EVEN?" scenario,
                          leading to the word "deterministic" - with the
                          two companion misconceptions defeated explicitly.
    "lookup_transition" - several concrete lookups, deliberately without
                          introducing delta notation yet.
    "consolidate_memory_link" - "what is the machine storing?" tying back
                          to Arc 2's own framing.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, dfa_graph, toc_dfa_model as d, toc_tokens

_NAMESPACE = "toc_dfa_foundations"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "retrieve_memory": _render_retrieve_memory,
        "update_memory": _render_update_memory,
        "graph_the_memory": _render_graph_the_memory,
        "discover_determinism": _render_discover_determinism,
        "lookup_transition": _render_lookup_transition,
        "consolidate_memory_link": _render_consolidate,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown dfa_foundations mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Retrieve the memory ----------------------------------------------


def _render_retrieve_memory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = d.DFA_EVEN_ONES

    st.markdown("#### 🔁 Retrieve the Memory")
    st.caption("From Arc 2, Case #001 - binary strings with an even number of 1s.")

    histories = ["", "0", "1", "10", "101", "1011"]
    st.markdown("**What information still matters after each of these histories?**")
    for h in histories:
        toc_tokens.render_token_strip(h)

    entry = case_file.get_case("case_a")
    if entry and entry.get("arc2_relevant_information"):
        st.info(f"From your Case File (Arc 2): relevant memory = {entry['arc2_relevant_information']}")

    choice = st.radio("What still matters?", ["The exact history", "The parity (EVEN/ODD) of the number of 1s seen"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "parity" in choice:
            st.success("Right - exactly what you found in Arc 2.")
        else:
            st.warning("Recall Arc 2: only the parity of the count matters, not the full history.")

    if is_complete(instance_id):
        st.caption("✓ Retrieved the Arc 2 memory model.")


# --- Update the memory ---------------------------------------------------


def _render_update_memory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = d.DFA_EVEN_ONES

    st.markdown("#### 🔄 Update the Memory")
    st.markdown("**Predict each update, then check it:**")
    pairs = [("EVEN", "1"), ("ODD", "1"), ("EVEN", "0"), ("ODD", "0")]
    answered = 0
    for (s, a) in pairs:
        key = f"{instance_id}_{s}_{a}"
        pred = st.selectbox(f"{s} + {a} →", dfa.states, key=key, index=None, placeholder="predict...")
        if pred is not None:
            answered += 1
            actual = dfa.transitions[(s, a)]
            if pred == actual:
                st.success(f"Correct — {actual}.")
            else:
                st.warning(f"Actually {actual}.")
    if answered == len(pairs):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    st.info("0 never changes the number of 1s, so parity never changes. 1 always adds one more 1, so parity always toggles.")

    if is_complete(instance_id):
        st.caption("✓ Understood why each update behaves the way it does.")


# --- Graph the memory (learner assembles it) -----------------------------


def _render_graph_the_memory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = d.DFA_EVEN_ONES

    st.markdown("#### 🕸️ Graph the Memory")
    st.markdown("Define all four destinations yourself:")
    pairs = [("EVEN", "0"), ("EVEN", "1"), ("ODD", "0"), ("ODD", "1")]
    choices: dict[tuple[str, str], str | None] = {}
    for (s, a) in pairs:
        choices[(s, a)] = st.selectbox(f"{s} + {a} →", dfa.states, key=f"{instance_id}_{s}_{a}", index=None, placeholder="choose...")

    if st.button("Assemble the graph", key=f"{instance_id}_assemble"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        all_correct = all(choices[k] == dfa.transitions[k] for k in pairs)
        if all_correct:
            st.success("Correct - here is the machine you just built:")
        else:
            st.warning("Some destinations don't match the real update rule yet - here is the correct machine for comparison:")
        fig = dfa_graph.render_figure(dfa)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")

    if is_complete(instance_id):
        st.caption("✓ Assembled the graph from your own transition choices.")


# --- Discover determinism -----------------------------------------------


def _render_discover_determinism(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### ⚖️ One Answer, Not Two")
    st.markdown("Suppose someone proposed this for EVEN + 1:")
    st.code("EVEN + 1 → ODD\nEVEN + 1 → EVEN", language=None)
    st.markdown("**What should the machine do?**")

    choice = st.radio("Your answer:", [
        "Both are fine - the machine can pick either one",
        "Only one of these can be correct - the machine must have exactly one destination",
    ], key=f"{instance_id}_pred", index=None)
    if st.button("Reveal", key=f"{instance_id}_reveal") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "exactly one" in choice:
            st.success("Right.")
        else:
            st.warning("A checker that could go two different ways for the same situation could not reliably decide anything.")
        st.info(
            "A machine with exactly one destination for every (state, symbol) pair is called "
            "**deterministic**."
        )
        st.markdown(
            "- Deterministic does **not** mean the machine has only one state.\n"
            "- Deterministic does **not** mean the machine has only one accepting state.\n"
            "- It means: for a given state and a given input symbol, there is exactly one destination."
        )

    if is_complete(instance_id):
        st.caption("✓ Discovered why a checker must be deterministic.")


# --- Lookup transitions (no delta yet) ------------------------------------


def _render_lookup_transition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = d.DFA_EVEN_ONES

    st.markdown("#### 🔎 Look Up a Transition")
    st.caption("current state + input symbol → next state")
    lookups = [("EVEN", "1"), ("ODD", "0"), ("ODD", "1"), ("EVEN", "0")]
    answered = 0
    for (s, a) in lookups:
        pred = st.selectbox(f"{s} + {a} = ?", dfa.states, key=f"{instance_id}_{s}_{a}", index=None, placeholder="look it up...")
        if pred is not None:
            answered += 1
            actual = dfa.transitions[(s, a)]
            st.markdown(("✅" if pred == actual else "❌ actually " + actual))
    if answered == len(lookups):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Performed several transition lookups.")


# --- Consolidate ------------------------------------------------------


def _render_consolidate(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### 🧭 What Is the Machine Storing?")
    choice = st.radio("What is the machine storing?", [
        "Every symbol it has ever read",
        "A finite summary of the past that preserves everything that may still matter",
    ], key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "finite summary" in choice:
            st.success("Exactly - this is Arc 2's memory model, now expressed as a deterministic machine.")
        else:
            st.warning("Recall Arc 2: the machine never stores the full input, only a finite relevant summary.")

    if is_complete(instance_id):
        st.caption("✓ Reconnected the deterministic machine to Arc 2's memory model.")
