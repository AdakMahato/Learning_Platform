"""Arc 6, Mission 6.3 ("Collapse Possibilities into a DFA") - subset
construction, dispatched by `config["mode"]`.

Deliberately built on Arc 4's OWN active-set primitives
(`toc_nfa_model.initial_active_set` / `step_active_set` /
`epsilon_closure_of_set`) so the mission's core claim - "the set of
possible NFA states literally becomes one DFA state" - is demonstrated
with the SAME functions Arc 4 already used to compute that set, not a
freshly re-derived (and possibly subtly different) epsilon engine.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_nfa_model as nm
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import nfa_graph, dfa_graph
from components.theory_of_computation.toc_subset_construction import (
    build_subset_construction, subset_label, EMPTY_SUBSET_LABEL,
)

_NAMESPACE = "subset_board"

_DEFAULT_NFA = nm.NFA_ALTERNATIVE  # reused Arc 4 reference machine, already ε-forking


def _nfa(config: dict[str, Any]) -> nm.NFA:
    ref = config.get("nfa_ref")
    if ref:
        return nm.ALL_REFERENCE_NFAS[ref]
    return _DEFAULT_NFA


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
    mode = config.get("mode", "recall_frontier")
    dispatch = {
        "recall_frontier": _render_recall_frontier,
        "freeze_frontier": _render_freeze_frontier,
        "set_becomes_state": _render_set_becomes_state,
        "start_subset": _render_start_subset,
        "symbol_move": _render_symbol_move,
        "close_again": _render_close_again,
        "build_transition": _render_build_transition,
        "accepting_subset": _render_accepting_subset,
        "discover_subsets": _render_discover_subsets,
        "duplicate_subset": _render_duplicate_subset,
        "empty_subset": _render_empty_subset,
        "complete_construction": _render_complete_construction,
        "verify_debug": _render_verify_debug,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown subset_construction_board mode: '{mode}'")
        return
    renderer(config)


# --- 6.3.1 Recall the Active Frontier --------------------------------------


def _render_recall_frontier(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "recall")
    nfa = _nfa(config)
    test = st.text_input("Run this ε-NFA on a string and watch its active states (recall from Arc 4):",
                          value="ab", key=f"{instance_id}_test")
    trace = nm.run_trace(nfa, test)
    step_idx = st.slider("Trace position", 0, len(trace) - 1, len(trace) - 1, key=f"{instance_id}_pos")
    active = trace[step_idx]["active_after_closure"]
    st.plotly_chart(nfa_graph.render_figure(nfa, active_states=active), use_container_width=True, key=f"{instance_id}_g")
    st.markdown(f"Active states at position {step_idx}: `{sorted(active)}`")
    if st.button("I recall: this is a SET of possible current states", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Recalled the NFA active-state set from Arc 4.")


# --- 6.3.2 Freeze the Frontier ---------------------------------------------


def _render_freeze_frontier(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "freeze")
    nfa = _nfa(config)
    test = st.text_input("Run to a point and freeze the frontier:", value="a", key=f"{instance_id}_test")
    trace = nm.run_trace(nfa, test)
    active = trace[-1]["active_after_closure"]
    label = subset_label(frozenset(active), nfa.states)
    st.plotly_chart(nfa_graph.render_figure(nfa, active_states=active), use_container_width=True, key=f"{instance_id}_g")
    st.markdown(f"Frozen frontier after `{test}`: **{label}**")
    st.caption("This set fully captures every currently-possible NFA configuration - nothing about the past is needed beyond it.")
    st.divider()
    st.markdown(f"Now watch that frozen set `{label}` become **one single DFA node**:")
    single_dfa = dm.DFA(states=[label], alphabet=list(nfa.alphabet), transitions={}, start=label,
                         accept={label} if active & nfa.accept else set(), meanings={label: f"NFA states {label}"})
    st.plotly_chart(dfa_graph.render_figure(single_dfa, current_state=label),
                     use_container_width=True, key=f"{instance_id}_g2")
    st.info("This is the core move of subset construction: a SET of NFA possibilities is encoded as ONE deterministic state.")
    if st.button("I see it: frozen set → one DFA state", key=f"{instance_id}_freeze"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Froze the active frontier and saw it become one DFA state.")


# --- 6.3.3 Set Becomes a DFA State ------------------------------------------


def _render_set_becomes_state(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "becomes_state")
    nfa = _nfa(config)
    subset = frozenset(nm.initial_active_set(nfa))
    label = subset_label(subset, nfa.states)
    st.markdown(f"The NFA's frontier `{label}` becomes **one single DFA node**, drawn below:")
    single_dfa = dm.DFA(states=[label], alphabet=list(nfa.alphabet), transitions={}, start=label,
                         accept={label} if subset & nfa.accept else set(), meanings={label: f"NFA states {label}"})
    st.plotly_chart(dfa_graph.render_figure(single_dfa, current_state=label),
                     use_container_width=True, key=f"{instance_id}_g")
    st.info("This is the core move of subset construction: a SET of NFA possibilities is encoded as ONE deterministic state.")
    if st.button("I see it", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Saw a subset become one DFA state.")


# --- 6.3.4 Start Subset -----------------------------------------------------


def _render_start_subset(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "start_subset")
    nfa = _nfa(config)
    guess = st.text_input(
        f"Compute ε-closure({{{nfa.start}}}) yourself (comma-separated state names):", key=f"{instance_id}_guess",
    )
    if st.button("Check", key=f"{instance_id}_check") and guess.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = nm.epsilon_closure(nfa, nfa.start)
        guessed = {g.strip() for g in guess.split(",")}
        if guessed == actual:
            st.success(f"Correct - ε-closure({{{nfa.start}}}) = {sorted(actual)}. This becomes the DFA's start state.")
        else:
            st.warning(f"Not quite - ε-closure({{{nfa.start}}}) = {sorted(actual)}.")
    if is_complete(instance_id):
        st.caption("✓ Computed the start subset.")


# --- 6.3.5 Symbol Move -------------------------------------------------------


def _render_symbol_move(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "move")
    nfa = _nfa(config)
    start_subset = frozenset(nm.initial_active_set(nfa))
    symbol = st.selectbox("Choose a symbol:", nfa.alphabet, key=f"{instance_id}_sym")
    guess = st.text_input(f"move({subset_label(start_subset, nfa.states)}, {symbol}) = ? (comma-separated states, before closure)",
                           key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = nm.step_active_set(nfa, start_subset, symbol)
        guessed = {g.strip() for g in guess.split(",") if g.strip()} if guess.strip() else set()
        if guessed == actual:
            st.success(f"Correct - move = {sorted(actual) or '(empty)'}  (this is BEFORE epsilon-closure).")
        else:
            st.warning(f"move({subset_label(start_subset, nfa.states)}, {symbol}) = {sorted(actual) or '(empty)'} (before closure).")
    if is_complete(instance_id):
        st.caption("✓ Computed one symbol move.")


# --- 6.3.6 Close Again -------------------------------------------------------


def _render_close_again(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "close")
    nfa = _nfa(config)
    start_subset = frozenset(nm.initial_active_set(nfa))
    symbol = st.selectbox("Symbol:", nfa.alphabet, key=f"{instance_id}_sym")
    moved = nm.step_active_set(nfa, start_subset, symbol)
    st.markdown(f"move(S, {symbol}) = `{sorted(moved) or '(empty)'}` (before closure)")
    guess = st.text_input("Now apply ε-closure to THAT result:", key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        actual = nm.epsilon_closure_of_set(nfa, moved) if moved else set()
        guessed = {g.strip() for g in guess.split(",") if g.strip()} if guess.strip() else set()
        if guessed == actual:
            st.success(f"Correct - ε-closure(move(S,{symbol})) = {sorted(actual) or '(empty)'}.")
        else:
            st.warning(f"ε-closure(move(S,{symbol})) = {sorted(actual) or '(empty)'}. Closure must be recomputed AFTER every symbol consumed.")
    if is_complete(instance_id):
        st.caption("✓ Recomputed ε-closure after consuming a symbol.")


# --- 6.3.7 Build One DFA Transition -----------------------------------------


def _render_build_transition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "transition")
    nfa = _nfa(config)
    start_subset = frozenset(nm.initial_active_set(nfa))
    src_label = subset_label(start_subset, nfa.states)
    symbol = st.selectbox("Symbol:", nfa.alphabet, key=f"{instance_id}_sym")
    moved = nm.step_active_set(nfa, start_subset, symbol)
    closed = frozenset(nm.epsilon_closure_of_set(nfa, moved)) if moved else frozenset()
    dest_label = subset_label(closed, nfa.states)
    if st.button(f"Build transition {src_label} --{symbol}--> ?", key=f"{instance_id}_build"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        mini_dfa = dm.DFA(states=[src_label, dest_label] if dest_label != src_label else [src_label],
                           alphabet=[symbol], transitions={(src_label, symbol): dest_label},
                           start=src_label, accept=set(), meanings={})
        st.plotly_chart(dfa_graph.render_figure(mini_dfa, current_edge=(src_label, dest_label)),
                         use_container_width=True, key=f"{instance_id}_g")
        st.markdown(f"**{src_label} --{symbol}--> {dest_label}**, where {dest_label} = ε-closure(move({src_label},{symbol}))")
    if is_complete(instance_id):
        st.success("✓ Built one real DFA transition from a subset move + closure.")


# --- 6.3.8 Accepting Subset --------------------------------------------------


def _render_accepting_subset(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "accepting")
    nfa = _nfa(config)
    subset = frozenset(nm.initial_active_set(nfa))
    label = subset_label(subset, nfa.states)
    st.markdown(f"Subset {label} contains NFA states: `{sorted(subset)}`")
    st.markdown(f"NFA accepting states: `{sorted(nfa.accept)}`")
    guess = st.radio("Is this subset an accepting DFA state?",
                      ["Yes - it contains at least one NFA accepting state",
                       "No - not every member state is accepting"],
                      index=None, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check") and guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        is_accepting = bool(subset & nfa.accept)
        correct = guess.startswith("Yes") if is_accepting else guess.startswith("No")
        if correct:
            st.success(f"Correct - this subset is {'' if is_accepting else 'NOT '}accepting.")
        else:
            st.warning("A subset is accepting iff AT LEAST ONE member is an NFA accepting state - not all of them.")
    if is_complete(instance_id):
        st.success("✓ Correctly judged an accepting subset.")


# --- 6.3.9 Discovering New Subsets ------------------------------------------


def _render_discover_subsets(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "discover")
    nfa = _nfa(config)
    result = build_subset_construction(nfa)
    st.markdown(f"Only **reachable** subsets become DFA states - discovered here in worklist order:")
    for i, lbl in enumerate(result.dfa.states):
        st.markdown(f"{i + 1}. `{lbl}`")
    st.caption(f"Total reachable subsets: {len(result.dfa.states)} (out of up to 2^{len(nfa.states)} theoretically possible).")
    if st.button("I see: only reachable subsets appear", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Confirmed only reachable subsets become DFA states.")


# --- 6.3.10 Duplicate Subset Discovery ---------------------------------------


def _render_duplicate_subset(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "duplicate")
    nfa = _nfa(config)
    result = build_subset_construction(nfa)
    repeats = [s for s in result.steps if not s.is_new_subset]
    st.markdown("Some transitions land on a subset that was ALREADY discovered by an earlier path:")
    for s in repeats[:4]:
        st.markdown(f"- From `{s.source_label}` on `{s.symbol}` → `{s.destination_label}` (already known)")
    guess = st.radio("When two different paths reach the same subset, how many DFA states does that create?",
                      ["Two separate DFA states", "One shared DFA state - same subset = same state"],
                      index=None, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check") and guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if guess.startswith("One"):
            st.success("Correct - a subset's IDENTITY is the set itself, not the path used to reach it.")
        else:
            st.warning("Same subset always means the same DFA state, regardless of how many paths reach it.")
    if is_complete(instance_id):
        st.success("✓ Recognized duplicate subset discovery.")


# --- 6.3.11 Empty Subset ------------------------------------------------------


def _render_empty_subset(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "empty_subset")
    nfa = _nfa(config)
    result = build_subset_construction(nfa)
    st.markdown(
        f"**{EMPTY_SUBSET_LABEL}** here means: a SET containing NO NFA states - every branch has died. "
        "This is a different idea from Arc 1's ∅ (the empty LANGUAGE) - here it is one particular subset, "
        "reachable like any other."
    )
    has_dead = result.dead_state_label is not None
    if has_dead:
        st.markdown(f"This machine reaches a dead subset: `{result.dead_state_label}`.")
        st.plotly_chart(dfa_graph.render_figure(result.dfa, current_state=result.dead_state_label),
                         use_container_width=True, key=f"{instance_id}_g")
    else:
        st.info("This particular machine never reaches the empty subset (every branch stays alive on every input).")
    if st.checkbox("I understand: ∅-the-subset ≠ ∅-the-language, even though both use the same symbol.",
                    key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Distinguished the empty subset from the empty language.")


# --- 6.3.12 Complete Subset Construction -------------------------------------


def _render_complete_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "complete")
    nfa = _nfa(config)
    st.markdown("**Source ε-NFA:**")
    st.plotly_chart(nfa_graph.render_figure(nfa), use_container_width=True, key=f"{instance_id}_nfa")
    if st.button("Run subset construction", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        result = build_subset_construction(nfa)
        _state(instance_id)["result"] = result
    result = _state(instance_id).get("result")
    if result is not None:
        st.markdown(f"**Resulting DFA** — {len(result.dfa.states)} reachable states:")
        st.plotly_chart(dfa_graph.render_figure(result.dfa, current_state=result.dfa.start),
                         use_container_width=True, key=f"{instance_id}_dfa")
        st.markdown(f"Start: `{result.dfa.start}` · Accepting: `{sorted(result.dfa.accept)}` "
                    f"· Dead subset: `{result.dead_state_label or 'none'}`")
    if is_complete(instance_id):
        st.success("✓ Completed subset construction end-to-end.")


# --- 6.3.13 Verify and Debug ---------------------------------------------------


def _render_verify_debug(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "verify")
    nfa = _nfa(config)
    result = build_subset_construction(nfa)
    specimens = ["", "a", "b", "ab", "ba", "aab", "bba", "abba"]
    if st.button("Run both machines on the specimen set", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        rows = []
        for w in specimens:
            nfa_acc = nm.accepts(nfa, w)
            dfa_acc = dm.accepts(result.dfa, w)
            rows.append({"input": w or "ε", "ε-NFA": "accept" if nfa_acc else "reject",
                         "DFA": "accept" if dfa_acc else "reject",
                         "agree?": "✓" if nfa_acc == dfa_acc else "✗ MISMATCH"})
        st.table(rows)
    if is_complete(instance_id):
        st.success("✓ Verified the subset-constructed DFA against the original ε-NFA.")

    st.markdown("##### Does nondeterminism mean the NFA runs FASTER?")
    w2 = st.selectbox("Pick a real specimen to compare real per-step work on:", specimens, index=5, key=f"{instance_id}_speed_w")
    guess = st.radio("Which machine does LESS real per-step work processing this string?",
                      ["The ε-NFA - existential acceptance means less work.",
                       "The DFA - it always tracks exactly one state per step.",
                       "Neither - the NFA must track a whole SET of possible states per step, "
                       "while the DFA tracks exactly one; the DFA is never doing more raw work per step."],
                      key=f"{instance_id}_speed_guess", index=None)
    if st.button("Compare real per-step state counts", key=f"{instance_id}_speed_run") and guess is not None:
        trace = nm.run_trace(nfa, w2)
        nfa_total_states_tracked = sum(len(step["active_after_closure"]) for step in trace)
        dfa_total_states_tracked = len(w2)  # exactly one state per step, by construction
        st.code(f"ε-NFA: {nfa_total_states_tracked} total (state, step) pairs tracked across {len(trace)-1} steps\n"
                f"DFA:   {dfa_total_states_tracked} total (state, step) pairs tracked ({len(w2)} steps, 1 state each)")
        if guess.startswith("Neither"):
            interaction_tracking.mark_interacted(f"{instance_id}_speed", _NAMESPACE)
            st.success("Correct - nondeterminism is about EXPRESSIVE convenience (existential acceptance over "
                       "multiple possible paths), never a runtime speed guarantee. The subset-construction DFA "
                       "never tracks more real state per step than the NFA does.")
        else:
            st.warning("Reconsider - compare the two real counts above.")
    if interaction_tracking.is_interacted(f"{instance_id}_speed", _NAMESPACE):
        st.caption("✓ Confirmed nondeterminism is not a runtime-speed guarantee, using real per-step state counts.")
