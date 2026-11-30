"""Arc 6, Mission 6.4 ("Remove What We Don't Need") - DFA minimization,
dispatched by `config["mode"]`.

Operates purely on `toc_dfa_model.DFA` and `toc_dfa_minimization`'s real
table-filling algorithm - never a second DFA representation. Deliberately
avoids Myhill-Nerode terminology throughout (see toc_dfa_minimization.py's
own docstring): "distinguishable" is taught and used operationally.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import dfa_graph
from components.theory_of_computation.toc_dfa_minimization import (
    reachable_states, unreachable_states, build_reachable_dfa,
    table_filling, build_minimized_dfa, partition_refinement, minimize,
)

_NAMESPACE = "minimization_lab"

# A deliberately redundant DFA for "ends in 1" with an unreachable state
# AND two behaviorally-equivalent reachable states - built fresh for Arc 6
# (not reused from Arc 3/5) so the redundancy is genuinely there to remove,
# not a machine the learner already trusts as minimal.
_REDUNDANT_DFA = dm.DFA(
    states=["A", "B", "C", "D", "UNREACHABLE"],
    alphabet=["0", "1"],
    transitions={
        ("A", "0"): "B", ("A", "1"): "C",
        ("B", "0"): "B", ("B", "1"): "D",
        ("C", "0"): "B", ("C", "1"): "D",
        ("D", "0"): "B", ("D", "1"): "D",
        ("UNREACHABLE", "0"): "UNREACHABLE", ("UNREACHABLE", "1"): "D",
    },
    start="A", accept={"C", "D"},
    meanings={
        "A": "Start - no symbols read yet.",
        "B": "Most recent symbol was 0 (reached from A).",
        "C": "Most recent symbol was 1, reached directly from A.",
        "D": "Most recent symbol was 1, reached from B/C/D.",
        "UNREACHABLE": "Cannot be reached from A at all.",
    },
)


def _dfa(config: dict[str, Any]) -> dm.DFA:
    ref = config.get("dfa_ref")
    if ref:
        return dm.ALL_REFERENCE_DFAS[ref]
    return _REDUNDANT_DFA


# Deliberately NOT f"{_NAMESPACE}_instances" - that exact format is
# components.interaction_tracking's own key, and this module also passes
# _NAMESPACE to mark_interacted() below. Reusing that format causes
# mark_interacted's bool write to silently clobber this component's own
# state dict for the same instance_id (see specimen_tray.py's own note).
_STATE_KEY = f"{_NAMESPACE}_local_state"


def _state(instance_id: str) -> dict[str, Any]:
    store = st.session_state.setdefault(_STATE_KEY, {})
    return store.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "redundant_dfa")
    dispatch = {
        "redundant_dfa": _render_redundant_dfa,
        "reachability_first": _render_reachability_first,
        "remove_unreachable": _render_remove_unreachable,
        "compare_future_behavior": _render_compare_future_behavior,
        "immediate_distinction": _render_immediate_distinction,
        "pair_table": _render_pair_table,
        "initial_marking": _render_initial_marking,
        "propagate": _render_propagate,
        "one_witness_enough": _render_one_witness_enough,
        "merge": _render_merge,
        "verify_reduced": _render_verify_reduced,
        "partition_refinement": _render_partition_refinement,
        "defend_minimal": _render_defend_minimal,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown minimization_lab mode: '{mode}'")
        return
    renderer(config)


# --- 6.4.1 Redundant DFA -----------------------------------------------------


def _render_redundant_dfa(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "redundant")
    dfa = _dfa(config)
    st.markdown(f"This DFA for 'ends in 1' has **{len(dfa.states)} states** - more than it needs.")
    st.plotly_chart(dfa_graph.render_figure(dfa, current_state=dfa.start), use_container_width=True, key=f"{instance_id}_g")
    suffix = st.text_input("Try a suffix from both state B and state C - do they ever disagree?", value="1",
                            key=f"{instance_id}_suffix")
    if st.button("Compare B and C on this suffix", key=f"{instance_id}_check") and "B" in dfa.states and "C" in dfa.states:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        from_b = dm.accepts(dm.DFA(states=dfa.states, alphabet=dfa.alphabet, transitions=dfa.transitions,
                                    start="B", accept=dfa.accept, meanings=dfa.meanings), suffix)
        from_c = dm.accepts(dm.DFA(states=dfa.states, alphabet=dfa.alphabet, transitions=dfa.transitions,
                                    start="C", accept=dfa.accept, meanings=dfa.meanings), suffix)
        st.markdown(f"From B on `{suffix}`: **{'accept' if from_b else 'reject'}**  ·  "
                    f"From C on `{suffix}`: **{'accept' if from_c else 'reject'}**")
        if from_b == from_c:
            st.info("They agree here - keep exploring whether ANY suffix ever separates them.")
    if is_complete(instance_id):
        st.caption("✓ Explored a redundant DFA's states by their future behavior.")


# --- 6.4.2 / 6.4.3 Reachability -----------------------------------------------


def _render_reachability_first(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reachfirst")
    dfa = _dfa(config)
    reach = set(reachable_states(dfa))
    guess = st.multiselect("Which states can NEVER be reached from the start state?", dfa.states, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual_unreachable = set(unreachable_states(dfa))
        if set(guess) == actual_unreachable:
            st.success(f"Correct - unreachable: {sorted(actual_unreachable) or 'none'}.")
        else:
            st.warning(f"Unreachable states are: {sorted(actual_unreachable) or 'none'}.")
        st.caption("Unreachable states cannot affect the language accepted from the start state - they can be removed safely.")
    if is_complete(instance_id):
        st.success("✓ Identified unreachable states.")


def _render_remove_unreachable(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "remove_unreachable")
    dfa = _dfa(config)
    st.markdown("**Before:**")
    st.plotly_chart(dfa_graph.render_figure(dfa), use_container_width=True, key=f"{instance_id}_before")
    if st.button("Actually rebuild the machine without unreachable states", key=f"{instance_id}_rebuild"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        reachable_dfa = build_reachable_dfa(dfa)
        _state(instance_id)["reachable"] = reachable_dfa
    reachable_dfa = _state(instance_id).get("reachable")
    if reachable_dfa is not None:
        st.markdown(f"**After — {len(reachable_dfa.states)} states (was {len(dfa.states)}):**")
        st.plotly_chart(dfa_graph.render_figure(reachable_dfa), use_container_width=True, key=f"{instance_id}_after")
        for w in ["", "1", "0", "01", "10", "011"]:
            before = dm.accepts(dfa, w)
            after = dm.accepts(reachable_dfa, w)
            if before != after:
                st.error(f"Mismatch on {w!r}!")
        st.caption("Every tested string still gets the same verdict - removing unreachable states changed nothing about the language.")
    if is_complete(instance_id):
        st.success("✓ Actually rebuilt the reachable-only DFA.")


# --- 6.4.4 / 6.4.5 Future behavior / immediate distinction --------------------


def _render_compare_future_behavior(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "future")
    dfa = _dfa(config)
    reachable = build_reachable_dfa(dfa)
    states = reachable.states
    col1, col2 = st.columns(2)
    p = col1.selectbox("State p:", states, key=f"{instance_id}_p")
    q = col2.selectbox("State q:", states, index=min(1, len(states) - 1), key=f"{instance_id}_q")
    continuation = st.text_input("Propose a continuation string that might separate p and q:", value="1",
                                  key=f"{instance_id}_cont")
    if st.button("Test this continuation", key=f"{instance_id}_test") and p != q:
        from_p = dm.accepts(dm.DFA(states=reachable.states, alphabet=reachable.alphabet,
                                    transitions=reachable.transitions, start=p, accept=reachable.accept,
                                    meanings=reachable.meanings), continuation)
        from_q = dm.accepts(dm.DFA(states=reachable.states, alphabet=reachable.alphabet,
                                    transitions=reachable.transitions, start=q, accept=reachable.accept,
                                    meanings=reachable.meanings), continuation)
        if from_p != from_q:
            st.success(f"`{continuation}` DISTINGUISHES {p} and {q}: one accepts, one rejects.")
        else:
            st.info(f"`{continuation}` does not distinguish them here (both {'accept' if from_p else 'reject'}) - try another.")

    st.divider()
    st.markdown("**The simplest possible witness: the EMPTY continuation.**")
    acc = [s for s in reachable.states if s in reachable.accept]
    rej = [s for s in reachable.states if s not in reachable.accept]
    st.markdown(f"Accepting states: `{acc}`  ·  Non-accepting states: `{rej}`")
    guess = st.radio("Are an accepting state and a non-accepting state ALWAYS distinguishable?",
                      ["Yes - the empty continuation ε already tells them apart", "No - you must search for a longer continuation"],
                      index=None, key=f"{instance_id}_immediate_guess")
    if st.button("Check", key=f"{instance_id}_immediate_check") and guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if guess.startswith("Yes"):
            st.success("Correct - reading nothing at all (ε) already separates accept from reject. This is the base case every table-filling round starts from.")
        else:
            st.warning("No search needed: accept vs. reject is already visible with zero additional input - this is the base case.")
    if is_complete(instance_id):
        st.success("✓ Searched for a distinguishing continuation and established the base case.")


def _render_immediate_distinction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "immediate")
    dfa = _dfa(config)
    reachable = build_reachable_dfa(dfa)
    acc = [s for s in reachable.states if s in reachable.accept]
    rej = [s for s in reachable.states if s not in reachable.accept]
    st.markdown(f"Accepting states: `{acc}`  ·  Non-accepting states: `{rej}`")
    guess = st.radio("Are an accepting state and a non-accepting state ALWAYS distinguishable?",
                      ["Yes - the empty continuation ε already tells them apart", "No - you must search for a longer continuation"],
                      index=None, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check") and guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if guess.startswith("Yes"):
            st.success("Correct - reading nothing at all (ε) already separates accept from reject. This is the base case.")
        else:
            st.warning("No search needed: accept vs. reject is already visible with zero additional input.")
    if is_complete(instance_id):
        st.success("✓ Established the base case for distinguishability.")


# --- 6.4.6 / 6.4.7 Pair table + initial marking -------------------------------


def _pairs_and_table(dfa: dm.DFA):
    states = dfa.states
    return [(states[i], states[j]) for i in range(len(states)) for j in range(i + 1, len(states))]


def _render_pair_table(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "pairtable")
    dfa = build_reachable_dfa(_dfa(config))
    pairs = _pairs_and_table(dfa)
    st.markdown(f"**{len(dfa.states)} states → {len(pairs)} pairs to consider:**")
    st.table([{"pair": f"{a}, {b}"} for a, b in pairs])
    if st.button("I see the full pair table", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Built the triangular state-pair table.")


def _render_initial_marking(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "initmark")
    dfa = build_reachable_dfa(_dfa(config))
    pairs = _pairs_and_table(dfa)
    answers = {}
    st.markdown("Mark every pair: distinguishable YET (base case) or unmarked so far?")
    for i, (a, b) in enumerate(pairs):
        answers[i] = st.radio(f"{a}, {b}", ["distinguishable", "unmarked"], index=None,
                               key=f"{instance_id}_q{i}", horizontal=True)
    if st.button("Check initial marking", key=f"{instance_id}_check"):
        if all(v is not None for v in answers.values()):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            correct = 0
            for i, (a, b) in enumerate(pairs):
                should_mark = (a in dfa.accept) != (b in dfa.accept)
                if (answers[i] == "distinguishable") == should_mark:
                    correct += 1
            st.markdown(f"**{correct}/{len(pairs)} correct.**")
        else:
            st.warning("Mark every pair first.")
    if is_complete(instance_id):
        st.success("✓ Applied the initial accept/reject marking.")


# --- 6.4.8 / 6.4.9 Propagation + one witness -----------------------------------


def _render_propagate(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "propagate")
    dfa = build_reachable_dfa(_dfa(config))
    result = table_filling(dfa)
    st.markdown("Watch distinguishability propagate one witness at a time:")
    for ev in result.events:
        if ev.reason == "base_case":
            st.markdown(f"- Round {ev.round}: `{ev.pair}` marked - **base case** (one accepts, one rejects).")
        else:
            st.markdown(f"- Round {ev.round}: `{ev.pair}` marked - on symbol `{ev.witness_symbol}`, "
                        f"lands on already-marked pair `{ev.destination_pair}`.")
    if st.button("I followed the witness chain", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Traced the full distinguishability propagation.")


def _render_one_witness_enough(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "onewitness")
    st.markdown(
        "To prove two states are distinguishable, **one** continuation that leads to different outcomes is "
        "enough - you do not need to check every possible continuation, and you do not need a general theorem "
        "name for this. One witness settles the question."
    )
    guess = st.radio("How many distinguishing continuations are needed to mark a pair?",
                      ["Exactly one is enough", "You must check all possible continuations"],
                      index=None, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check") and guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if guess.startswith("Exactly"):
            st.success("Correct - existence of ONE distinguishing continuation is sufficient.")
        else:
            st.warning("Just one distinguishing continuation is enough to mark the pair.")
    if is_complete(instance_id):
        st.success("✓ Understood why one witness suffices.")


# --- 6.4.10 Merge ---------------------------------------------------------------


def _render_merge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "merge")
    dfa = build_reachable_dfa(_dfa(config))
    result = table_filling(dfa)
    st.markdown(f"Equivalence classes (unmarked = same future behavior): {result.equivalence_classes}")
    if st.button("Merge and build the minimized DFA", key=f"{instance_id}_build"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        minimized = build_minimized_dfa(dfa, result)
        _state(instance_id)["minimized"] = minimized
    minimized = _state(instance_id).get("minimized")
    if minimized is not None:
        st.plotly_chart(dfa_graph.render_figure(minimized, current_state=minimized.start),
                         use_container_width=True, key=f"{instance_id}_g")
        st.markdown(f"**{len(minimized.states)} states** (was {len(dfa.states)}).")
    if is_complete(instance_id):
        st.success("✓ Merged equivalent states into the minimized DFA.")


# --- 6.4.11 Verify the Reduced DFA ------------------------------------------------


def _render_verify_reduced(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "verifyreduced")
    dfa = _dfa(config)
    reachable_dfa, unreachable, tf_result, minimized = minimize(dfa)
    if st.button("Compare reachable DFA and minimized DFA on specimens", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        rows = []
        for w in ["", "0", "1", "00", "01", "10", "11", "010", "101"]:
            a = dm.accepts(reachable_dfa, w)
            b = dm.accepts(minimized, w)
            rows.append({"input": w or "ε", "reachable DFA": "accept" if a else "reject",
                         "minimized DFA": "accept" if b else "reject", "agree?": "✓" if a == b else "✗ MISMATCH"})
        st.table(rows)
        st.markdown(f"**{len(reachable_dfa.states)} states → {len(minimized.states)} states**, same verdicts on every tested specimen.")
        st.caption("This is bounded verification, not a formal proof for every possible string.")
    if is_complete(instance_id):
        st.success("✓ Verified the minimized DFA behaviorally matches the original.")


# --- 6.4.12 Partition Refinement Alternate View -----------------------------------


def _render_partition_refinement(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "partition")
    dfa = build_reachable_dfa(_dfa(config))
    st.markdown("**Alternate view: partition refinement.** Start with {accepting} / {non-accepting}, then split "
                "any group whose members lead to different groups on some symbol.")
    if st.button("Run partition refinement", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        partition = partition_refinement(dfa)
        tf_result = table_filling(dfa)
        pr_sets = sorted([frozenset(g) for g in partition], key=lambda s: sorted(s))
        tf_sets = sorted([frozenset(g) for g in tf_result.equivalence_classes], key=lambda s: sorted(s))
        st.markdown(f"Partition refinement groups: {partition}")
        st.markdown(f"Table-filling equivalence classes: {tf_result.equivalence_classes}")
        if pr_sets == tf_sets:
            st.success("Both algorithms agree on exactly the same equivalence classes.")
        else:
            st.error("The two algorithms disagree - this would indicate a real bug.")
    if is_complete(instance_id):
        st.success("✓ Cross-validated table-filling against partition refinement.")


# --- 6.4.13 Defend the Minimal Machine ------------------------------------------


def _render_defend_minimal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "defend")
    dfa = config.get("dfa_ref") and dm.ALL_REFERENCE_DFAS[config["dfa_ref"]] or _REDUNDANT_DFA
    st.markdown("**Unfamiliar DFA - defend the minimal machine end to end.**")
    st.plotly_chart(dfa_graph.render_figure(dfa), use_container_width=True, key=f"{instance_id}_g")
    reachable_dfa, unreachable, tf_result, minimized = minimize(dfa)

    unreachable_guess = st.multiselect("Which states are unreachable?", dfa.states, key=f"{instance_id}_unreach")
    remaining_pair = None
    states = reachable_dfa.states
    if len(states) >= 2:
        remaining_pair = (states[0], states[1])
    explanation = st.text_area(
        f"Explain why states {remaining_pair} cannot be merged (or explain why they CAN, if they're equivalent):"
        if remaining_pair else "Explain your minimization result:",
        key=f"{instance_id}_explain",
    )
    if st.button("Submit defense", key=f"{instance_id}_submit"):
        if set(unreachable_guess) == set(unreachable) and explanation.strip():
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct - unreachable: {unreachable or 'none'}. Minimized to {len(minimized.states)} states.")
            st.plotly_chart(dfa_graph.render_figure(minimized), use_container_width=True, key=f"{instance_id}_min")
        else:
            st.warning(f"Reconsider - actual unreachable states: {unreachable or 'none'}. Make sure to also explain your reasoning.")
    if is_complete(instance_id):
        st.success("✓ Defended a complete, independent minimization.")
