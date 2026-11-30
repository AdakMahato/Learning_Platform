"""Compiler Construction Arc 5's shared graphical rendering primitives -
the "Parser Control Room" panes (Parts 13-24 of the spec) as reusable
functions every mission stage AND every Sandbox tool calls, so the same
real parser state is always rendered the same graphical way.

Deliberate technology choice (documented honestly, per Part 34's "document
the reason"): these primitives use plain Streamlit columns/`st.code`/
`st.markdown` rather than Plotly/Graphviz/SVG. Graphviz is not an
installed dependency (Part 34 step 1: "inspect existing requirements" -
it isn't there, and adding a new rendering dependency for a control-room
layout that boxes/arrows/labels can already express cleanly does not meet
the "materially improve the result" bar). Plotly IS available but its
figures are opaque to Streamlit's AppTest inspection (Part 47's mandate to
assert actual state changes, not just "no exception") - text/markdown/code
panes keep every rendered value independently assertable in tests, which
this arc's whole QA strategy depends on (Part 68: automated evidence
carries the QA burden, not browser screenshots). This mirrors the exact
precedent already set by `cc_arc3_tree_explorer._render_tree_text` (an
ASCII/box-drawing tree, not a graph library) for the same reason.

Every function here takes REAL model objects (`ParserStep`, `ParserTrace`,
`PredictiveTable`, `TreeNode`, ...) and renders exactly what they contain -
never a hard-coded example value standing in for the real state.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components.compiler_construction.cc_arc3_grammar_model import Grammar
from components.compiler_construction import cc_arc3_tree_model as tm
from components.compiler_construction.cc_arc4_grammar_model import EOF
from components.compiler_construction.cc_arc4_prediction_model import PredictiveTable, CELL_EMPTY, CELL_UNIQUE, CELL_CONFLICT
from components.compiler_construction.cc_arc5_parser_model import ParserStep, ParserTrace, ACTION_EXPAND, ACTION_MATCH, ACTION_EPSILON, ACTION_ACCEPT, ACTION_ERROR
from components.compiler_construction.cc_arc5_recursive_descent_model import RecursiveDescentTrace, EVENT_CALL, EVENT_MATCH as RD_MATCH, EVENT_EXPAND as RD_EXPAND, EVENT_EPSILON as RD_EPSILON, EVENT_RETURN, EVENT_ACCEPT as RD_ACCEPT

_ACTION_BADGE = {
    ACTION_EXPAND: "🔷 EXPAND", ACTION_MATCH: "✅ MATCH", ACTION_EPSILON: "🌀 EPSILON",
    ACTION_ACCEPT: "🏁 ACCEPT", ACTION_ERROR: "🛑 ERROR",
}


def render_stack(stack: tuple[str, ...], caption: str = "STACK") -> None:
    """Left pane: the stack, TOP first (readable top-to-bottom), with the
    top symbol clearly marked - never a bare comma-joined string."""
    st.markdown(f"**{caption}** (top → bottom)")
    if not stack:
        st.code("(empty)", language=None)
        return
    lines = []
    for i, sym in enumerate(reversed(stack)):
        marker = "  ← TOP" if i == 0 else ""
        lines.append(f"{sym}{marker}")
    st.code("\n".join(lines), language=None)
    st.caption(f"Depth: {len(stack)}")


def render_token_runway(terminals: tuple[str, ...], input_index: int, tokens: tuple[Any, ...] | None = None) -> None:
    """Center pane: consumed / lookahead / remaining tokens, explicit
    labels (never color-only encoding, per Part 14)."""
    st.markdown("**TOKEN RUNWAY**")
    parts = []
    for i, term in enumerate(terminals):
        if i < input_index:
            parts.append(f"~~{term}~~")
        elif i == input_index:
            parts.append(f"**[{term}]** ←LOOKAHEAD")
        else:
            parts.append(term)
    parts.append("**[EOF]**" if input_index >= len(terminals) else "EOF")
    st.markdown(" &nbsp; ".join(parts), unsafe_allow_html=True)
    st.caption(f"{min(input_index, len(terminals))} / {len(terminals)} tokens consumed")
    if tokens is not None and 0 <= input_index < len(tokens):
        tok = tokens[input_index]
        st.caption(f"Current lexeme: `{tok.lexeme}` at line {tok.start.line}, column {tok.start.column}")


def render_table_lens(table: PredictiveTable, nonterminal: str, lookahead: str) -> None:
    """Right pane: the ACTUAL table cell being consulted - never a fake/
    static mapping (Part 18's explicit requirement)."""
    st.markdown("**PREDICTION-TABLE LENS**")
    st.markdown(f"row = `{nonterminal}` &nbsp;&nbsp; column = `{lookahead}`", unsafe_allow_html=True)
    cell = table.cell(nonterminal, lookahead)
    if cell.status == CELL_EMPTY:
        st.error(f"M[{nonterminal}, {lookahead}] = EMPTY")
    elif cell.status == CELL_UNIQUE:
        st.success(f"M[{nonterminal}, {lookahead}] = {cell.productions[0].lhs} → {cell.productions[0].rhs_display()}")
    else:
        st.warning(f"M[{nonterminal}, {lookahead}] = CONFLICT: " + " | ".join(p.rhs_display() for p in cell.productions))


def render_action_footer(step: ParserStep) -> None:
    """Footer: current action, step number, and WHY (Part 13's requirement
    that the explanation identify the exact cause)."""
    badge = _ACTION_BADGE.get(step.action, step.action)
    st.markdown(f"**STEP {step.step_index}** | {badge}")
    st.markdown(f"TOP: `{step.top_symbol}`  |  LOOKAHEAD: `{step.lookahead_before}`")
    st.caption(step.message)


def render_invariant_monitor(step: ParserStep) -> None:
    """Part 21: show REAL checks derived from the step's own recorded
    fields - never a hard-coded checkmark."""
    st.markdown("**INVARIANT MONITOR**")
    if not step.invariants:
        st.caption("(no invariant checks apply to this action)")
        return
    for name, ok in step.invariants.items():
        label = name.replace("_", " ")
        if ok:
            st.markdown(f"✓ {label}")
        else:
            st.markdown(f"✗ **{label}** — VIOLATED")


def render_stack_mutation(step: ParserStep) -> None:
    """Signature visualization #3 (Part 16): BEFORE / ACTION / AFTER."""
    st.markdown("**STACK MUTATION**")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("_BEFORE_")
        render_stack(step.stack_before, caption="")
    with col2:
        st.markdown("_AFTER_")
        render_stack(step.stack_after, caption="")
    if step.selected_production is not None:
        st.markdown(f"**Action:** `{step.selected_production.lhs} → {step.selected_production.rhs_display()}`")
    elif step.consumed_terminal is not None:
        st.markdown(f"**Action:** matched `{step.consumed_terminal}`")
    if step.action == ACTION_EPSILON:
        st.info("ε — input UNCHANGED (no token consumed).")
    elif step.action == ACTION_MATCH:
        st.info("Input ADVANCED by one token.")
    else:
        st.caption("Input unchanged.")


def render_configuration_timeline(trace: ParserTrace, selected_index: int, key_prefix: str) -> int:
    """Signature visualization #2 (Part 15): a clickable checkpoint
    timeline. Uses `st.select_slider` with STABLE integer-derived labels
    (never a regenerated ID embedded in the option label - Part 12/37's
    hard requirement) so the widget's identity survives reruns."""
    if not trace.steps:
        st.caption("(no steps to replay)")
        return 0
    labels = [f"Step {s.step_index}: {s.action}" for s in trace.steps]
    idx = max(0, min(selected_index, len(labels) - 1))
    choice = st.select_slider("Trace checkpoint", options=labels, value=labels[idx], key=f"{key_prefix}_timeline")
    return labels.index(choice)


def render_tree_pane(root: tm.TreeNode | None) -> None:
    """Bottom pane: the real parse tree/frontier (Part 20), reusing Arc 3's
    own box-drawing tree text renderer - never a decorative diagram."""
    st.markdown("**PARSE TREE**")
    if root is None:
        st.caption("(no tree yet)")
        return
    from components.compiler_construction.cc_arc3_tree_explorer import _render_tree_text
    st.code("\n".join(_render_tree_text(root)), language=None)


def render_run_report(report) -> None:
    """Signature visualization #11 (Part 24) - a structured report from
    actual execution state."""
    st.markdown("**PARSER RUN REPORT**")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tokens", report.token_count)
    c2.metric("Total steps", report.total_steps)
    c3.metric("Max stack depth", report.max_stack_depth)
    c4.metric("Status", report.status)
    st.markdown(
        f"EXPAND: {report.expand_count}  |  MATCH: {report.match_count}  |  EPSILON: {report.epsilon_count}"
    )
    if report.accepted:
        st.success(f"ACCEPTED - final stack {report.final_stack}, final input position {report.final_input_index}.")
    else:
        st.error(f"NOT accepted ({report.status}) - final stack {report.final_stack}, final input position {report.final_input_index}.")


def render_recursive_descent_mirror(rd_trace: RecursiveDescentTrace, selected_call_stack_depth: int | None = None) -> None:
    """Signature visualization #10 (Part 23): the recursive-descent call
    stack, side by side with its own real events - never a copy of the
    table-driven trace relabeled."""
    st.markdown("**RECURSIVE-DESCENT CALL STACK**")
    if not rd_trace.events:
        st.caption("(no events)")
        return
    last_call = next((e for e in reversed(rd_trace.events) if e.event == EVENT_CALL), None)
    if last_call is not None:
        lines = [f"{name}()" for name in last_call.call_stack]
        lines[-1] += "  ← current frame"
        st.code("\n".join(reversed(lines)), language=None)
    for e in rd_trace.events[-6:]:
        badge = {
            EVENT_CALL: "📞 CALL", RD_MATCH: "✅ MATCH", RD_EXPAND: "🔷 BRANCH",
            RD_EPSILON: "🌀 ε-RETURN", EVENT_RETURN: "↩ RETURN", RD_ACCEPT: "🏁 ACCEPT",
        }.get(e.event, e.event)
        st.caption(f"{badge}: {e.message}")


def epsilon_marker() -> None:
    """Signature visualization #6 (Part 19): an explicit, unmistakable
    marker that epsilon consumes no input - directly attacks the
    'epsilon is an invisible token' misconception."""
    st.warning("ε — **no input consumed**. The stack changes; the token runway does not move.")
