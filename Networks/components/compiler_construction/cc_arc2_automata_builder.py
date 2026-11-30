"""Missions 2.3 "Give the Pattern a Machine" and 2.4 "Make the Reader
Deterministic": the Thompson NFA Builder, NFA Runner/Epsilon Closure
Inspector, and Subset Construction Explorer / DFA Runner (Part 17 visual
systems #5-#8), all backed by cc_arc2_regex_model's real Thompson
construction, epsilon_closure/move, and subset_construction. Also reused
by the Sandbox "Automata Workshop".

Modes via config["mode"] (Mission 2.3):
    "first_tiny_machine", "multiple_paths", "why_or_needs_branching",
    "epsilon_appears", "building_choice", "building_repetition",
    "thompson_workshop", "run_the_nfa", "epsilon_closure_stage",
    "repair_broken_nfa"

Modes (Mission 2.4):
    "many_paths_problem", "state_as_a_set", "first_subset_construction",
    "move_then_closure", "dfa_state_table", "discovering_new_states",
    "accepting_subsets", "dfa_runner", "trap_state", "determinization_repair"

Sandbox mode:
    "automata_workshop"
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc2_regex_model as rx

_NAMESPACE = "cc_arc2_automata_builder"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "first_tiny_machine": _render_first_tiny_machine,
        "multiple_paths": _render_multiple_paths,
        "why_or_needs_branching": _render_why_or_needs_branching,
        "epsilon_appears": _render_epsilon_appears,
        "building_choice": _render_building_choice,
        "building_repetition": _render_building_repetition,
        "thompson_workshop": _render_thompson_workshop,
        "run_the_nfa": _render_run_the_nfa,
        "epsilon_closure_stage": _render_epsilon_closure_stage,
        "repair_broken_nfa": _render_repair_broken_nfa,
        "many_paths_problem": _render_many_paths_problem,
        "state_as_a_set": _render_state_as_a_set,
        "first_subset_construction": _render_first_subset_construction,
        "move_then_closure": _render_move_then_closure,
        "dfa_state_table": _render_dfa_state_table,
        "discovering_new_states": _render_discovering_new_states,
        "accepting_subsets": _render_accepting_subsets,
        "dfa_runner": _render_dfa_runner,
        "trap_state": _render_trap_state,
        "determinization_repair": _render_determinization_repair,
        "automata_workshop": _render_automata_workshop,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc2_automata_builder mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _label(x: Any) -> str:
    if x is rx.EPSILON:
        return "ε"
    if isinstance(x, rx.CharClass):
        return x.describe()
    return str(x)


def _render_states(states: set[int], accept: set[int] | int, start: int) -> None:
    accept_set = accept if isinstance(accept, set) else {accept}
    cols = st.columns(min(len(states), 8) or 1)
    for i, s in enumerate(sorted(states)):
        with cols[i % len(cols)]:
            marker = "★ start " if s == start else ""
            marker += "✓ accept" if s in accept_set else ""
            st.markdown(f"**q{s}**")
            st.caption(marker or "—")


def _render_edges_table(edges: tuple[tuple[int, Any, int], ...]) -> None:
    rows = [f"q{f} --{_label(l)}--> q{t}" for f, l, t in edges]
    st.code("\n".join(rows), language=None)


def _render_nfa(fragment: rx.NFAFragment) -> None:
    st.markdown("**States:**")
    _render_states(rx._states_of(fragment), fragment.accept, fragment.start)
    st.markdown("**Transitions (ε = epsilon, consumes no input):**")
    _render_edges_table(fragment.edges)


# --- 2.3.1: The First Tiny Machine -------------------------------------------


def _render_first_tiny_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔧 The First Tiny Machine")
    st.markdown("Pattern: `ab`")
    frag = rx.build_nfa(rx.parse("ab"))
    _render_nfa(frag)
    if st.button("I see: states, a labeled transition, and an accept state", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Built the first tiny machine.")


# --- 2.3.2: Multiple Paths ----------------------------------------------------


def _render_multiple_paths(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌿 Multiple Paths")
    st.markdown("Pattern: `a|b`")
    frag = rx.build_nfa(rx.parse("a|b"))
    _render_nfa(frag)
    if st.button("I see two branches from the start state", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Observed branching for alternation.")


# --- 2.3.3: Why OR Needs Branching --------------------------------------------


def _render_why_or_needs_branching(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_survive_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🧭 Why OR Needs Branching")
    frag = rx.build_nfa(rx.parse("a|b"))
    for s in ("a", "b", "c"):
        key = f"{instance_id}_{s}"
        choice = st.radio(f"Does a path survive on input `{s}`?", ["Yes", "No"], key=key, index=None)
        if choice is not None:
            state[s] = choice
            actual = rx.run_nfa(frag, s)
            st.success("Correct.") if (choice == "Yes") == actual else st.warning(f"Actually {'survives' if actual else 'does not survive'}.")
    if len(state) == 3:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Predicted path survival for every input.")


# --- 2.3.4: Epsilon Appears ----------------------------------------------------


def _render_epsilon_appears(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 👻 Epsilon Appears")
    st.warning("Misconception check: an epsilon (ε) transition changes state WITHOUT consuming any input character.")
    edges = ((0, rx.EPSILON, 1), (1, "a", 2))
    _render_edges_table(edges)
    choice = st.radio("Does the ε-transition from q0 to q1 consume a character?", ["Yes", "No"], key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct — ε never consumes input.") if choice == "No" else st.warning("Actually no - ε transitions are 'free' moves between states.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed epsilon transitions consume no input.")


# --- 2.3.5: Building Choice ----------------------------------------------------


def _render_building_choice(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Building Choice")
    frag = rx.build_nfa(rx.parse("a|b"))
    eps_edges = [(f, t) for f, l, t in frag.edges if l is rx.EPSILON]
    st.markdown(f"The union construction adds **{len(eps_edges)} epsilon edges**: a split into each branch, and a merge back out of each branch.")
    _render_edges_table(frag.edges)
    if st.button("I see the epsilon-split/merge construction", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected the union construction's epsilon structure.")


# --- 2.3.6: Building Repetition -------------------------------------------------


def _render_building_repetition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_star_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🔁 Building Repetition")
    frag = rx.build_nfa(rx.parse("a*"))
    _render_nfa(frag)
    for s in ("", "a", "aa", "aaa", "b"):
        label = s if s else "(empty)"
        key = f"{instance_id}_{s}"
        choice = st.radio(f"Accept `{label}`?", ["Yes", "No"], key=key, index=None, horizontal=True)
        if choice is not None:
            state[s] = choice
            actual = rx.run_nfa(frag, s)
            st.success("Correct.") if (choice == "Yes") == actual else st.warning("Actually the opposite.")
    if len(state) == 5:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Tested the star fragment on every boundary case.")


# --- 2.3.7: Thompson Construction Workshop ---------------------------------------


def _render_thompson_workshop(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_workshop_instances", {}).setdefault(instance_id, {"revealed": False})
    st.markdown("#### 🏭 Thompson Construction Workshop")
    st.markdown("**Target pattern:** `(a|b)c`")
    st.caption("Predict: how many states will the union fragment for (a|b) contribute before concatenating with c?")
    guess = st.number_input("Your guess (state count for the (a|b) part alone)", min_value=1, max_value=12, step=1, key=f"{instance_id}_guess")
    if st.button("Build it", key=f"{instance_id}_build"):
        state["revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if state["revealed"]:
        frag = rx.build_nfa(rx.parse("(a|b)c"))
        _render_nfa(frag)
        st.info(f"The full (a|b)c machine has {len(rx._states_of(frag))} states total.")
    if is_complete(instance_id):
        st.caption("✓ Constructed (a|b)c via real Thompson construction.")


# --- 2.3.8: Run the NFA -----------------------------------------------------------


def _render_run_the_nfa(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_run_instances", {}).setdefault(instance_id, {"i": 0})
    frag = rx.build_nfa(rx.parse("(a|b)c"))
    trace = rx.run_nfa_trace(frag, "ac")
    i = min(state["i"], len(trace) - 1)
    step = trace[i]
    st.markdown("#### ▶️ Run the NFA")
    st.markdown(f"**Input:** `ac`  **Step:** {i}/{len(trace) - 1}")
    st.markdown(f"Consumed: `{step['consumed'] if step['consumed'] else '(start)'}`")
    st.markdown(f"Active before move: {{{', '.join('q'+str(s) for s in sorted(step['active_before']))}}}")
    if step["move_result"] is not None:
        st.markdown(f"Move result: {{{', '.join('q'+str(s) for s in sorted(step['move_result']))}}}")
    st.markdown(f"Active after ε-closure: {{{', '.join('q'+str(s) for s in sorted(step['active_after_closure']))}}}")
    st.markdown(f"Accepting: {'✅' if step['accepting'] else '❌'}")
    b1, b2 = st.columns(2)
    if b1.button("Next step", key=f"{instance_id}_nfa_run_next", disabled=i >= len(trace) - 1):
        state["i"] = i + 1
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if b2.button("Reset", key=f"{instance_id}_reset"):
        state["i"] = 0
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Ran the NFA step by step, seeing move and closure separately.")


# --- 2.3.9: Epsilon Closure -------------------------------------------------------


def _render_epsilon_closure_stage(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ε-closure(S)")
    st.markdown("**Formal definition:** ε-closure(S) is the set of every state reachable from S using only ε-transitions (zero or more).")
    edges = ((0, rx.EPSILON, 1), (1, rx.EPSILON, 2), (2, "a", 3))
    _render_edges_table(edges)
    closure = rx.epsilon_closure(edges, frozenset({0}))
    st.markdown(f"**ε-closure({{q0}}) = {{{', '.join('q'+str(s) for s in sorted(closure))}}}**")
    st.caption("q1 is included because q0 --ε--> q1. q2 is included because q1 --ε--> q2 (chained). q3 is NOT included - reaching it requires consuming 'a'.")
    if st.button("I can trace why each state is included", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Formalized epsilon closure with a fully traceable example.")


# --- 2.3.10: Repair the Broken NFA -------------------------------------------------


def _broken_nfa() -> tuple[int, int, tuple[tuple[int, Any, int], ...]]:
    # Intended: ab -- but the concatenation epsilon edge is missing, so q1 (after 'a')
    # never reaches q2 (start of 'b'). Defect: missing epsilon/concatenation edge.
    return 0, 3, ((0, "a", 1), (2, "b", 3))


def _render_repair_broken_nfa(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_repair_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🔧 Repair the Broken NFA")
    st.markdown("This machine is SUPPOSED to accept `ab`, but something's wrong.")
    start, accept, edges = _broken_nfa()
    _render_edges_table(edges)
    broken_frag = rx.NFAFragment(start, accept, edges)
    st.markdown(f"Does it currently accept 'ab'? {'✅' if rx.run_nfa(broken_frag, 'ab') else '❌ No - there is a bug'}")

    diagnosis = st.radio("What's wrong?", [
        "Missing epsilon edge connecting the 'a' fragment to the 'b' fragment",
        "Wrong accepting state",
        "Extra unwanted loop",
    ], key=f"{instance_id}_diag", index=None)
    fix_from = st.number_input("Repair: add an edge FROM state", min_value=0, max_value=3, value=1, key=f"{instance_id}_from")
    fix_to = st.number_input("Repair: add an edge TO state", min_value=0, max_value=3, value=2, key=f"{instance_id}_to")
    if st.button("Apply repair and test", key=f"{instance_id}_apply"):
        repaired_edges = edges + ((int(fix_from), rx.EPSILON, int(fix_to)),)
        repaired_frag = rx.NFAFragment(start, accept, repaired_edges)
        works = rx.run_nfa(repaired_frag, "ab") and not rx.run_nfa(repaired_frag, "a") and not rx.run_nfa(repaired_frag, "b")
        state["fixed"] = works
        if works:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Repaired! The machine now correctly accepts 'ab' only.")
        else:
            st.warning("Not fixed yet - use the execution trace (does 'ab' get accepted?) to find where connectivity is missing.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed and repaired the broken NFA using its own execution trace.")


# --- 2.4.1: The Many-Paths Problem ------------------------------------------------


def _render_many_paths_problem(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌀 The Many-Paths Problem")
    frag = rx.build_nfa(rx.parse("(a|b)c"))
    trace = rx.run_nfa_trace(frag, "a")
    st.markdown(f"After consuming just `a`, the NFA has **{len(trace[-1]['active_after_closure'])} active state(s)** simultaneously.")
    st.markdown(f"Active set: {{{', '.join('q'+str(s) for s in sorted(trace[-1]['active_after_closure']))}}}")
    st.caption("An NFA can genuinely be in multiple states at once. Engineering a machine with EXACTLY one current state is the point of this mission.")
    if st.button("I see the many-active-states problem", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Observed the many-active-states problem.")


# --- 2.4.2: State as a Set ----------------------------------------------------------


def _render_state_as_a_set(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗂️ State as a Set")
    st.markdown("**Core idea:** a single DFA state can represent an entire SET of NFA states.")
    frag = rx.build_nfa(rx.parse("(a|b)c"))
    initial_subset = rx.epsilon_closure(frag.edges, frozenset({frag.start}))
    st.markdown(f"DFA start state D0 = ε-closure({{q{frag.start}}}) = {{{', '.join('q'+str(s) for s in sorted(initial_subset))}}}")
    if st.button("I understand a DFA state can BE a set of NFA states", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Introduced 'DFA state = NFA subset'.")


# --- 2.4.3: First Subset Construction ------------------------------------------------


def _render_first_subset_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    frag = rx.build_nfa(rx.parse("(a|b)c"))
    st.markdown("#### 🏗️ First Subset Construction")
    d0 = rx.epsilon_closure(frag.edges, frozenset({frag.start}))
    st.markdown(f"**D0** = ε-closure(start) = {{{', '.join('q'+str(s) for s in sorted(d0))}}}")
    ch = st.selectbox("Move D0 on which character?", ("a", "b", "c"), key=f"{instance_id}_ch")
    if st.button("Compute the next subset", key=f"{instance_id}_compute"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        moved = rx.move(frag.edges, d0, ch)
        closed = rx.epsilon_closure(frag.edges, moved) if moved else frozenset()
        st.markdown(f"move(D0, '{ch}') = {{{', '.join('q'+str(s) for s in sorted(moved))}}}" if moved else f"move(D0, '{ch}') = {{}} (no transition)")
        st.markdown(f"ε-closure(...) = {{{', '.join('q'+str(s) for s in sorted(closed))}}}" if closed else "ε-closure(...) = {} (dead)")
    if is_complete(instance_id):
        st.caption("✓ Constructed the first real DFA state from an NFA subset.")


# --- 2.4.4: Move Then Closure -----------------------------------------------------


def _render_move_then_closure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➡️ Move, THEN Closure — Never Collapsed")
    frag = rx.build_nfa(rx.parse("(a|b)c"))
    d0 = rx.epsilon_closure(frag.edges, frozenset({frag.start}))
    moved = rx.move(frag.edges, d0, "a")
    closed = rx.epsilon_closure(frag.edges, moved)
    st.markdown("**Step 1 — move(D0, 'a'):**")
    st.code(f"{{{', '.join('q'+str(s) for s in sorted(moved))}}}", language=None)
    st.markdown("**Step 2 — ε-closure(step 1 result):**")
    st.code(f"{{{', '.join('q'+str(s) for s in sorted(closed))}}}", language=None)
    st.caption("These are always two separate, inspectable steps here - never one opaque black-box transition.")
    if st.button("I see both steps explicitly", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed move and closure are always shown as two distinct steps.")


# --- 2.4.5: Build the DFA State Table ------------------------------------------------


def _render_dfa_state_table(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_table_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 📋 Build the DFA State Table")
    frag = rx.build_nfa(rx.parse("(a|b)c"))
    dfa = rx.subset_construction(frag, ("a", "b", "c"))
    st.caption("Fill in what you predict, then reveal the real table computed by subset construction.")
    for d_id in range(len(dfa.states)):
        subset_label = "{" + ", ".join("q" + str(s) for s in sorted(dfa.states[d_id])) + "}" if dfa.states[d_id] else "∅ (trap)"
        key = f"{instance_id}_{d_id}"
        guess = st.text_input(f"D{d_id} subset (your guess)", key=key)
        if guess.strip():
            state[d_id] = True
        st.caption(f"Real subset: {subset_label}" if state.get(d_id) else "")
    if len(state) >= len(dfa.states):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Completed the DFA state table.")


# --- 2.4.6: Discovering New States -----------------------------------------------


def _render_discovering_new_states(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    frag = rx.build_nfa(rx.parse("(a|b)c"))
    dfa = rx.subset_construction(frag, ("a", "b", "c"))
    st.markdown("#### 🆕 Discovering New States")
    st.markdown(f"Subset construction discovered **{len(dfa.states)} total DFA states** for `(a|b)c` (including the trap).")
    for d_id, subset in enumerate(dfa.states):
        label = "{" + ", ".join("q" + str(s) for s in sorted(subset)) + "}" if subset else "∅ (trap)"
        st.markdown(f"- **D{d_id}** = {label}")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched every new subset get discovered and assigned a DFA state ID.")


# --- 2.4.7: Accepting Subsets --------------------------------------------------------


def _render_accepting_subsets(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_accept_instances", {}).setdefault(instance_id, {})
    frag = rx.build_nfa(rx.parse("(a|b)c"))
    dfa = rx.subset_construction(frag, ("a", "b", "c"))
    st.markdown("#### ✅ Accepting Subsets")
    st.markdown(f"**Rule:** a DFA subset is accepting iff it contains the NFA's real accept state (q{frag.accept}).")
    for d_id, subset in enumerate(dfa.states):
        key = f"{instance_id}_{d_id}"
        choice = st.radio(f"Is D{d_id} = {{{', '.join('q'+str(s) for s in sorted(subset))}}} accepting?", ["Yes", "No"], key=key, index=None, horizontal=True)
        if choice is not None:
            state[d_id] = choice
            actual = d_id in dfa.accept
            st.success("Correct.") if (choice == "Yes") == actual else st.warning(f"Actually {'accepting' if actual else 'not accepting'} - check whether q{frag.accept} is a member.")
    if len(state) == len(dfa.states):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Determined acceptance for every DFA subset using real evidence.")


# --- 2.4.8: DFA Runner --------------------------------------------------------------


def _render_dfa_runner(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_dfarun_instances", {}).setdefault(instance_id, {"i": 0})
    frag = rx.build_nfa(rx.parse("(a|b)c"))
    dfa = rx.subset_construction(frag, ("a", "b", "c"))
    trace = rx.dfa_run_trace(dfa, "ac")
    i = min(state["i"], len(trace) - 1)
    step = trace[i]
    st.markdown("#### 🎯 DFA Runner")
    st.markdown(f"**Input:** `ac`  **Step {i}/{len(trace) - 1}**")
    st.markdown(f"Current DFA state: **D{step['state']}**  (exactly ONE state - contrast with the NFA's multiple active states)")
    if step["symbol"]:
        st.markdown(f"On symbol `{step['symbol']}` → D{step['next_state']}")
    st.markdown(f"Accepting: {'✅' if step['accepting'] else '❌'}")
    b1, b2 = st.columns(2)
    if b1.button("Next", key=f"{instance_id}_dfa_run_next", disabled=i >= len(trace) - 1):
        state["i"] = i + 1
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if b2.button("Reset", key=f"{instance_id}_reset"):
        state["i"] = 0
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Ran the DFA - always exactly one current state.")


# --- 2.4.9: Trap State -------------------------------------------------------------


def _render_trap_state(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    frag = rx.build_nfa(rx.parse("(a|b)c"))
    dfa = rx.subset_construction(frag, ("a", "b", "c"))
    st.markdown("#### 🪤 Trap State")
    st.markdown(f"D{dfa.trap} is the trap/dead state - it exists so every (state, symbol) pair has SOME transition.")
    st.warning("Misconception check: reaching the trap state means THIS candidate match fails - it does NOT mean the entire program is invalid forever. A lexer simply tries a different starting position next.")
    choice = st.radio("Does reaching a trap state mean the whole ForgeLang program is invalid?", ["Yes", "No"], key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct.") if choice == "No" else st.error("No - the trap only means THIS recognizer's candidate match failed here.")
    if is_complete(instance_id):
        st.caption("✓ Correctly scoped what a trap state means.")


# --- 2.4.10: Determinization Repair ------------------------------------------------


def _render_determinization_repair(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔧 Determinization Repair")
    frag = rx.build_nfa(rx.parse("(a|b)c"))
    real_dfa = rx.subset_construction(frag, ("a", "b", "c"))
    d0 = real_dfa.states[0]
    st.markdown(f"D0 = {{{', '.join('q'+str(s) for s in sorted(d0))}}}. An engineer proposed this (flawed) transition:")
    st.error(f"D0 --a--> D0   (claimed: staying in D0 on 'a')")
    st.markdown("**1. Inspect move(D0, 'a'):**")
    moved = rx.move(frag.edges, d0, "a")
    st.code(f"{{{', '.join('q'+str(s) for s in sorted(moved))}}}", language=None)
    st.markdown("**2. Inspect ε-closure of that:**")
    closed = rx.epsilon_closure(frag.edges, moved)
    st.code(f"{{{', '.join('q'+str(s) for s in sorted(closed))}}}", language=None)
    repaired_target = st.text_input("3. What DFA state should D0 --a--> actually reach? (enter the real subset id from the table, e.g. D1)", key=f"{instance_id}_repair")
    if repaired_target.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        correct_target = next((i for i, s in enumerate(real_dfa.states) if s == closed), None)
        if repaired_target.strip().upper() == f"D{correct_target}":
            st.success(f"Correct — D0 --a--> D{correct_target}, matching ε-closure(move(D0,'a')) exactly.")
        else:
            st.warning(f"Not quite — recompute using the two inspected steps above; the real target is D{correct_target}.")
    if is_complete(instance_id):
        st.caption("✓ Repaired the flawed transition using move + closure evidence, not a guess.")


# --- Sandbox: Automata Workshop -----------------------------------------------------


def _render_automata_workshop(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Automata Workshop")
    pattern = st.text_input("Pattern", value="(a|b)c", key=f"{instance_id}_pattern")
    try:
        frag = rx.build_nfa(rx.parse(pattern))
    except Exception as e:
        st.error(f"Parse error: {e}")
        return
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    tabs = st.tabs(["NFA", "Step NFA", "Subset Construction / DFA"])
    with tabs[0]:
        _render_nfa(frag)
    with tabs[1]:
        test_str = st.text_input("Test string", value="ac", key=f"{instance_id}_test")
        for step in rx.run_nfa_trace(frag, test_str):
            st.caption(f"pos {step['position']}: consumed={step['consumed']!r}, active={sorted(step['active_after_closure'])}, accepting={step['accepting']}")
    with tabs[2]:
        alphabet_str = st.text_input("Alphabet (comma-separated, small)", value=",".join(sorted(set(pattern) - set("()|*+[]^-\\"))), key=f"{instance_id}_alpha")
        alphabet = tuple(c.strip() for c in alphabet_str.split(",") if c.strip())
        if alphabet:
            dfa = rx.subset_construction(frag, alphabet)
            for d_id, subset in enumerate(dfa.states):
                label = "{" + ", ".join("q" + str(s) for s in sorted(subset)) + "}" if subset else "∅ (trap)"
                st.markdown(f"D{d_id} = {label} {'✓ accepting' if d_id in dfa.accept else ''}")
    if is_complete(instance_id):
        st.caption("✓ Explored the Automata Workshop.")
