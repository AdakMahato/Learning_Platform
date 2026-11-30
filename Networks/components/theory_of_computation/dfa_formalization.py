"""TOC-3.3 (naming the rule precisely) and TOC-3.4's non-reused content
(final-state acceptance semantics, the recognized language L(D)) -
Arc 3 spec S14-S15, S42.

Modes via config["mode"]:
    "delta_intro"          - names the already-familiar lookup as δ(q,a)=p.
    "formal_tuple_intro"   - D=(Q,Σ,δ,q0,F), each part visually mapped to
                             the graph/table the learner already knows.
    "f_is_a_set"           - zero / one / multiple / all accepting states,
                             with tiny concrete machines for each.
    "start_state_epsilon"  - q0 named formally, epsilon re-confirmed.
    "formal_assembly"      - assemble the tuple from parts, then reverse.
    "final_state_emphasis" - acceptance depends ONLY on the final state,
                             never an accepting-looking state visited
                             mid-execution.
    "recognized_language"  - L(D) = {w in Sigma* | D accepts w}, and the
                             three-way distinction: target language / DFA
                             / language recognized by the DFA.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import dfa_graph, toc_dfa_model as d

_NAMESPACE = "toc_dfa_formalization"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "delta_intro": _render_delta_intro,
        "formal_tuple_intro": _render_formal_tuple_intro,
        "f_is_a_set": _render_f_is_a_set,
        "start_state_epsilon": _render_start_state_epsilon,
        "formal_assembly": _render_formal_assembly,
        "final_state_emphasis": _render_final_state_emphasis,
        "recognized_language": _render_recognized_language,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown dfa_formalization mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- delta ---------------------------------------------------------------


def _render_delta_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = d.DFA_EVEN_ONES

    st.markdown("#### δ")
    st.markdown("You've already been doing this - now it gets a formal name.")
    st.code("δ(q, a) = p", language=None)
    st.markdown("**δ takes the current state and the next input symbol, and tells us the unique next state.**")
    st.markdown("So the lookups you already did are written:")
    st.code("δ(EVEN, 1) = ODD\nδ(ODD, 1) = EVEN\nδ(EVEN, 0) = EVEN\nδ(ODD, 0) = ODD", language=None)

    choice = st.radio("δ is the formal name for:", ["A brand new idea", "The transition rule you've already been using"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "already" in choice:
            st.success("Right - δ is just notation for something you already understand.")
        else:
            st.warning("δ isn't new - it's exactly the lookup you've already performed several times.")

    if is_complete(instance_id):
        st.caption("✓ Named the transition function δ.")


# --- formal tuple ----------------------------------------------------


def _render_formal_tuple_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = d.DFA_EVEN_ONES

    st.markdown("#### D = (Q, Σ, δ, q0, F)")
    fig = dfa_graph.render_figure(dfa, show_formal_labels=False)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")

    st.markdown(f"- **Q** (finite set of states) → the states in the graph: `{{{', '.join(dfa.states)}}}`")
    st.caption("Each name in Q is a compact summary of relevant history (as in Arc 2) - never a record of the specific input read so far.")
    st.markdown(f"- **Σ** (input alphabet) → the symbols on the edges: `{{{', '.join(dfa.alphabet)}}}`")
    st.markdown("- **δ** (transition function) → the transition table you've already filled in")
    st.markdown(f"- **q0** (start state) → the start arrow → `{dfa.start}`")
    st.markdown(f"- **F** (accepting states) → the double-ring states → `{{{', '.join(sorted(dfa.accept))}}}`")

    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Mapped every part of the formal tuple onto a real machine.")


# --- F is a set --------------------------------------------------------


def _render_f_is_a_set(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### F Is a Set")
    st.markdown("F can contain zero states, one state, several states, or even all states.")

    examples = [
        ("Zero accepting states", set(), "This machine accepts nothing at all - F = ∅."),
        ("One accepting state", {"EVEN"}, "Exactly what the even-1s DFA uses."),
        ("Multiple accepting states", {"ZERO", "ONE"}, "Both count as membership - e.g. 'at most one a'."),
        ("All states accepting", {"ZERO", "ONE", "TWO", "MORE_THAN_TWO"}, "Every string over this alphabet would be accepted."),
    ]
    for title, accept_set, note in examples:
        with st.container(border=True):
            st.markdown(f"**{title}:** F = {{{', '.join(sorted(accept_set)) or '∅'}}}")
            st.caption(note)

    choice = st.radio("F is:", ["Always exactly one state", "A set - it can hold any number of states, including none"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "A set" in choice:
            st.success("Correct.")
        else:
            st.warning("F is a set, not a single required state.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed F is a set, not a fixed single state.")


# --- Start state + epsilon ------------------------------------------------


def _render_start_state_epsilon(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = d.DFA_EVEN_ONES

    st.markdown("#### q0 and ε")
    st.markdown("Before consuming input, the machine is at **q0**.")
    st.markdown("ε consumes no symbols, so running the machine on ε leaves it at q0.")
    st.code(f"q0 = {dfa.start}", language=None)
    st.markdown(f"For this language, q0 corresponds to {dfa.start}, and {dfa.start} is accepting - "
                f"exactly matching Arc 1's fact that 0 is even.")

    choice = st.radio("Running a DFA on ε:", ["Is undefined - epsilon has no state", "Leaves the machine at q0, accepting iff q0 is accepting"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "Leaves" in choice:
            st.success("Correct - and connects directly back to Arc 1 and Arc 2.")
        else:
            st.warning("ε is a real, valid input - it simply consumes nothing, leaving the machine at q0.")

    if is_complete(instance_id):
        st.caption("✓ Connected q0 and ε across Arc 1, 2, and 3.")


# --- Formal assembly -------------------------------------------------


def _render_formal_assembly(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = d.DFA_EVEN_ONES

    st.markdown("#### 🧩 Assemble the Tuple")
    st.markdown("Given these pieces, assemble D = (Q, Σ, δ, q0, F):")
    st.code(
        f"Q = {{{', '.join(dfa.states)}}}\n"
        f"Σ = {{{', '.join(dfa.alphabet)}}}\n"
        f"δ = (the transition table)\n"
        f"q0 = {dfa.start}\n"
        f"F = {{{', '.join(sorted(dfa.accept))}}}",
        language=None,
    )
    confirm = st.checkbox("I can write D = (Q, Σ, δ, q0, F) using these exact pieces.", key=f"{instance_id}_confirm1")

    st.markdown("**Now reverse it.** Given the tuple, identify each component:")
    tuple_str = f"D = ({{{', '.join(dfa.states)}}}, {{{', '.join(dfa.alphabet)}}}, δ, {dfa.start}, {{{', '.join(sorted(dfa.accept))}}})"
    st.code(tuple_str, language=None)
    q_answer = st.selectbox("Which part is Q?", ["the first set", "the second set", "q0", "F"], key=f"{instance_id}_q")
    if st.button("Check", key=f"{instance_id}_check_btn") and confirm:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if q_answer == "the first set":
            st.success("Correct - Q is always the first component.")
        else:
            st.warning("Q is the first component of the tuple - the set of states.")

    if is_complete(instance_id):
        st.caption("✓ Assembled and decomposed the formal 5-tuple.")


# --- Final-state acceptance semantics -----------------------------------


def _render_final_state_emphasis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = d.DFA_EVEN_ONES

    st.markdown("#### 🎯 Only the Final State Matters")
    st.markdown(
        "The machine starts at EVEN - an accepting state. Does that mean any string starting "
        "this way is automatically accepted?"
    )
    w = "1"
    trace = d.run_trace(dfa, w)
    st.markdown(f"Run `{w}`:")
    for t in trace:
        if t["symbol"] is None:
            st.markdown(f"start → **{t['next_state']}** (accepting)")
        else:
            st.markdown(f"read `{t['symbol']}` → **{t['next_state']}** ({'accepting' if t['next_state'] in dfa.accept else 'not accepting'})")

    choice = st.radio(f"Does the machine accept '{w}'?", ["Yes - it visited an accepting state (EVEN) at the start", "No - it ends in ODD, which is not accepting"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Reveal", key=f"{instance_id}_reveal") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct - acceptance is based on the state reached AFTER ALL input is consumed, never an intermediate visit.")
        else:
            st.warning("Visiting an accepting state mid-execution means nothing by itself - only the FINAL state, after all input, decides acceptance.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed acceptance depends only on the final state.")


# --- Recognized language L(D) ----------------------------------------


def _render_recognized_language(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = d.DFA_EVEN_ONES

    st.markdown("#### 📚 The Language Recognized by a DFA")
    st.code("L(D) = { w ∈ Σ* | D accepts w }", language=None)
    st.markdown("In plain language: L(D) is the set of every string that D actually accepts.")

    st.markdown("**Three different things:**")
    st.markdown(
        "- **Target language** — the language we wanted to check membership for (even number of 1s)\n"
        "- **D** — the actual machine we built\n"
        "- **L(D)** — the language D actually recognizes, based on its real behavior"
    )
    st.caption("For a correctly-built machine, the target language and L(D) are the same set - but they are conceptually different things, and a wrongly-built machine can recognize the wrong language.")

    choice = st.radio("If a DFA has a bug, its target language and L(D):", [
        "Are still guaranteed to be the same set",
        "Can differ - L(D) reflects what the machine actually does, bugs included",
    ], key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_check_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "Can differ" in choice:
            st.success("Correct - this is exactly why testing and debugging matter.")
        else:
            st.warning("A buggy machine's L(D) can be a completely different language from the one it was meant to recognize.")

    if is_complete(instance_id):
        st.caption("✓ Distinguished target language, DFA, and L(D).")
