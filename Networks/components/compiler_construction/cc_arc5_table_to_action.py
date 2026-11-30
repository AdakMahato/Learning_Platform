"""Mission 5.3 "Table Lookup Becomes Action": the Arc 4 -> Arc 5 bridge -
turning M[nonterminal, lookahead] into a real stack mutation, using the
ACTUAL table cell every time (never a fake/static mapping).

Modes via config["mode"]:
    "reopen_table"          - 5.3.1
    "row_from_top"          - 5.3.2
    "column_from_lookahead" - 5.3.3
    "find_the_cell"         - 5.3.4
    "cell_into_action"      - 5.3.5
    "same_lookahead_diff_top" - 5.3.6
    "same_nt_diff_lookahead" - 5.3.7
    "prediction_lens"       - 5.3.8
    "undefined_cell"        - 5.3.9
    "action_construction"   - 5.3.10
    "explain_decision"      - 5.3.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction.cc_arc4_prediction_model import CELL_EMPTY, CELL_UNIQUE, CELL_CONFLICT
from components.compiler_construction import cc_arc5_parser_visuals as viz
from components.compiler_construction import cc_arc5_runtime as rt

_NAMESPACE = "cc_arc5_table_to_action"
_G = sx.GRAMMAR
_T = sx.TABLE


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "reopen_table": _render_reopen_table,
        "row_from_top": _render_row_from_top,
        "column_from_lookahead": _render_column_from_lookahead,
        "find_the_cell": _render_find_the_cell,
        "cell_into_action": _render_cell_into_action,
        "same_lookahead_diff_top": _render_same_lookahead_diff_top,
        "same_nt_diff_lookahead": _render_same_nt_diff_lookahead,
        "prediction_lens": _render_prediction_lens,
        "undefined_cell": _render_undefined_cell,
        "action_construction": _render_action_construction,
        "explain_decision": _render_explain_decision,
        "prediction_to_action_sandbox": _render_prediction_to_action_sandbox,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc5_table_to_action mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 5.3.1: Reopen the Prediction Table -----------------------------------------


def _render_reopen_table(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📖 Reopen the Prediction Table")
    st.caption(f"ForgeLang's real table has {len(_T.rows)} rows (nonterminals) and {len(_T.columns)} columns (terminals + EOF).")
    st.markdown(f"Rows: {', '.join(_T.rows)}")
    st.markdown(f"Columns: {', '.join(_T.columns)}")
    if st.button("I reopened the real Arc 4 table", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Reopened the real prediction table this mission will consume.")


# --- 5.3.2: Stack Top Chooses the Row -------------------------------------------


def _render_row_from_top(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📏 Stack Top Chooses the Row")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = trace.steps[2]
    st.markdown(f"Stack top: `{step.top_symbol}`")
    picked = st.selectbox("Which table ROW does this select?", sorted(_T.rows), key=f"{instance_id}_pick")
    if st.button("Check", key=f"{instance_id}_check"):
        if picked == step.top_symbol:
            st.success("Correct - the stack top IS the row.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"The stack top is `{step.top_symbol}` - that's the row.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed the stack top directly selects the table row.")


# --- 5.3.3: Lookahead Chooses the Column ----------------------------------------


def _render_column_from_lookahead(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📐 Lookahead Chooses the Column")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = trace.steps[2]
    st.markdown(f"Lookahead: `{step.lookahead_before}`")
    picked = st.selectbox("Which table COLUMN does this select?", sorted(_T.columns), key=f"{instance_id}_pick")
    if st.button("Check", key=f"{instance_id}_check"):
        if picked == step.lookahead_before:
            st.success("Correct - the lookahead IS the column.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"The lookahead is `{step.lookahead_before}` - that's the column.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed the lookahead directly selects the table column.")


# --- 5.3.4: Find the Cell --------------------------------------------------------


def _render_find_the_cell(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 Find the Cell")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    col = st.selectbox("Lookahead", sorted(_T.columns), key=f"{instance_id}_col")
    if st.button("Reveal M[nt, lookahead]", key=f"{instance_id}_reveal"):
        viz.render_table_lens(_T, nt, col)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Located a real table cell from a chosen row/column pair.")


# --- 5.3.5: Turn Cell Into Action ------------------------------------------------


def _render_cell_into_action(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚡ Turn Cell Into Action")
    cell = _T.cell("expression_tail", "PLUS")
    st.markdown(f"M[expression_tail, PLUS] = `{cell.productions[0].rhs_display()}`")
    picked = st.radio("What stack mutation follows?", [
        "Pop expression_tail, push (in reverse) expression_tail term PLUS",
        "Pop expression_tail, push (in reverse) PLUS term expression_tail",
    ], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("Pop expression_tail, push (in reverse) PLUS"):
            st.success("Correct - reversed RHS order puts PLUS on top, ready to be matched next.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"The production's RHS is {cell.productions[0].rhs_display()} - reverse THAT order for pushing.")
    if is_complete(instance_id):
        st.caption("✓ Converted a real table cell into its exact stack mutation.")


# --- 5.3.6: Same Lookahead, Different Top ---------------------------------------


def _render_same_lookahead_diff_top(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔁 Same Lookahead, Different Top")
    st.caption("Lookahead is fixed at INTEGER. Compare two different stack tops.")
    for nt in ("factor", "term"):
        cell = _T.cell(nt, "INTEGER")
        status = cell.status
        display = cell.productions[0].rhs_display() if cell.productions else "(empty)"
        st.markdown(f"M[{nt}, INTEGER] = {status} " + (f"→ `{display}`" if cell.productions else ""))
    picked = st.radio("Does the SAME lookahead always predict the same production?", ["Yes, lookahead alone determines it", "No - the row (stack top) matters just as much"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success("Correct - M[factor,INTEGER] and M[term,INTEGER] are different cells entirely.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Look at the two cells above - same column, different rows, different results.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed the lookahead alone never determines the action - the row matters too.")


# --- 5.3.7: Same Nonterminal, Different Lookahead --------------------------------


def _render_same_nt_diff_lookahead(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔀 Same Nonterminal, Different Lookahead")
    for la in ("INTEGER", "IDENTIFIER", "LPAREN"):
        cell = _T.cell("factor", la)
        st.markdown(f"M[factor, {la}] = `{cell.productions[0].rhs_display() if cell.productions else cell.status}`")
    picked = st.multiselect("Which of these three productions are actually DIFFERENT from each other?",
                             ["INTEGER", "IDENTIFIER", "LPAREN"], key=f"{instance_id}_pick")
    if picked:
        if set(picked) == {"INTEGER", "IDENTIFIER", "LPAREN"}:
            st.success("Correct - all three lookaheads select three genuinely different productions of factor.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Look again - all three of factor's productions have disjoint prediction sets.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed a single nonterminal can dispatch to different productions per lookahead.")


# --- 5.3.8: Prediction Lens ------------------------------------------------------


def _render_prediction_lens(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔍 Prediction Lens")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    candidates = _G.productions_for(nt)
    for p in candidates:
        cells_predicting = [col for col in _T.columns if p in _T.cell(nt, col).productions]
        st.markdown(f"- `{p.rhs_display()}` predicted by: {{{', '.join(sorted(cells_predicting))}}}")
    if st.button("I inspected this nonterminal's full prediction lens", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected the prediction lens for a real nonterminal.")


# --- 5.3.9: Undefined Cell Preview ----------------------------------------------


def _render_undefined_cell(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⬜ Undefined Cell Preview")
    st.caption("Some M[nt, lookahead] cells are EMPTY - a structural fact, not an error-recovery rule.")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    col = st.selectbox("Lookahead", sorted(_T.columns), key=f"{instance_id}_col")
    cell = _T.cell(nt, col)
    if st.button("Reveal", key=f"{instance_id}_reveal"):
        if cell.status == CELL_EMPTY:
            st.success(f"M[{nt}, {col}] is EMPTY - if the parser ever reaches this configuration, it would BLOCK (a real, deterministic failure state).")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.info(f"M[{nt}, {col}] is {cell.status} - not empty, keep searching.")
    if is_complete(instance_id):
        st.caption("✓ Located a real empty table cell and understood its consequence for parsing.")


# --- 5.3.10: Action Construction Challenge ---------------------------------------


def _render_action_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Action Construction Challenge")
    trace, tokens, terms = rt.cached_run(instance_id, "print(x + 4);")
    step = next(s for s in trace.steps if s.top_symbol == "term_tail")
    st.markdown(f"Stack top: `{step.top_symbol}`  Lookahead: `{step.lookahead_before}`")
    guess_action = st.radio("Action type?", ["EXPAND", "EPSILON"], key=f"{instance_id}_action", index=None)
    candidates = _G.productions_for("term_tail")
    prod_options = [f"{p.lhs} → {p.rhs_display()}" for p in candidates]
    guess_prod = st.selectbox("Which production fires?", prod_options, key=f"{instance_id}_prod")
    if guess_action and guess_prod:
        real = f"{step.selected_production.lhs} → {step.selected_production.rhs_display()}"
        if guess_action == step.action and guess_prod == real:
            st.success(f"Correct - {real}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real action: {step.action}, real production: {real}")
    if is_complete(instance_id):
        st.caption("✓ Constructed a complete table-driven action from scratch, validated against the real engine.")


# --- 5.3.11: Explain the Decision ------------------------------------------------


def _render_explain_decision(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗣️ Explain the Decision")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = next(s for s in trace.steps if s.top_symbol == "statement")
    explanation = st.text_area(
        f"Explain in your own words why M[statement, {step.lookahead_before}] selects `{step.selected_production.rhs_display()}`.",
        key=f"{instance_id}_explain",
    )
    if len(explanation.strip()) >= 20:
        st.success("Recorded - make sure your explanation names the actual lookahead and production above.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    elif explanation.strip():
        st.info("Write a bit more - reference the specific lookahead and production shown above.")
    if is_complete(instance_id):
        st.caption("✓ Explained a real table decision in your own words.")


# --- Sandbox 3: Prediction-to-Action Studio --------------------------------------


def _render_prediction_to_action_sandbox(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎛️ Prediction-to-Action Studio")
    st.caption("Choose ANY nonterminal + lookahead and watch the real Arc 4 table drive a real stack mutation - reusing the actual prediction machinery, never a duplicate.")
    nt = st.selectbox("Top symbol (nonterminal)", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    col = st.selectbox("Lookahead", sorted(_T.columns), key=f"{instance_id}_col")
    rest_of_stack = ("EOF",)  # a bounded, explicit context beneath the chosen symbol
    before_stack = rest_of_stack + (nt,)
    st.markdown("**Configuration before:**")
    viz.render_stack(before_stack)
    viz.render_table_lens(_T, nt, col)
    cell = _T.cell(nt, col)
    if cell.status == CELL_UNIQUE:
        prod = cell.productions[0]
        # Push the RHS in REVERSE order (Part 9): appending reversed(rhs)
        # one symbol at a time leaves rhs[0] on top, ready to be processed
        # next - exactly the real engine's own push convention.
        stack_list = list(rest_of_stack)
        for sym in reversed(prod.rhs):
            stack_list.append(sym)
        after_stack = tuple(stack_list)
        st.markdown("**Configuration after:**")
        viz.render_stack(after_stack)
        if st.button("I traced this real prediction-to-action mutation", key=f"{instance_id}_ack"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    else:
        st.info(f"M[{nt}, {col}] is {cell.status} - no single action to execute here.")
    if is_complete(instance_id):
        st.caption("✓ Bridged a real Arc 4 prediction directly into a real Arc 5 stack mutation.")
