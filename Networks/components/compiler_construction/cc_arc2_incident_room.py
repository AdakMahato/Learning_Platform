"""Mission 2.8 "Lexer Incident Room": integrated debugging, transfer, and
final Arc 2 demonstration - the Lexer Diagnostic Explorer (Part 17
visual system #11), driven entirely by real regex/NFA/lexer model state.

Modes via config["mode"]:
    "incident_intake"          - 2.8.1.
    "incident_broken_pattern"  - 2.8.2.
    "incident_broken_nfa"      - 2.8.3.
    "incident_broken_dfa"      - 2.8.4.
    "incident_wrong_match_policy" - 2.8.5.
    "incident_keyword_misclassification" - 2.8.6.
    "incident_skip_position_bug" - 2.8.7.
    "transfer_case"            - 2.8.8.
    "final_forgelang_build"    - 2.8.9.
    "foundry_handoff"          - 2.8.10.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc2_regex_model as rx
from components.compiler_construction import cc_arc2_lexer_model as lx
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc2_incident_room"

_RULES = lx.build_forgelang_rules()
_COMPILED = lx.compile_rules(_RULES)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "incident_intake": _render_incident_intake,
        "incident_broken_pattern": _render_incident_broken_pattern,
        "incident_broken_nfa": _render_incident_broken_nfa,
        "incident_broken_dfa": _render_incident_broken_dfa,
        "incident_wrong_match_policy": _render_incident_wrong_match_policy,
        "incident_keyword_misclassification": _render_incident_keyword_misclassification,
        "incident_skip_position_bug": _render_incident_skip_position_bug,
        "transfer_case": _render_transfer_case,
        "final_forgelang_build": _render_final_forgelang_build,
        "foundry_handoff": _render_foundry_handoff,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc2_incident_room mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 2.8.1: Incident Intake --------------------------------------------------


def _render_incident_intake(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚨 Incident Intake")
    st.markdown(
        "Six incidents just arrived at the Reader Bay. Each one is a REAL broken lexer component. "
        "You will diagnose each using its own execution evidence - no bug category is given in advance."
    )
    if st.button("Begin the incident room", key=f"{instance_id}_begin"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Entered the Lexer Incident Room.")


# --- 2.8.2: Incident A: Broken Pattern -----------------------------------------


def _render_incident_broken_pattern(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅰️ Incident A: Broken Pattern")
    broken_pattern = "[A-Za-z]+"  # malformed identifier pattern: forgot digits/underscore in continuation
    st.markdown(f"Proposed IDENTIFIER pattern: `{broken_pattern}`")
    tests = ("x", "counter2", "_x2")
    for t in tests:
        result = rx.regex_matches(broken_pattern, t)
        expected = t in ("x", "counter2")  # _x2 SHOULD also match but this pattern is broken (missing _ and digits)
        st.markdown(f"`{t}` → matches: {result}")
    diagnosis = st.text_area("Diagnose: why does this pattern fail on real identifiers?", key=f"{instance_id}_diag")
    if diagnosis.strip() and ("digit" in diagnosis.lower() or "underscore" in diagnosis.lower() or "_" in diagnosis):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct diagnosis — the pattern is missing digits and underscore in the continuation part.")
    elif diagnosis.strip():
        st.warning("Look again at 'counter2' and '_x2' - what characters does the real identifier rule allow that this pattern doesn't?")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed Incident A from real match evidence.")


# --- 2.8.3: Incident B: Broken NFA -----------------------------------------------


def _render_incident_broken_nfa(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅱️ Incident B: Broken NFA")
    st.markdown("This NFA is supposed to accept `ab`, but a transition is missing.")
    broken = rx.NFAFragment(0, 3, ((0, "a", 1), (2, "b", 3)))  # missing epsilon 1->2
    good = rx.build_nfa(rx.parse("ab"))
    trace_broken = rx.run_nfa_trace(broken, "ab")
    trace_good = rx.run_nfa_trace(good, "ab")
    st.markdown("**Broken execution trace on 'ab':**")
    for step in trace_broken:
        st.caption(f"pos {step['position']}: active={sorted(step['active_after_closure'])}")
    divergence = st.number_input("At which position does the trace first show an empty/wrong active set?", min_value=0, max_value=2, step=1, key=f"{instance_id}_pos")
    if st.button("Check", key=f"{instance_id}_check"):
        first_empty = next((s["position"] for s in trace_broken if not s["active_after_closure"]), None)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if first_empty is not None and int(divergence) == first_empty:
            st.success(f"Correct — position {first_empty} is where the trace first goes empty (the missing epsilon edge between the 'a' and 'b' fragments).")
        else:
            st.warning(f"Check the trace again — the first divergence is at position {first_empty}.")
    if is_complete(instance_id):
        st.caption("✓ Found the first divergence point in the broken NFA's execution trace.")


# --- 2.8.4: Incident C: Broken DFA -----------------------------------------------


def _render_incident_broken_dfa(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅲 Incident C: Broken DFA")
    frag = rx.build_nfa(rx.parse("(a|b)c"))
    real_dfa = rx.subset_construction(frag, ("a", "b", "c"))
    d0 = real_dfa.states[0]
    real_target = rx.epsilon_closure(frag.edges, rx.move(frag.edges, d0, "a"))
    real_target_id = next(i for i, s in enumerate(real_dfa.states) if s == real_target)
    st.markdown(f"A subset-construction tool claims: D0 --a--> D0 (self-loop). Is this correct?")
    st.markdown(f"Real move(D0, 'a') ∘ ε-closure = {{{', '.join('q'+str(s) for s in sorted(real_target))}}} = D{real_target_id}")
    answer = st.text_input("What should the transition actually be? (e.g. 'D0 --a--> D1')", key=f"{instance_id}_answer")
    if answer.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if f"d{real_target_id}" in answer.lower():
            st.success(f"Correct — D0 --a--> D{real_target_id}, matching the real subset.")
        else:
            st.warning(f"Recompute using the shown move+closure result — it should point to D{real_target_id}.")
    if is_complete(instance_id):
        st.caption("✓ Identified and repaired the incorrect subset-construction transition.")


# --- 2.8.5: Incident D: Wrong Match Policy -----------------------------------------


def _render_incident_wrong_match_policy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅳 Incident D: Wrong Match Policy")
    src = "// hello"
    st.code(src, language=None)
    st.markdown("A misconfigured scanner produces SLASH, SLASH tokens instead of one COMMENT token.")
    choice = st.radio("Is the defect in:", ["Recognizer construction (the COMMENT pattern itself)", "Arbitration policy (how ties/lengths are resolved)"], key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        real_candidates = lx.candidate_matches(_COMPILED, src, 0)
        comment_len = next(c.length for c in real_candidates if c.rule_name == "COMMENT")
        st.info(f"Evidence: the real COMMENT recognizer accepts length {comment_len} on this input - the pattern itself is fine. A scanner producing SLASH,SLASH would only happen if arbitration picked the SHORTER match instead of the longest.")
        st.success("Correct — arbitration policy.") if choice.startswith("Arbitration") else st.warning("Actually arbitration policy - the real COMMENT pattern already matches the full '// hello' correctly.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished a recognizer defect from an arbitration defect using real evidence.")


# --- 2.8.6: Incident E: Keyword Misclassification -----------------------------------


def _render_incident_keyword_misclassification(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅴 Incident E: Keyword Misclassification")
    src = "print2"
    st.code(src, language=None)
    st.markdown("A scanner incorrectly reports KEYWORD(print) + INTEGER-ish leftover for this input.")
    choice = st.radio("Root cause?", ["Lexical rule pattern is wrong", "Priority table is wrong", "Longest match was not actually applied"], key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        candidates = {c.rule_name: c for c in lx.candidate_matches(_COMPILED, src, 0)}
        st.info(f"Evidence: KEYWORD_PRINT candidate length = {candidates['KEYWORD_PRINT'].length}, IDENTIFIER candidate length = {candidates['IDENTIFIER'].length}. IDENTIFIER is strictly longer.")
        st.success("Correct.") if choice.startswith("Longest match") else st.warning("Actually longest match was not applied - IDENTIFIER's longer candidate should have won outright.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed the keyword-misclassification incident using real candidate lengths.")


# --- 2.8.7: Incident F: Skip/Position Bug -----------------------------------------


def _render_incident_skip_position_bug(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅵 Incident F: Skip/Position Bug")
    src = "int  x"
    result = lx.tokenize(src, _COMPILED)
    real_start = result.tokens[1].start.index
    st.code(src, language=None)
    st.markdown(f"The real correct position for `x` is index **{real_start}** (after 'int' plus two spaces).")
    claimed = st.number_input("A buggy scanner claims 'x' starts at:", min_value=0, max_value=10, value=3, key=f"{instance_id}_claim")
    if st.button("Diagnose", key=f"{instance_id}_diag"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if int(claimed) != real_start:
            st.success(f"Confirmed bug: a scanner reporting index {int(claimed)} failed to advance position through the skipped whitespace. Skipped characters still occupy real positions.")
        else:
            st.info(f"That position ({real_start}) is actually correct - try a different claimed (buggy) value to see the diagnosis.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed a source-position bookkeeping bug around a skipped region.")


# --- 2.8.8: Transfer Case -----------------------------------------------------


def _render_transfer_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌉 Transfer Case: An Unfamiliar Mini-Language")
    st.markdown(
        "**Vocabulary:** keyword `LET`, `NUMBER` category (digits), identifiers (letters), delimiter `::`.\n\n"
        "Apply the SAME general lexical principles you just used for ForgeLang."
    )
    id_pattern = st.text_input("Pattern for identifiers in this mini-language", key=f"{instance_id}_id")
    num_pattern = st.text_input("Pattern for NUMBER", key=f"{instance_id}_num")
    if id_pattern.strip() and num_pattern.strip():
        try:
            id_ok = rx.regex_matches(id_pattern.strip(), "counter") and not rx.regex_matches(id_pattern.strip(), "1abc")
            num_ok = rx.regex_matches(num_pattern.strip(), "42") and not rx.regex_matches(num_pattern.strip(), "")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            if id_ok and num_ok:
                st.success("Both patterns correctly handle real test cases for the unfamiliar mini-language - genuine transfer demonstrated.")
            else:
                st.warning("Test against 'counter'/'1abc' for identifiers and '42'/empty for NUMBER - one of your patterns doesn't hold up yet.")
        except rx.RegexParseError as e:
            st.error(f"Parse error: {e}")
    if is_complete(instance_id):
        st.caption("✓ Transferred lexical design principles to an unfamiliar mini-language.")


# --- 2.8.9: Final ForgeLang Build ---------------------------------------------------


_ADVERSARIAL_SUITE = ("int", "int2", "print", "print2", "007", "_x2", "/", "//comment", "+", "*", "(", ")", ";", "2abc", "unsupported@")


def _render_final_forgelang_build(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏁 Final ForgeLang Build")
    st.caption("A mixed adversarial suite - inspect and justify every result.")
    for src in _ADVERSARIAL_SUITE:
        result = lx.tokenize(src, _COMPILED)
        toks = ", ".join(f"{t.category}({t.lexeme!r})" for t in result.tokens) or "(no tokens)"
        errs = f" — {len(result.errors)} error(s)" if result.errors else ""
        st.markdown(f"`{src}` → {toks}{errs}")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected the full adversarial suite tokenization.")


# --- 2.8.10: Compiler Foundry Handoff -----------------------------------------------


def _render_foundry_handoff(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🤝 Compiler Foundry Handoff")
    forge.record_checkpoint("arc2_lexer_complete", "Completed the ForgeLang V0 lexer: regex, NFA, DFA, arbitration, source tracking, and error handling, all validated against adversarial cases.")
    forge.set_arc_status("Arc 2 complete")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    project = forge.ensure_project()
    st.success("Arc 2 complete.")
    st.json({"arc_status": project["arc_status"], "lexical_spec_status": project["lexical_spec"]["status"]})
    st.markdown(
        "**\"The compiler can now read characters. But a token stream is not yet a program structure.\"**"
    )
    st.caption("Next assignment: tokens → structure. (Arc 3 is not implemented here.)")
    if is_complete(instance_id):
        st.caption("✓ Received the Arc 3 handoff.")
