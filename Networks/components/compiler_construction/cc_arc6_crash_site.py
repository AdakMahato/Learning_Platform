"""Mission 6.2 "Read the Crash Site": diagnostic evidence - unexpected
token, expected set, context, location, and diagnostic wording quality,
across multiple real independent malformed examples.

Modes via config["mode"]:
    "unexpected_token"       - 6.2.1
    "expected_set"           - 6.2.2
    "context_matters"        - 6.2.3
    "where_did_it_happen"    - 6.2.4
    "stack_tells_story"      - 6.2.5
    "evidence_panel"         - 6.2.6
    "facts_vs_guesses"       - 6.2.7
    "diagnose_three_incidents" - 6.2.8
    "find_the_real_failure"  - 6.2.9
    "diagnostic_wording_workshop" - 6.2.10
    "compare_good_vs_misleading" - 6.2.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc6_diagnostic_model as dm
from components.compiler_construction import cc_arc6_incident_visuals as viz

_NAMESPACE = "cc_arc6_crash_site"
_G = sx.GRAMMAR

_FIXTURES = ["print(2;", "int x = 3", "print(2));", "int x = 3 + ;", "print(3 *);"]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "unexpected_token": _render_unexpected_token,
        "expected_set": _render_expected_set,
        "context_matters": _render_context_matters,
        "where_did_it_happen": _render_where_did_it_happen,
        "stack_tells_story": _render_stack_tells_story,
        "evidence_panel": _render_evidence_panel,
        "facts_vs_guesses": _render_facts_vs_guesses,
        "diagnose_three_incidents": _render_diagnose_three,
        "find_the_real_failure": _render_find_real_failure,
        "diagnostic_wording_workshop": _render_wording_workshop,
        "compare_good_vs_misleading": _render_compare_wording,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc6_crash_site mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _failure_for(src: str):
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, sx.TABLE, terms, tokens=tokens)
    return dm.capture_failure(trace), terms, tokens


# --- 6.2.1: Unexpected Token --------------------------------------------------


def _render_unexpected_token(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ❗ Unexpected Token")
    src = st.selectbox("Program", _FIXTURES, key=f"{instance_id}_src")
    fail, terms, tokens = _failure_for(src)
    guess = st.selectbox("What is the real unexpected token here?", sorted(sx.TABLE.columns), key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if guess == fail.lookahead:
            st.success(f"Correct - `{fail.lookahead}`.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real unexpected token: `{fail.lookahead}`.")
    if is_complete(instance_id):
        st.caption("✓ Correctly identified a real unexpected token.")


# --- 6.2.2: Expected Set -------------------------------------------------------


def _render_expected_set(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📐 Expected Set")
    src = st.selectbox("Program", _FIXTURES, key=f"{instance_id}_src")
    fail, terms, tokens = _failure_for(src)
    real_expected = dm.expected_terminals(_G, sx.TABLE, fail)
    decoys = [c for c in sorted(sx.TABLE.columns) if c not in real_expected][:2]
    options = sorted(real_expected) + decoys
    picked = st.multiselect("Select EXACTLY the real expected set:", options, key=f"{instance_id}_guess_{src}")
    if st.button("Check", key=f"{instance_id}_check"):
        if set(picked) == real_expected:
            st.success(f"Correct - {sorted(real_expected)}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real expected set: {sorted(real_expected)}")
    if is_complete(instance_id):
        st.caption("✓ Correctly derived the real expected set from the actual table.")


# --- 6.2.3: Context Matters ----------------------------------------------------


def _render_context_matters(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧭 Context Matters")
    fail1, _, _ = _failure_for("int x = 3 + ;")
    fail2, _, _ = _failure_for("print(3 *);")
    st.markdown(f"Both failures have SIMILAR expected sets ({{INTEGER, IDENTIFIER, LPAREN}}), but different CONTEXT (stack top).")
    st.markdown(f"- `int x = 3 + ;` → top = `{fail1.top_symbol}`")
    st.markdown(f"- `print(3 *);` → top = `{fail2.top_symbol}`")
    picked = st.radio("Are these two failures the SAME context?", ["Yes, identical context", "No - different nonterminal context, even with similar expected sets"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No") == (fail1.top_symbol != fail2.top_symbol):
            st.success("Correct.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Compare the two top symbols shown above.")
    if is_complete(instance_id):
        st.caption("✓ Recognized that context (parser state) matters beyond just the expected set.")


# --- 6.2.4: Where Did It Happen? -----------------------------------------------


def _render_where_did_it_happen(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📍 Where Did It Happen?")
    src = st.selectbox("Program", _FIXTURES, key=f"{instance_id}_src")
    fail, terms, tokens = _failure_for(src)
    viz.render_source_lens(src, fail)
    if st.button("I located the real failure in the source", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Located a real failure's source position.")


# --- 6.2.5: The Stack Tells the Story ------------------------------------------


def _render_stack_tells_story(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📚 The Stack Tells the Story")
    src = st.selectbox("Program", _FIXTURES, key=f"{instance_id}_src")
    fail, terms, tokens = _failure_for(src)
    viz.render_crash_site_stack(fail)
    if st.button("I read the real crash-site stack", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Read a real crash-site stack to understand pending context.")


# --- 6.2.6: Evidence Panel -----------------------------------------------------


def _render_evidence_panel(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗂️ Evidence Panel")
    src = st.selectbox("Program", _FIXTURES, key=f"{instance_id}_src")
    fail, terms, tokens = _failure_for(src)
    diag = dm.build_diagnostic(_G, sx.TABLE, fail)
    viz.render_evidence_panel(diag)
    if st.button("I inspected the full real evidence panel", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected a complete real evidence panel.")


# --- 6.2.7: What We Know vs What We Guess --------------------------------------


def _render_facts_vs_guesses(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 What We Know vs What We Guess")
    fail, terms, tokens = _failure_for("print(2;")
    diag = dm.build_diagnostic(_G, sx.TABLE, fail)
    guess = st.radio("Which of these is a FACT (directly from parser state)?",
                      [f"expected = {sorted(diag.evidence.expected)}", diag.hypothesis.text],
                      key=f"{instance_id}_pick", index=None)
    if guess:
        if guess.startswith("expected"):
            st.success("Correct - the expected set comes directly from the real table.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("That's the hypothesis - a labeled guess, not directly observed.")
    if is_complete(instance_id):
        st.caption("✓ Correctly distinguished a real fact from a labeled hypothesis.")


# --- 6.2.8: Diagnose Three Incidents --------------------------------------------


def _render_diagnose_three(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔍 Diagnose Three Incidents")
    done = st.session_state.setdefault(f"{instance_id}_done", set())
    for src in _FIXTURES[:3]:
        fail, terms, tokens = _failure_for(src)
        with st.expander(src):
            diag = dm.build_diagnostic(_G, sx.TABLE, fail)
            viz.render_evidence_panel(diag)
            if st.button(f"I diagnosed {src!r}", key=f"{instance_id}_ack_{src}"):
                done.add(src)
    if set(_FIXTURES[:3]) <= done:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Diagnosed three independent real incidents.")


# --- 6.2.9: Find the Real Failure -----------------------------------------------


def _render_find_real_failure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🕵️ Find the Real Failure")
    src = "int x = 3\nprint(x);"
    fail, terms, tokens = _failure_for(src)
    guess = st.selectbox("What is the REAL first failure kind for this program?",
                          sorted(dm.FAILURE_KINDS), key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if guess == fail.failure_kind:
            st.success(f"Correct - {fail.failure_kind}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real failure kind: {fail.failure_kind}.")
    if is_complete(instance_id):
        st.caption("✓ Correctly identified the real first failure among plausible candidates.")


# --- 6.2.10: Diagnostic Wording Workshop ----------------------------------------


def _render_wording_workshop(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✍️ Diagnostic Wording Workshop")
    fail, terms, tokens = _failure_for("print(2;")
    diag = dm.build_diagnostic(_G, sx.TABLE, fail)
    st.markdown(f"Level 1: {dm.message_level_1(diag.evidence)}")
    st.markdown(f"Level 2: {dm.message_level_2(diag.evidence)}")
    st.markdown(f"Level 3: {dm.message_level_3(diag.evidence)}")
    st.markdown(f"Level 4: {dm.message_level_4(diag.evidence, diag.hypothesis)}")
    picked = st.radio("Which level provides BOTH the unexpected token AND expected tokens?", ["Level 1", "Level 2", "Level 3", "Level 4"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked in ("Level 2", "Level 3", "Level 4"):
            st.success("Correct - level 2 is the first to add the expected set.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Level 1 only mentions the unexpected token.")
    if is_complete(instance_id):
        st.caption("✓ Compared layered diagnostic wording levels.")


# --- 6.2.11: Compare Good vs Misleading Diagnostics -----------------------------


_WORDING_OPTIONS = [
    ("\"syntax error\"", 1),
    ("\"unexpected SEMICOLON\"", 2),
    ("\"unexpected SEMICOLON; expected RPAREN\"", 3),
    ("\"you forgot ')'\"", 0),
]


def _render_compare_wording(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Compare Good vs Misleading Diagnostics")
    st.caption("Rank these by evidence quality (most specific and honest first).")
    picked = st.selectbox("Which is the MOST evidence-backed, honest diagnostic?", [w for w, _ in _WORDING_OPTIONS], key=f"{instance_id}_best")
    if st.button("Check", key=f"{instance_id}_check"):
        if picked == "\"unexpected SEMICOLON; expected RPAREN\"":
            st.success("Correct - specific, evidence-backed, and makes no claim about programmer intent.")
            from components.compiler_construction import cc_forge_state as forge
            forge.record_incident(
                "032", "Misleading Diagnosis",
                initial_assumption="A confident message like \"you forgot ')'\" is the most helpful diagnostic.",
                observed_evidence="The parser only observed an unexpected token and a real expected set; it never observed programmer intent.",
                diagnosis="Confident intent claims are unsupported hypotheses presented as fact.",
                learning_takeaway="Prefer specific, evidence-backed wording over confident guesses.",
            )
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("The best answer is specific AND never claims to know programmer intent.")
    if is_complete(instance_id):
        st.caption("✓ Identified the most evidence-backed, honest diagnostic wording.")
