"""TOC-4.5: the NFA construction workbench and machine debugger (Arc 4
spec S20-S21, S38-S40, S51). One construction component parameterized by
`guidance` serves all three graduated worked examples, exactly like Arc
3's dfa_construction_workbench.py - "ends in ab" (full), "contains 101"
(guided), "contains ab OR ends in ba" (partial). The independent,
zero-scaffolding capstone construction lives in TOC-4.6 / nfa_capstone.py,
not here.

Modes via config["mode"]:
    "build"     - structured construction: states -> meanings -> start ->
                  accept -> transitions (MULTIPLE destinations per
                  state+symbol are explicitly legal, never forced to one) ->
                  optional ε-transitions -> validate -> test -> defend.
    "debugger"  - a structurally valid but semantically WRONG NFA; the
                  learner must find, diagnose, and repair it (spec S51.2).

Validation is BEHAVIORAL, not name-matching, exactly like Arc 3: a
learner's own state names are checked against the language's independent
ground-truth predicate (toc_nfa_model.INDEPENDENT_PREDICATES), never
against a reference machine's internal labels.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import nfa_graph, toc_nfa_model as n

_NAMESPACE = "toc_nfa_workbench"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "build")
    if mode == "build":
        _render_build(config)
    elif mode == "audit":
        _render_audit(config)
    elif mode == "debugger":
        _render_debugger(config)
    else:
        st.error(f"Unknown nfa_construction_workbench mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Build -----------------------------------------------------------


def _builder_state(instance_id: str, alphabet: list[str]) -> dict[str, Any]:
    store = st.session_state.setdefault(f"{_NAMESPACE}_builder_instances", {})
    if instance_id not in store:
        store[instance_id] = {
            "nfa": n.NFA(states=[], alphabet=list(alphabet), transitions={}, epsilon_transitions={}, start=None, accept=set(), meanings={}),
            "states_created": False,
        }
    return store[instance_id]


def _render_build(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    target_ref = config["target_ref"]
    guidance = config.get("guidance", "independent")  # full | guided | partial | independent
    allow_epsilon = config.get("allow_epsilon", False)
    alphabet = config.get("alphabet", n.ALL_REFERENCE_NFAS[target_ref].alphabet)
    language_description = config.get("language_description", n.LANGUAGE_DESCRIPTIONS[target_ref])
    preset_states = config.get("preset_states")
    test_strings = config.get("test_strings", ["", "a", "b", "aa", "ab", "ba", "bb"])
    predicate = n.INDEPENDENT_PREDICATES[target_ref]

    state = _builder_state(instance_id, alphabet)
    nfa: n.NFA = state["nfa"]

    st.markdown("#### 🏗️ Build the NFA")
    st.markdown(f"**Language:** {language_description}")
    st.caption(f"Alphabet: Σ = {{{', '.join(alphabet)}}}" + ("  ·  ε-transitions allowed" if allow_epsilon else ""))

    st.markdown("**Step 1 — What is your search/branching idea?**")
    st.text_area("Your reasoning (not graded - this is for you):", key=f"{instance_id}_reasoning", height=70)

    st.markdown("**Step 2 — Define states and their meanings**")
    if guidance in ("full", "guided") and preset_states and not state["states_created"]:
        nfa.states = [name for name, _ in preset_states]
        for name, meaning in preset_states:
            if guidance == "full" and meaning:
                nfa.meanings[name] = meaning
        state["states_created"] = True

    if guidance in ("partial", "independent") and not state["states_created"]:
        raw = st.text_input("Enter your state names, separated by commas:", key=f"{instance_id}_state_names")
        if st.button("Create these states", key=f"{instance_id}_create_states") and raw.strip():
            nfa.states = [x.strip() for x in raw.split(",") if x.strip()]
            state["states_created"] = True
            st.rerun()

    if state["states_created"]:
        st.markdown(f"States: `{', '.join(nfa.states)}`")
        for s in nfa.states:
            existing = nfa.meanings.get(s, "")
            meaning = st.text_input(f"Meaning of {s}:", value=existing, key=f"{instance_id}_meaning_{s}")
            nfa.meanings[s] = meaning
    else:
        st.info("Define your states above before continuing.")
        return

    st.markdown("**Step 3 — Start state**  ·  **Step 4 — Accepting states**")
    col1, col2 = st.columns(2)
    with col1:
        nfa.start = st.selectbox("Start state:", nfa.states, index=nfa.states.index(nfa.start) if nfa.start in nfa.states else 0, key=f"{instance_id}_start")
    with col2:
        nfa.accept = set(st.multiselect("Accepting states:", nfa.states, default=sorted(nfa.accept & set(nfa.states)), key=f"{instance_id}_accept"))

    st.markdown("**Step 5 — Define transitions (zero, one, or several destinations are all legal)**")
    for s in nfa.states:
        cols = st.columns(len(alphabet))
        for i, a in enumerate(alphabet):
            current = sorted(nfa.destinations(s, a))
            chosen = cols[i].multiselect(f"{s} + {a} →", nfa.states, default=current, key=f"{instance_id}_t_{s}_{a}")
            if chosen:
                nfa.transitions[(s, a)] = set(chosen)
            elif (s, a) in nfa.transitions:
                del nfa.transitions[(s, a)]

    if allow_epsilon:
        st.markdown("**Step 6 — ε-transitions (optional - use them if they help)**")
        for s in nfa.states:
            current_eps = sorted(nfa.epsilon_destinations(s))
            others = [x for x in nfa.states]
            chosen_eps = st.multiselect(f"{s} → (ε, no input consumed) →", others, default=current_eps, key=f"{instance_id}_eps_{s}")
            if chosen_eps:
                nfa.epsilon_transitions[s] = set(chosen_eps)
            elif s in nfa.epsilon_transitions:
                del nfa.epsilon_transitions[s]

    st.markdown("**Step 7 — Machine status**")
    issues = n.validate(nfa)
    _render_status_panel(nfa, issues)

    st.markdown("**Step 8 — Test it**")
    structurally_ok = n.is_valid_structure(nfa) and nfa.start in nfa.states
    behavior_ok = False
    if structurally_ok:
        mismatches = []
        for w in test_strings:
            expected = predicate(w)
            actual = n.accepts(nfa, w)
            mark = "✅" if actual == expected else "❌"
            st.markdown(f"{mark} `{w or 'ε'}` → your machine: {'ACCEPT' if actual else 'REJECT'} · expected: {'ACCEPT' if expected else 'REJECT'}")
            if actual != expected:
                mismatches.append(w)
        behavior_ok = not mismatches
        if mismatches:
            st.error(f"Counterexample(s) found: {mismatches}. Revise your states, meanings, transitions, or ε-moves above.")
        else:
            st.success("Your machine correctly handles every test string above. This is evidence your design works - not a formal proof for every possible string.")
            fig = nfa_graph.render_figure(nfa)
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")
    else:
        st.info("Give your machine a valid start state and only real state references before testing it.")

    if structurally_ok and behavior_ok:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.success("✓ Built a working NFA for this language.")


def _render_status_panel(nfa: n.NFA, issues: list[n.ValidationIssue]) -> None:
    with st.container(border=True):
        st.markdown("**MACHINE STATUS**")
        has_meaning_issue = any(i.kind == "missing_meaning" for i in issues)
        has_ref_issue = any(i.kind in ("unknown_source", "unknown_destination", "symbol_outside_alphabet",
                                        "unknown_epsilon_source", "unknown_epsilon_destination") for i in issues)
        has_start_issue = any(i.kind in ("missing_start", "invalid_start") for i in issues)
        has_accept_issue = any(i.kind == "invalid_accept_ref" for i in issues)

        st.markdown(("✗" if has_meaning_issue else "✓") + " Every state has a semantic meaning")
        st.markdown(("✗" if has_ref_issue else "✓") + " Every transition refers to a real state and a real symbol")
        st.markdown(("✗" if has_start_issue else "✓") + " Start state defined")
        st.markdown(("✗" if has_accept_issue else "✓") + " Accepting states defined")
        st.caption("An NFA does NOT need a destination for every state/symbol pair - zero, one, or several are all legal.")


# --- Audit checklist -------------------------------------------------


def _render_audit(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    workbench_instance = config.get("workbench_instance_id", instance_id)
    store = st.session_state.get(f"{_NAMESPACE}_builder_instances", {})
    built = store.get(workbench_instance, {}).get("nfa")

    st.markdown("#### ✅ Machine Audit Checklist")
    if built is None or not built.states:
        st.warning("Build a machine first before auditing it.")
        return

    questions = [
        ("state_audit", "STATE AUDIT: Does every state represent a distinct relevant memory/search situation?"),
        ("branch_audit", "BRANCH AUDIT: Does every intentional branch point represent a genuine alternative worth keeping alive?"),
        ("start_audit", "START AUDIT: Does the start state represent the machine before any input is read?"),
        ("acceptance_audit", "ACCEPTANCE AUDIT: Do exactly the correct situations belong to F?"),
        ("execution_audit", "EXECUTION AUDIT: Do deliberately selected tests behave correctly?"),
    ]
    answered = 0
    for key, question in questions:
        choice = st.radio(question, ["Yes", "No - I need to revise"], key=f"{instance_id}_{key}", index=None)
        if choice is not None:
            answered += 1
    if answered == len(questions):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Audit complete.")

    if is_complete(instance_id):
        st.caption("✓ Completed the machine audit checklist.")


# --- Debugger: a complete but semantically WRONG NFA ----------------------


def _faulty_ends_in_ab() -> n.NFA:
    """NFA_ENDS_IN_AB with the SEARCH->SAW_A guess-branch on 'a' incorrectly
    REPLACED (not supplemented) - SEARCH only keeps searching, so a
    genuine 'ab' ending is never actually detected."""
    faulty = replace(n.NFA_ENDS_IN_AB, transitions=dict(n.NFA_ENDS_IN_AB.transitions))
    faulty.transitions[("SEARCH", "a")] = {"SEARCH"}
    return faulty


def _debugger_state(instance_id: str) -> dict[str, Any]:
    store = st.session_state.setdefault(f"{_NAMESPACE}_debugger_instances", {})
    if instance_id not in store:
        store[instance_id] = {
            "transitions": {k: set(v) for k, v in _faulty_ends_in_ab().transitions.items()},
            "repaired": False,
            "inspected": None,
        }
    return store[instance_id]


def _render_debugger(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _debugger_state(instance_id)
    faulty = replace(n.NFA_ENDS_IN_AB, transitions=state["transitions"])

    st.markdown("#### 🐛 NFA Debugger")
    st.markdown("Target: strings over {a,b} ending in `ab`. This machine looks complete - but it never accepts anything.")

    test_input = st.selectbox("Choose an input to test:", ["ab", "aab", "b", "abab"], key=f"{instance_id}_input")
    if st.button("Run it", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        trace = n.run_trace(faulty, test_input)
        for t in trace[1:]:
            st.markdown(f"read `{t['symbol']}`: active before = {{{', '.join(sorted(t['active_before'])) or '∅'}}} → active after = {{{', '.join(sorted(t['active_after_closure'])) or '∅'}}}")
        expected = n.INDEPENDENT_PREDICATES["ends_in_ab"](test_input)
        actual = n.accepts(faulty, test_input)
        st.markdown(f"Machine says: **{'ACCEPT' if actual else 'REJECT'}** · Correct answer: **{'ACCEPT' if expected else 'REJECT'}**")
        if actual != expected:
            st.error(f"This is wrong for '{test_input}'.")

    if not state["repaired"]:
        st.markdown("**Locate the faulty transition:**")
        s = st.selectbox("Source state:", faulty.states, key=f"{instance_id}_src")
        a = st.selectbox("Symbol:", faulty.alphabet, key=f"{instance_id}_sym")
        if st.button("Inspect this transition", key=f"{instance_id}_inspect"):
            state["inspected"] = (s, a)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

        if state["inspected"] is not None:
            si, ai = state["inspected"]
            current_dest = sorted(faulty.destinations(si, ai))
            st.info(f"{si} + {ai} → {{{', '.join(current_dest) or '∅'}}}.\n\n{si} means: '{faulty.meanings.get(si, '')}'.")
            if si == "SEARCH" and ai == "a":
                st.warning(
                    "SEARCH means 'still looking for a possible start of ab.' Reading an 'a' should keep "
                    "that search alive AND branch into a new guess that THIS is the start of the final "
                    "'ab' - not replace the search with itself alone. Which destinations should this transition have?"
                )
                fix = st.multiselect("Repaired destination(s):", faulty.states, key=f"{instance_id}_fix")
                if st.button("Apply repair", key=f"{instance_id}_apply"):
                    if set(fix) == {"SEARCH", "SAW_A"}:
                        state["transitions"][("SEARCH", "a")] = {"SEARCH", "SAW_A"}
                        state["repaired"] = True
                        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                        st.success("Repaired.")
                        st.rerun()
                    else:
                        st.warning("That doesn't restore both the ongoing search AND the new guess-branch.")
            else:
                st.caption("This transition looks correct - try inspecting SEARCH + a instead.")
    else:
        st.success("This machine is now correct. SEARCH + a → {SEARCH, SAW_A}.")

    if is_complete(instance_id):
        st.caption("✓ Diagnosed and repaired a semantically wrong NFA transition.")
