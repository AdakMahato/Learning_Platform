"""TOC-3.5: the DFA construction workbench, machine audit checklist, and
machine debugger (Arc 3 spec S16-S24).

Modes via config["mode"]:
    "build"     - the structured construction workflow (spec S16, S21):
                  understand -> relevant info -> states -> meanings ->
                  start -> accept -> transitions -> validate -> test.
                  Parameterized by `guidance` ("full"|"guided"|"partial"
                  |"independent") controlling how much is pre-seeded, so
                  ONE component serves all four graduated construction
                  examples (spec S38) rather than four separate builders.
    "audit"     - the explicit Machine Audit Checklist as its own
                  reasoning interaction (spec S24), separate from the
                  live validation panel inside "build".
    "debugger"  - a COMPLETE, deterministic, but semantically WRONG
                  machine; the learner must find, diagnose, and repair
                  the faulty transition (spec S23) - a different failure
                  mode from TOC-3.2's "repair_activity" (which was about
                  a MISSING transition, not a wrong one).

Validation is BEHAVIORAL, not name-matching: a learner's own state names
never have to match any reference DFA's internal names. Once the
learner's machine is structurally complete and deterministic
(toc_dfa_model.validate), its accept/reject verdicts are checked against
the language's independent ground-truth predicate
(toc_dfa_model.INDEPENDENT_PREDICATES) - genuine counterexamples, never a
comparison of internal state labels.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file as cf, dfa_graph, toc_dfa_model as d, toc_model as m

_NAMESPACE = "toc_dfa_workbench"

# Only "case_a" and "case_c" are both a toc_dfa_model construction example
# AND a real, persistent Arc 1/2 Case File entry (toc_model.ALL_CASES uses
# the exact same id for the exact same language - not a coincidence). The
# other construction examples (ends_in_b, at_most_two_a,
# combined_even0_end1, capstone) are Arc-3-only teaching languages with no
# matching Case File entry, so their constructions are never written there.
_CASE_FILE_LINKED_REFS = {"case_a", "case_c"}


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
        st.error(f"Unknown dfa_construction_workbench mode: '{mode}'")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Build ---------------------------------------------------------------


def _builder_state(instance_id: str, alphabet: list[str]) -> dict[str, Any]:
    store = st.session_state.setdefault(f"{_NAMESPACE}_builder_instances", {})
    if instance_id not in store:
        store[instance_id] = {
            "dfa": d.DFA(states=[], alphabet=list(alphabet), transitions={}, start=None, accept=set(), meanings={}),
            "states_created": False,
        }
    return store[instance_id]


def _render_build(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    target_ref = config["target_ref"]
    guidance = config.get("guidance", "independent")  # full | guided | partial | independent
    alphabet = config.get("alphabet", d.ALL_REFERENCE_DFAS[target_ref].alphabet)
    language_description = config.get("language_description", d.LANGUAGE_DESCRIPTIONS[target_ref])
    preset_states = config.get("preset_states")  # list of (name, meaning_or_None), for full/guided
    test_strings = config.get("test_strings", ["", "a", "b", "aa", "ab", "ba", "bb"])
    predicate = d.INDEPENDENT_PREDICATES[target_ref]

    state = _builder_state(instance_id, alphabet)
    dfa: d.DFA = state["dfa"]

    st.markdown("#### 🏗️ Build the Checker")
    st.markdown(f"**Language:** {language_description}")
    st.caption(f"Alphabet: Σ = {{{', '.join(alphabet)}}}")

    # Step 1-2: relevant information (always a reflection prompt).
    st.markdown("**Step 1-2 — What information matters? What can be forgotten?**")
    st.text_area("Your reasoning (not graded - this is for you):", key=f"{instance_id}_reasoning", height=70)

    # Step 3-4: states + meanings.
    st.markdown("**Step 3-4 — Define states and their meanings**")
    if guidance in ("full", "guided") and preset_states and not state["states_created"]:
        dfa.states = [name for name, _ in preset_states]
        for name, meaning in preset_states:
            if guidance == "full" and meaning:
                dfa.meanings[name] = meaning
        state["states_created"] = True

    if guidance in ("partial", "independent") and not state["states_created"]:
        raw = st.text_input("Enter your state names, separated by commas:", key=f"{instance_id}_state_names")
        if st.button("Create these states", key=f"{instance_id}_create_states") and raw.strip():
            names = [n.strip() for n in raw.split(",") if n.strip()]
            dfa.states = names
            state["states_created"] = True
            st.rerun()

    if state["states_created"]:
        st.markdown(f"States: `{', '.join(dfa.states)}`")
        for s in dfa.states:
            existing = dfa.meanings.get(s, "")
            meaning = st.text_input(f"Meaning of {s}:", value=existing, key=f"{instance_id}_meaning_{s}")
            dfa.meanings[s] = meaning
    else:
        st.info("Define your states above before continuing.")
        return

    # Step 5-6: start / accepting states.
    st.markdown("**Step 5 — Start state**  ·  **Step 6 — Accepting states**")
    col1, col2 = st.columns(2)
    with col1:
        dfa.start = st.selectbox("Start state:", dfa.states, index=dfa.states.index(dfa.start) if dfa.start in dfa.states else 0, key=f"{instance_id}_start")
    with col2:
        dfa.accept = set(st.multiselect("Accepting states:", dfa.states, default=sorted(dfa.accept & set(dfa.states)), key=f"{instance_id}_accept"))

    # Step 7: transitions.
    st.markdown("**Step 7 — Define every transition**")
    for s in dfa.states:
        cols = st.columns(len(alphabet))
        for i, a in enumerate(alphabet):
            current = dfa.transitions.get((s, a))
            idx = dfa.states.index(current) if current in dfa.states else None
            choice = cols[i].selectbox(f"{s} + {a} →", dfa.states, index=idx, key=f"{instance_id}_t_{s}_{a}", placeholder="choose...")
            if choice is not None:
                dfa.transitions[(s, a)] = choice

    # Step 8: validation panel.
    st.markdown("**Step 8 — Machine status**")
    issues = d.validate(dfa)
    _render_status_panel(dfa, issues)

    # Step 9-10: test + defend.
    st.markdown("**Step 9 — Test it**")
    structurally_ok = d.is_complete_and_deterministic(dfa) and dfa.start in dfa.states
    behavior_ok = False
    if structurally_ok:
        mismatches = []
        for w in test_strings:
            expected = predicate(w)
            actual = d.accepts(dfa, w)
            mark = "✅" if actual == expected else "❌"
            st.markdown(f"{mark} `{w or 'ε'}` → your machine: {'ACCEPT' if actual else 'REJECT' if actual is False else 'UNDEFINED'} · expected: {'ACCEPT' if expected else 'REJECT'}")
            if actual != expected:
                mismatches.append(w)
        behavior_ok = not mismatches

        # Arc 3 -> Case File: this construction corresponds to a real,
        # persistent Arc 1/2 language investigation - feed it back in, the
        # same append/update discipline record_tested_string already uses.
        if target_ref in _CASE_FILE_LINKED_REFS:
            case = m.ALL_CASES[target_ref]
            cf.ensure_case(case, arc_label="Arc 3")
            cf.set_dfa_construction(target_ref, dfa.states, dfa.meanings, dfa.transitions, dfa.start, dfa.accept)
            for w in test_strings:
                verdict = "ACCEPT" if d.accepts(dfa, w) else "REJECT"
                cf.record_dfa_test(target_ref, w, verdict, d.accepts(dfa, w) == predicate(w))
            for w in mismatches:
                cf.record_dfa_counterexample(target_ref, w)

        if mismatches:
            st.error(f"Counterexample(s) found: {mismatches}. These strings should not behave this way - revise your states, meanings, or transitions above.")
        else:
            st.success("Your machine correctly handles every test string above. This is evidence your design works - not a formal proof for every possible string.")
            fig = dfa_graph.render_figure(dfa)
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_fig")
    else:
        st.info("Finish making your machine complete and deterministic before testing it.")

    if structurally_ok and behavior_ok:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.success("✓ Built a working checker for this language.")


def _render_status_panel(dfa: d.DFA, issues: list[d.ValidationIssue]) -> None:
    with st.container(border=True):
        st.markdown("**MACHINE STATUS**")
        has_meaning_issue = any(i.kind == "missing_meaning" for i in issues)
        has_transition_issue = any(i.kind in ("missing_transition", "unknown_destination", "unknown_source", "symbol_outside_alphabet") for i in issues)
        has_start_issue = any(i.kind in ("missing_start", "invalid_start") for i in issues)
        has_accept_issue = any(i.kind == "invalid_accept_ref" for i in issues)

        st.markdown(("✗" if has_meaning_issue else "✓") + " Every state has a semantic meaning")
        st.markdown(("✗" if has_transition_issue else "✓") + " Every state/symbol pair has exactly one destination")
        st.markdown(("✗" if has_start_issue else "✓") + " Start state defined")
        st.markdown(("✗" if has_accept_issue else "✓") + " Accepting states defined")

        for i in issues:
            if i.kind == "missing_transition":
                st.caption(f"✗ Missing transition: STATE = {i.detail['state']}, SYMBOL = {i.detail['symbol']}")
            elif i.kind == "missing_meaning":
                st.caption(f"✗ No meaning recorded for: {i.detail['state']}")


# --- Audit checklist -----------------------------------------------------


def _render_audit(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    target_ref = config.get("target_ref", "case_a")
    workbench_instance = config.get("workbench_instance_id", instance_id)
    store = st.session_state.get(f"{_NAMESPACE}_builder_instances", {})
    built = store.get(workbench_instance, {}).get("dfa")

    st.markdown("#### ✅ Machine Audit Checklist")
    if built is None or not built.states:
        st.warning("Build a machine first before auditing it.")
        return

    questions = [
        ("state_audit", "STATE AUDIT: Does every state represent a distinct relevant memory situation?"),
        ("transition_audit", "TRANSITION AUDIT: Does every state have exactly one transition for each alphabet symbol?"),
        ("start_audit", "START AUDIT: Does the start state represent the machine before any input is read?"),
        ("acceptance_audit", "ACCEPTANCE AUDIT: Do exactly the correct memory situations belong to F?"),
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


# --- Debugger: a complete but semantically WRONG machine ------------------


def _faulty_exactly_two_a() -> d.DFA:
    """A complete, deterministic, but WRONG machine: TWO+a incorrectly
    goes back to ONE instead of MORE_THAN_TWO."""
    faulty = replace(d.DFA_EXACTLY_TWO_A, transitions=dict(d.DFA_EXACTLY_TWO_A.transitions))
    faulty.transitions[("TWO", "a")] = "ONE"
    return faulty


def _debugger_state(instance_id: str) -> dict[str, Any]:
    store = st.session_state.setdefault(f"{_NAMESPACE}_debugger_instances", {})
    if instance_id not in store:
        store[instance_id] = {
            "transitions": dict(_faulty_exactly_two_a().transitions),
            "repaired": False,
            "inspected": None,  # (source, symbol) once "Inspect" has been clicked - persisted,
                                 # not re-derived from the button's own transient return value,
                                 # so the revealed content survives the rerun the click itself causes.
        }
    return store[instance_id]


def _render_debugger(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _debugger_state(instance_id)
    faulty = replace(d.DFA_EXACTLY_TWO_A, transitions=state["transitions"])

    st.markdown("#### 🐛 Machine Debugger")
    st.markdown("Target: strings containing exactly two a's. This machine looks complete - but it has a bug.")

    test_input = st.selectbox("Choose an input to test:", ["aaa", "aaab", "aa", "aaaa"], key=f"{instance_id}_input")
    if st.button("Run it", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        trace = d.run_trace(faulty, test_input)
        for t in trace[1:]:
            st.markdown(f"read `{t['symbol']}`: {t['prev_state']} → {t['next_state']}")
        expected = d.INDEPENDENT_PREDICATES["case_c"](test_input)
        actual = d.accepts(faulty, test_input)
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
            current_dest = faulty.transitions.get((si, ai))
            st.info(f"{si} + {ai} → {current_dest}.\n\n{si} means: '{faulty.meanings.get(si, '')}'.")
            if si == "TWO" and ai == "a":
                st.warning(
                    "TWO means 'exactly two a's have been seen.' Reading another a cannot reduce the "
                    "count. Which memory situation should the machine enter?"
                )
                fix = st.selectbox("Repaired destination:", faulty.states, key=f"{instance_id}_fix")
                if st.button("Apply repair", key=f"{instance_id}_apply"):
                    if fix == "MORE_THAN_TWO":
                        state["transitions"][("TWO", "a")] = fix
                        state["repaired"] = True
                        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                        st.success("Repaired.")
                        st.rerun()
                    else:
                        st.warning("That destination doesn't match what TWO means plus reading another a.")
            else:
                st.caption("This transition looks correct - try inspecting TWO + a instead.")
    else:
        st.success("This machine is now correct. TWO + a → MORE_THAN_TWO.")

    if is_complete(instance_id):
        st.caption("✓ Diagnosed and repaired a semantically wrong transition.")
