"""Mission 6.3 "What Was the Parser Expecting?": turning parser state into
expected-token diagnostics, always derived from the real Arc 4 table.

Modes via config["mode"]:
    "one_row_many_expectations" - 6.3.1
    "expected_from_table"       - 6.3.2
    "why_expected_anything_useless" - 6.3.3
    "nonterminal_context"       - 6.3.4
    "expected_set_generator"    - 6.3.5
    "read_prediction_backward"  - 6.3.6
    "expected_token_vs_construct" - 6.3.7
    "build_the_message"         - 6.3.8
    "honest_uncertainty"        - 6.3.9
    "diagnostic_comparison_lab" - 6.3.10
    "transfer_case"             - 6.3.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc6_diagnostic_model as dm

_NAMESPACE = "cc_arc6_expectation"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "one_row_many_expectations": _render_one_row,
        "expected_from_table": _render_expected_from_table,
        "why_expected_anything_useless": _render_why_useless,
        "nonterminal_context": _render_nonterminal_context,
        "expected_set_generator": _render_generator,
        "read_prediction_backward": _render_backward,
        "expected_token_vs_construct": _render_token_vs_construct,
        "build_the_message": _render_build_message,
        "honest_uncertainty": _render_honest_uncertainty,
        "diagnostic_comparison_lab": _render_comparison_lab,
        "transfer_case": _render_transfer_case,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc6_expectation mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _failure_for(src: str):
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, sx.TABLE, terms, tokens=tokens)
    return dm.capture_failure(trace), terms, tokens


# --- 6.3.1: One Table Row, Many Expectations -----------------------------------


def _render_one_row(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📊 One Table Row, Many Expectations")
    nt = "factor"
    row = {col: sx.TABLE.cell(nt, col).status for col in sorted(sx.TABLE.columns)}
    unique_cols = [c for c, s in row.items() if s == "UNIQUE"]
    st.markdown(f"Real table row for `{nt}`: {len(unique_cols)} columns have a valid action: {unique_cols}")
    if st.button("I inspected a real full table row", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected a real table row's full set of valid columns.")


# --- 6.3.2: Expected Tokens from the Table --------------------------------------


def _render_expected_from_table(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧮 Expected Tokens from the Table")
    fail, terms, tokens = _failure_for("print(3 *);")
    real = dm.expected_terminals(_G, sx.TABLE, fail)
    decoys = [c for c in sorted(sx.TABLE.columns) if c not in real][:2]
    guess = st.multiselect("Select exactly the real expected set (derived from the table row for the failing nonterminal):",
                            sorted(real) + decoys, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if set(guess) == real:
            st.success(f"Correct - {sorted(real)}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real expected set: {sorted(real)}")
    if is_complete(instance_id):
        st.caption("✓ Derived a real expected set directly from the table.")


# --- 6.3.3: Why "Expected Anything" Is Useless -----------------------------------


def _render_why_useless(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚫 Why \"Expected Anything\" Is Useless")
    picked = st.radio("Which diagnostic actually helps a programmer?",
                       ["\"Something was expected here.\"", "\"Expected one of: INTEGER, IDENTIFIER, LPAREN.\""],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("\"Expected one"):
            st.success("Correct - a specific, real expected set is actionable; a vague claim is not.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("A vague claim gives no actionable information.")
    if is_complete(instance_id):
        st.caption("✓ Recognized that a specific expected set is what makes a diagnostic useful.")


# --- 6.3.4: Nonterminal Context --------------------------------------------------


def _render_nonterminal_context(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧩 Nonterminal Context")
    fail, terms, tokens = _failure_for("int x = 3 + ;")
    st.markdown(f"Real failing nonterminal: `{fail.top_symbol}`")
    picked = st.selectbox("What nonterminal was active at this failure?", sorted(_G.nonterminals), key=f"{instance_id}_pick")
    if st.button("Check", key=f"{instance_id}_check"):
        if picked == fail.top_symbol:
            st.success("Correct.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real active nonterminal: `{fail.top_symbol}`.")
    if is_complete(instance_id):
        st.caption("✓ Correctly identified the real active nonterminal context.")


# --- 6.3.5: Expected-Set Generator ------------------------------------------------


def _render_generator(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚙️ Expected-Set Generator")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    real_cols = sorted(c for c in sx.TABLE.columns if sx.TABLE.cell(nt, c).status == "UNIQUE")
    if st.button("Generate the real expected set", key=f"{instance_id}_gen"):
        st.success(f"Expected({nt}) = {real_cols}")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Generated a real expected set for a chosen nonterminal.")


# --- 6.3.6: Read Prediction Backward -----------------------------------------------


def _render_backward(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ↩️ Read Prediction Backward")
    st.caption("Arc 4 asked: given a lookahead, which production? Arc 6 asks the reverse: given a failure, which lookaheads WOULD have worked?")
    fail, terms, tokens = _failure_for("print(3 *);")
    real = dm.expected_terminals(_G, sx.TABLE, fail)
    decoys = [c for c in sorted(sx.TABLE.columns) if c not in real][:2]
    guess = st.multiselect("Which lookaheads would NOT have failed here?", sorted(real) + decoys, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if set(guess) == real:
            st.success("Correct.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real answer: {sorted(real)}")
    if is_complete(instance_id):
        st.caption("✓ Read the real prediction table backward from a failure to its non-failing lookaheads.")


# --- 6.3.7: Expected Token vs Expected Construct -----------------------------------


def _render_token_vs_construct(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔤 Expected Token vs Expected Construct")
    fail, terms, tokens = _failure_for("int x = 3 + ;")
    picked = st.radio("Is 'expected LPAREN' the same claim as 'expected a parenthesized expression'?",
                       ["Yes, identical claims", "No - LPAREN is a specific TOKEN; a parenthesized expression is a CONSTRUCT it begins"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success("Correct - the expected SET is terminals; the underlying grammar construct is a separate, higher-level idea.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("A token and the construct it begins are related but distinct.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished an expected TOKEN from the CONSTRUCT it signals.")


# --- 6.3.8: Build the Message --------------------------------------------------------


def _render_build_message(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛠️ Build the Message")
    fail, terms, tokens = _failure_for("print(2;")
    diag = dm.build_diagnostic(_G, sx.TABLE, fail)
    unexpected_guess = st.selectbox("Unexpected:", sorted(sx.TABLE.columns), key=f"{instance_id}_un")
    decoys = [c for c in sorted(sx.TABLE.columns) if c not in diag.evidence.expected][:2]
    expected_guess = st.multiselect("Expected:", sorted(diag.evidence.expected) + decoys, key=f"{instance_id}_ex")
    if st.button("Build and check", key=f"{instance_id}_check"):
        if unexpected_guess == diag.evidence.unexpected and set(expected_guess) == diag.evidence.expected:
            st.success(dm.message_level_2(diag.evidence))
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real: unexpected={diag.evidence.unexpected}, expected={sorted(diag.evidence.expected)}")
    if is_complete(instance_id):
        st.caption("✓ Built a real diagnostic message from structured, correct evidence.")


# --- 6.3.9: Honest Uncertainty --------------------------------------------------------


def _render_honest_uncertainty(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🤷 Honest Uncertainty")
    fail, terms, tokens = _failure_for("int x = 3")
    real = dm.expected_terminals(_G, sx.TABLE, fail)
    st.markdown(f"Real expected set has {len(real)} members: {sorted(real)}")
    picked = st.radio("When multiple tokens are expected, what should the diagnostic do?",
                       ["Pick one arbitrarily and only mention that one", "Honestly report the FULL real expected set"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("Honestly"):
            st.success("Correct - hiding legitimate alternatives would be a form of false certainty.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Picking one arbitrarily hides real alternatives - a false certainty.")
    if is_complete(instance_id):
        st.caption("✓ Chose honest reporting of the full expected set over false certainty.")


# --- 6.3.10: Diagnostic Comparison Lab ------------------------------------------------


def _render_comparison_lab(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔬 Diagnostic Comparison Lab")
    src = st.selectbox("Program", ["print(2;", "int x = 3", "print(2));"], key=f"{instance_id}_src")
    fail, terms, tokens = _failure_for(src)
    diag = dm.build_diagnostic(_G, sx.TABLE, fail)
    for lvl, fn in [(1, dm.message_level_1), (2, dm.message_level_2), (3, dm.message_level_3)]:
        st.markdown(f"Level {lvl}: {fn(diag.evidence)}")
    if st.button("I compared all levels for this real failure", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Compared layered diagnostic quality for a real failure.")


# --- 6.3.11: Transfer Case --------------------------------------------------------------


def _render_transfer_case(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌉 Transfer Case")
    unseen = "int total = 5 * ;"
    st.caption(f"Unfamiliar program: `{unseen}`")
    fail, terms, tokens = _failure_for(unseen)
    real = dm.expected_terminals(_G, sx.TABLE, fail)
    decoys = [c for c in sorted(sx.TABLE.columns) if c not in real][:2]
    guess = st.multiselect("Derive the real expected set for this UNFAMILIAR failure:", sorted(real) + decoys, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if set(guess) == real:
            st.success(f"Correct - {sorted(real)}. You transferred the skill to an unfamiliar program.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real expected set: {sorted(real)}")
    if is_complete(instance_id):
        st.caption("✓ Transferred expected-set derivation to a genuinely unfamiliar failure.")
