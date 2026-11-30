"""TOC-3.2: completeness and dead-state reasoning (Arc 3 spec S13).

Modes via config["mode"]:
    "missing_transition_investigation" - watch a real, deliberately
                                         incomplete machine hit an
                                         undefined situation.
    "coverage_matrix"                  - the state x symbol matrix makes
                                         the missing cell visually obvious.
    "ends_in_b_example"                - "rejecting" vs "dead": LAST_A can
                                         still recover.
    "at_most_two_example"              - a genuine dead state: MORE_THAN_TWO
                                         can never recover.
    "dead_state_question"              - explicit Q&A: is a dead state
                                         mandatory? (no)
    "repair_activity"                  - detect, decide, repair, retest a
                                         real missing transition.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import dfa_graph, toc_dfa_model as d, toc_tokens

_NAMESPACE = "toc_dfa_completeness"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "missing_transition_investigation": _render_missing_investigation,
        "coverage_matrix": _render_coverage_matrix,
        "ends_in_b_example": _render_ends_in_b,
        "at_most_two_example": _render_at_most_two,
        "dead_state_question": _render_dead_state_question,
        "repair_activity": _render_repair_activity,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown dfa_completeness mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _broken_ends_in_b() -> d.DFA:
    """DFA_ENDS_IN_B with LAST_A+b deliberately removed - the shared
    "incomplete machine" used by several stages in this mission."""
    broken = replace(d.DFA_ENDS_IN_B, transitions=dict(d.DFA_ENDS_IN_B.transitions))
    del broken.transitions[("LAST_A", "b")]
    return broken


# --- Missing transition investigation --------------------------------


def _investigation_state(instance_id: str) -> dict[str, Any]:
    # Persisted, not re-derived from a button's own transient return value -
    # a nested radio's own selection triggers a rerun, which would
    # otherwise make the button "unclick" and the whole block vanish
    # before the learner could see their answer take effect.
    return st.session_state.setdefault(f"{_NAMESPACE}_investigation_instances", {}).setdefault(instance_id, {"ran_input": None})


def _render_missing_investigation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    broken = _broken_ends_in_b()
    state = _investigation_state(instance_id)

    st.markdown("#### 🕳️ What Happens When We Forgot a Case?")
    st.markdown("Target language: strings over {a,b} ending in b.")
    st.caption("This machine is missing one transition on purpose.")

    test_input = st.selectbox("Choose an input to run:", ["ab", "aab", "ba", "b"], key=f"{instance_id}_input")
    if st.button("Run it", key=f"{instance_id}_run"):
        state["ran_input"] = test_input
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if state["ran_input"] is not None:
        trace = d.run_trace(broken, state["ran_input"])
        for t in trace[1:]:
            state_desc = t["next_state"] if t["defined"] else "**UNDEFINED**"
            st.markdown(f"read `{t['symbol']}`: {t['prev_state']} → {state_desc}")
        if not trace[-1]["defined"]:
            st.error(
                f"The machine reached state '{trace[-1]['prev_state']}' and read '{trace[-1]['symbol']}', "
                f"but no destination was ever defined for that case."
            )
            st.markdown("**Can this still be a complete deterministic checker?**")
            choice = st.radio("Your answer:", ["Yes, undefined just means reject", "No, a DFA needs a destination for every case"],
                               key=f"{instance_id}_q", index=None)
            if choice and "No" in choice:
                st.success("Right - undefined is not the same as reject. It simply has no answer at all.")
        else:
            st.info("This particular input didn't hit the missing case - try 'ab'.")

    if is_complete(instance_id):
        st.caption("✓ Watched an incomplete machine hit an undefined situation.")


# --- Coverage matrix -----------------------------------------------------


def _render_coverage_matrix(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    broken = _broken_ends_in_b()

    st.markdown("#### 📋 Transition Coverage Matrix")
    matrix = broken.coverage_matrix()
    header = st.columns([2] + [1] * len(broken.alphabet))
    header[0].markdown("**state**")
    for i, a in enumerate(broken.alphabet):
        header[i + 1].markdown(f"**{a}**")
    for s in broken.states:
        row = st.columns([2] + [1] * len(broken.alphabet))
        row[0].markdown(s)
        for i, a in enumerate(broken.alphabet):
            row[i + 1].markdown("✓" if matrix[s][a] else "✗ MISSING")

    st.info(
        "For every state and every input symbol, exactly one destination must exist. "
        "The ✗ above is not a valid final answer for a DFA."
    )
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Located the missing cell using the coverage matrix.")


# --- Ends-in-b: rejecting vs dead ------------------------------------


def _render_ends_in_b(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = d.DFA_ENDS_IN_B

    st.markdown("#### 🔓 Rejecting, But Not Dead")
    fig = dfa_graph.render_figure(dfa, current_state="LAST_A")
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")
    st.markdown("After reading `a`, the machine is in **LAST_A** - currently rejecting (it doesn't end in b yet).")

    cont = st.selectbox("Can it still become accepting? Pick a continuation to test:", ["b", "a", "ab"], key=f"{instance_id}_cont")
    if st.button("Test", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        full = "a" + cont
        verdict = "ACCEPT" if d.accepts(dfa, full) else "REJECT"
        st.markdown(f"`{full}` → **{verdict}**")
        if verdict == "ACCEPT":
            st.success("Recovered - currently rejecting is not the same as permanently dead.")

    if is_complete(instance_id):
        st.caption("✓ Confirmed a currently-rejecting state can still recover.")


# --- At most two a's: a genuine dead state --------------------------


def _render_at_most_two(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    dfa = d.ALL_REFERENCE_DFAS["at_most_two_a"]

    st.markdown("#### 💀 A Genuine Dead State")
    st.markdown("Target language: strings containing **at most two** a's.")
    fig = dfa_graph.render_figure(dfa, current_state="MORE_THAN_TWO")
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")

    cont = st.selectbox("Once in MORE_THAN_TWO, can any continuation make it accepting again?", ["a", "b", "aabb"], key=f"{instance_id}_cont")
    if st.button("Test", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        full = "aaa" + cont
        verdict = "ACCEPT" if d.accepts(dfa, full) else "REJECT"
        st.markdown(f"`{full}` → **{verdict}**")
        st.error("No future input can bring this history back into the target language - this is a genuine dead state.")

    st.caption(
        "Contrast: ends-in-b's LAST_A was currently rejecting but recoverable. "
        "MORE_THAN_TWO here is permanently unable to satisfy the language."
    )

    if is_complete(instance_id):
        st.caption("✓ Identified a genuine, irrecoverable dead state.")


# --- Dead state Q&A -----------------------------------------------------


def _render_dead_state_question(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")

    st.markdown("#### ❓ Does Every DFA Need a Dead State?")
    choice = st.radio("Your answer:", ["Yes, every DFA must include a dedicated dead state",
                                        "No - completeness is required, a dedicated dead state is not"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Reveal", key=f"{instance_id}_reveal") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("No"):
            st.success("Correct.")
        else:
            st.warning("Not quite.")
        st.info(
            "What is required: complete deterministic transitions. A dedicated dead state is only "
            "useful when some histories have permanently lost the ability to satisfy the language - "
            "ends-in-b never needed one; exactly/at-most-two-a's did."
        )

    if is_complete(instance_id):
        st.caption("✓ Answered whether dead states are mandatory.")


# --- Repair activity -------------------------------------------------


def _repair_state(instance_id: str) -> dict[str, Any]:
    """Persists the LEARNER'S OWN mutable copy of the broken machine's
    transitions across reruns - _broken_ends_in_b() itself is a pure
    factory (always missing the same cell), so the repair must be stored
    here, not on a freshly-rebuilt object each render."""
    store = st.session_state.setdefault(f"{_NAMESPACE}_repair_instances", {})
    if instance_id not in store:
        store[instance_id] = {"repaired": False, "transitions": dict(_broken_ends_in_b().transitions)}
    return store[instance_id]


def _render_repair_activity(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _repair_state(instance_id)
    broken = replace(d.DFA_ENDS_IN_B, transitions=state["transitions"])

    st.markdown("#### 🛠️ Repair the Checker")
    st.markdown("This machine is missing a transition. Find it, then repair it.")
    matrix = broken.coverage_matrix()
    missing = [(s, a) for s in broken.states for a in broken.alphabet if not matrix[s][a]]
    st.caption(f"Missing cells: {missing}")

    if not state["repaired"]:
        s, a = missing[0]
        st.markdown(f"**What should {s} + {a} lead to?**")
        st.caption(f"{s} means: {broken.meanings.get(s, '')}")
        dest = st.selectbox("Destination:", broken.states, key=f"{instance_id}_dest", index=None, placeholder="choose...")
        if st.button("Repair", key=f"{instance_id}_repair") and dest is not None:
            correct = dest == d.DFA_ENDS_IN_B.transitions[(s, a)]
            if correct:
                broken.transitions[(s, a)] = dest
                st.success(f"Repaired: {s} + {a} → {dest}. The machine is now complete.")
                state["repaired"] = True
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            else:
                st.warning(f"{s} means '{broken.meanings.get(s, '')}' - does {dest} correctly reflect reading '{a}' from there?")
    else:
        st.success("This machine is now complete and deterministic.")
        st.markdown(f"✓ {' · '.join(f'{k[0]}+{k[1]}→{v}' for k, v in sorted(broken.transitions.items()))}")

    if is_complete(instance_id):
        st.caption("✓ Repaired the missing transition.")
