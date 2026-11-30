"""Mission 6.6 "Teach the Parser About Known Mistakes": error productions /
diagnostic grammar - a SEPARATE layer from the canonical grammar, never
overwriting it, including a deliberately over-broad rule the learner must
diagnose and understand how to scope down.

Modes via config["mode"]:
    "some_errors_repeat"       - 6.6.1
    "generic_not_enough"       - 6.6.2
    "meet_error_production"    - 6.6.3
    "canonical_vs_diagnostic"  - 6.6.4
    "add_recovery_pattern"     - 6.6.5
    "trigger_the_pattern"      - 6.6.6
    "diagnostic_improvement"   - 6.6.7
    "recovery_provenance"      - 6.6.8
    "dont_accept_valid_syntax" - 6.6.9
    "error_production_debugger" - 6.6.10
    "generalize"                - 6.6.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc6_diagnostic_model as dm
from components.compiler_construction import cc_arc6_error_production_model as ep
from components.compiler_construction import cc_arc6_phrase_recovery_model as phm

_NAMESPACE = "cc_arc6_diagnostic_grammar"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "some_errors_repeat": _render_some_errors_repeat,
        "generic_not_enough": _render_generic_not_enough,
        "meet_error_production": _render_meet_error_production,
        "canonical_vs_diagnostic": _render_canonical_vs_diagnostic,
        "add_recovery_pattern": _render_add_pattern,
        "trigger_the_pattern": _render_trigger_pattern,
        "diagnostic_improvement": _render_diagnostic_improvement,
        "recovery_provenance": _render_recovery_provenance,
        "dont_accept_valid_syntax": _render_overreach,
        "error_production_debugger": _render_debugger,
        "generalize": _render_generalize,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc6_diagnostic_grammar mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _failure_for(src: str):
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, sx.TABLE, terms, tokens=tokens)
    return dm.capture_failure(trace), terms, tokens


# --- 6.6.1: Some Errors Repeat --------------------------------------------------


def _render_some_errors_repeat(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔁 Some Errors Repeat")
    st.caption("Missing a closing RPAREN before a SEMICOLON is a COMMON, recognizable pattern - not a one-off.")
    if st.button("I recognize this is a recurring, recognizable pattern", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Recognized a common, recurring malformed pattern.")


# --- 6.6.2: Generic Recovery Isn't Always Enough --------------------------------


def _render_generic_not_enough(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚙️ Generic Recovery Isn't Always Enough")
    st.caption("Generic panic/phrase recovery doesn't KNOW a pattern is common - it just reacts locally each time. A pattern-aware rule can respond faster and more specifically.")
    if st.button("I understand the motivation for pattern-specific rules", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Understood the motivation for grammar-assisted diagnosis.")


# --- 6.6.3: Meet the Error Production --------------------------------------------


def _render_meet_error_production(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🤝 Meet the Error Production")
    rule = ep.RULES[0]
    st.markdown(f"Rule `{rule.rule_id}` (priority {rule.priority}): {rule.description}")
    if st.button("I inspected a real diagnostic rule", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected a real diagnostic rule's structure.")


# --- 6.6.4: Canonical Grammar vs Diagnostic Grammar --------------------------------------


def _render_canonical_vs_diagnostic(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Canonical Grammar vs Diagnostic Grammar")
    picked = st.radio("Do diagnostic rules change what ForgeLang's real grammar accepts?",
                       ["Yes, they extend valid syntax", "No - the canonical grammar is untouched; rules only act AFTER a real failure already occurred"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success("Correct - this separation is absolute.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("The canonical grammar is never modified by diagnostic rules.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed the canonical/diagnostic grammar separation.")


# --- 6.6.5: Add a Recovery Pattern --------------------------------------------


def _render_add_pattern(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➕ Add a Recovery Pattern")
    fail, terms, tokens = _failure_for("int x = 3")
    matched = ep.matching_rules(fail)
    st.markdown(f"Real rules matching this EARLY_EOF failure: {[r.rule_id for r in matched]}")
    if st.button("I confirmed a real rule matches this pattern", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed a real diagnostic rule matches a real failure pattern.")


# --- 6.6.6: Trigger the Pattern --------------------------------------------


def _render_trigger_pattern(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 Trigger the Pattern")
    fail, terms, tokens = _failure_for("print(2;")
    result = ep.apply_error_production(_G, sx.TABLE, fail, terms, tokens)
    st.markdown(f"Selected rule: `{result.selected_rule.rule_id if result.selected_rule else None}`, outcome: {result.outcome.result if result.outcome else None}")
    if st.button("I triggered a real diagnostic rule end to end", key=f"{instance_id}_ack"):
        if result.outcome and result.outcome.result == phm.RESULT_VALID_CONTINUATION:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("This rule's recovery did not actually validate.")
    if is_complete(instance_id):
        st.caption("✓ Triggered and validated a real diagnostic rule.")


# --- 6.6.7: Diagnostic Improvement --------------------------------------------


def _render_diagnostic_improvement(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📈 Diagnostic Improvement")
    fail, terms, tokens = _failure_for("print(2;")
    generic_diag = dm.build_diagnostic(_G, sx.TABLE, fail)
    result = ep.apply_error_production(_G, sx.TABLE, fail, terms, tokens)
    st.markdown(f"Generic hypothesis: {generic_diag.hypothesis.text}")
    st.markdown(f"Rule-specific recovery: {result.selected_rule.description if result.selected_rule else None}")
    if st.button("I compared generic vs rule-specific diagnosis", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Compared generic diagnosis to a rule-specific improvement.")


# --- 6.6.8: Recovery Provenance --------------------------------------------


def _render_recovery_provenance(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧬 Recovery Provenance")
    fail, terms, tokens = _failure_for("print(2;")
    result = ep.apply_error_production(_G, sx.TABLE, fail, terms, tokens)
    if result.outcome and result.outcome.candidate.virtual_token:
        vt = result.outcome.candidate.virtual_token
        st.markdown(f"origin_incident: `{vt.origin_incident}`, reason: {vt.reason!r}")
    if st.button("I inspected the real provenance of a rule-generated recovery", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected real provenance for a rule-generated recovery.")


# --- 6.6.9: Don't Let Error Rules Accept Valid Syntax (OVERREACH) --------------------


def _render_overreach(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚨 Don't Let Error Rules Accept Valid Syntax")
    st.caption("A deliberately over-broad rule exists: `overreaching_lparen` fires on ANY terminal-mismatch expecting LPAREN.")
    # Show it firing appropriately AND inappropriately.
    fail1, terms1, tokens1 = _failure_for("print 2);")  # missing LPAREN after print - legitimate target
    matched1 = ep.matching_rules(fail1)
    st.markdown(f"On `print 2);` (missing LPAREN after print): matches = {[r.rule_id for r in matched1]}")
    picked = st.radio(
        "This rule matches ANY missing-LPAREN context, including inside factor's `LPAREN expression RPAREN`. Is this rule properly scoped?",
        ["Yes, it's fine as is", "No - it should also check that the CONTEXT is specifically the print-statement, not any LPAREN expectation"],
        key=f"{instance_id}_pick", index=None,
    )
    if picked:
        if picked.startswith("No"):
            st.success("Correct - this is a real, intentional overreach case. A production-quality rule must check context, not just the expected terminal.")
            from components.compiler_construction import cc_forge_state as forge
            forge.record_incident(
                "031", "Error-Production Overreach",
                initial_assumption="A rule that matches the expected terminal is specific enough.",
                observed_evidence="Rule overreaching_lparen matches ANY terminal mismatch expecting LPAREN, including inside factor.",
                diagnosis="The matcher checks only the expected terminal, not which construct needed it.",
                learning_takeaway="Diagnostic rules must check context and be tested against should-not-trigger cases.",
            )
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("This rule is deliberately too broad - it doesn't check WHICH construct needed the LPAREN.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed a real, deliberately over-broad diagnostic rule.")


# --- 6.6.10: Error Production Debugger --------------------------------------------


def _render_debugger(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🐞 Error Production Debugger")
    src = st.selectbox("Program", ["print(2;", "print(2));", "int x = 3", "int x = 3 + ;"], key=f"{instance_id}_src")
    fail, terms, tokens = _failure_for(src)
    matched = ep.matching_rules(fail)
    st.markdown(f"Matched rules (in priority order): {[r.rule_id for r in matched]}")
    if st.button("I debugged real rule matching for this failure", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Debugged real rule-matching behavior across multiple failures.")


# --- 6.6.11: Generalize --------------------------------------------------------


def _render_generalize(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌐 Generalize")
    picked = st.multiselect(
        "Which properties should EVERY diagnostic rule have?",
        ["A clear priority", "Never modifies the canonical grammar", "A real, independently-tested recovery action",
         "Never fires on valid ForgeLang programs", "Always triggers on any similar-looking token"],
        key=f"{instance_id}_pick",
    )
    correct = {"A clear priority", "Never modifies the canonical grammar", "A real, independently-tested recovery action", "Never fires on valid ForgeLang programs"}
    if st.button("Check", key=f"{instance_id}_check"):
        if set(picked) == correct:
            st.success("Correct.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Review: a rule should NOT trigger merely on 'similar-looking' tokens without real context checks.")
    if is_complete(instance_id):
        st.caption("✓ Generalized the real properties every safe diagnostic rule must have.")
