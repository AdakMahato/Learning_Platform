"""Compiler Construction Arc 6's shared graphical rendering primitives -
the Parser Incident Room's panes (Parts 50-63 of the spec), reused by
every mission stage AND every Sandbox tool.

Same deliberate technology choice as Arc 5 (documented there, unchanged
here): plain Streamlit columns/`st.code`/`st.markdown` rather than
Plotly/Graphviz/SVG, since it keeps every rendered value independently
AppTest-assertable (Part 104/148's "test actual state changes, not just
render"), and because this codebase has no Graphviz dependency to
"materially improve" over what clear text panes already express (Part
64's "inspect existing dependencies first").

Every function takes REAL model objects (`ParserFailure`, `Diagnostic`,
`RecoveryOutcome`, ...) - never a hard-coded example value standing in for
real state (Part 116/198's central "the visualization must never lie"
principle).
"""

from __future__ import annotations

import streamlit as st

from components.compiler_construction.cc_arc6_diagnostic_model import ParserFailure, Diagnostic
from components.compiler_construction.cc_arc6_recovery_model import RecoveryOutcome, IncidentEntry
from components.compiler_construction.cc_arc6_incident_model import RunSheet, GenealogyEdge


def render_source_lens(source: str, failure: ParserFailure | None) -> None:
    """SOURCE LENS (Part 51): source text with an explicit, TEXTUAL
    failure-location label - never color-only."""
    st.markdown("**SOURCE LENS**")
    st.code(source, language=None)
    if failure is not None and failure.consumed_token is not None:
        tok = failure.consumed_token
        st.caption(f"FAILURE at line {tok.start.line}, column {tok.start.column}: lexeme `{tok.lexeme}`")
    elif failure is not None:
        st.caption(f"FAILURE at end of input (token index {failure.input_index})")


def render_token_runway(terminals: tuple[str, ...], failure: ParserFailure | None,
                          discarded_indices: frozenset[int] = frozenset()) -> None:
    """TOKEN RUNWAY (Part 52): explicit ORIGINAL/CURRENT/DISCARDED labels -
    never color-only encoding."""
    st.markdown("**TOKEN RUNWAY**")
    parts = []
    fail_idx = failure.input_index if failure is not None else -1
    for i, term in enumerate(terminals):
        if i in discarded_indices:
            parts.append(f"~~{term}~~ (DISCARDED)")
        elif i == fail_idx:
            parts.append(f"**[{term} ← FAILURE]**")
        else:
            parts.append(term)
    parts.append("**[EOF]**" if fail_idx >= len(terminals) else "EOF")
    st.markdown(" &nbsp; ".join(parts), unsafe_allow_html=True)


def render_failure_snapshot(failure: ParserFailure | None) -> None:
    """FAILURE SNAPSHOT (Part 53) - real captured state, or an explicit
    'no failure' statement, never a fabricated placeholder."""
    st.markdown("**FAILURE SNAPSHOT**")
    if failure is None:
        st.success("No failure - this program was natively accepted.")
        return
    st.error("NORMAL PARSER COULD NOT TAKE A LEGAL STEP")
    st.markdown(f"- failure kind: `{failure.failure_kind}`")
    st.markdown(f"- parser step: {failure.step_index}")
    st.markdown(f"- stack top: `{failure.top_symbol}`")
    st.markdown(f"- lookahead: `{failure.lookahead}`")
    st.markdown(f"- token index: {failure.input_index}")
    if failure.last_successful_step is not None:
        st.markdown(f"- last successful action: {failure.last_successful_step.action} {failure.last_successful_step.top_symbol}")


def render_expectation_radar(diagnostic: Diagnostic) -> None:
    """EXPECTATION RADAR (Part 54) - the expected set is ALWAYS rendered
    exactly as the real table-derived `evidence.expected` frozenset."""
    st.markdown("**EXPECTATION RADAR**")
    ev = diagnostic.evidence
    st.markdown(f"EXPECTED HERE: {', '.join(sorted(ev.expected)) if ev.expected else '(nothing)'}")
    st.markdown(f"ACTUAL: `{ev.unexpected}`")


def render_crash_site_stack(failure: ParserFailure | None) -> None:
    """CRASH-SITE STACK (Part 55): the real Arc 5 stack, top marked."""
    st.markdown("**CRASH-SITE STACK**")
    if failure is None:
        st.caption("(no crash)")
        return
    lines = []
    for i, sym in enumerate(reversed(failure.stack_before)):
        lines.append(f"{sym}" + ("  ← TOP" if i == 0 else ""))
    st.code("\n".join(lines), language=None)


def render_evidence_panel(diagnostic: Diagnostic) -> None:
    """DIAGNOSTIC EVIDENCE panel (Part 50 layout) - FACT vs HYPOTHESIS kept
    visually and structurally separate (Part 17's core requirement)."""
    st.markdown("**DIAGNOSTIC EVIDENCE**")
    ev = diagnostic.evidence
    st.markdown(f"OBSERVED (fact): unexpected `{ev.unexpected}`" + (f" at line {ev.location[0]}, column {ev.location[1]}" if ev.location else ""))
    st.markdown(f"EXPECTED (fact, from the real table): {', '.join(sorted(ev.expected)) if ev.expected else '(nothing)'}")
    st.markdown(f"CONTEXT (fact): `{ev.context}`")
    st.warning(f"HYPOTHESIS (a labeled guess, not a fact): {diagnostic.hypothesis.text}")


def render_recovery_route(incident: IncidentEntry, outcome: RecoveryOutcome) -> None:
    """RECOVERY ROUTE (Part 56) - shows every real step, never teleports:
    if N tokens were discarded, all N are listed."""
    st.markdown("**RECOVERY ROUTE**")
    st.markdown(f"FAIL → DIAGNOSE → STRATEGY ({outcome.strategy}) → ACTION → RESUME → CONTINUE")
    if outcome.discarded_tokens:
        st.markdown("Discarded tokens:")
        for t in outcome.discarded_tokens:
            st.caption(f"  - {t.terminal} (original index {t.original_index}): {t.reason}")
    if incident.candidates:
        viable = incident.viable_count
        if viable > 1:
            st.info(f"{viable} different phrase-level repairs each produced a VALID continuation. "
                    "The one used below was chosen by a fixed internal ordering for reproducibility - "
                    "NOT because it is the correct repair or matches what the programmer intended.")
        elif viable == 1:
            st.caption("Exactly one tested candidate produced a valid continuation. This is a tested recovery interpretation, not proof of programmer intent.")
        else:
            st.warning("No tested candidate produced a fully valid continuation.")
        with st.expander(f"All {len(incident.candidates)} tested candidates"):
            for k, c in enumerate(incident.candidates):
                mark = " (used for continuation)" if k == incident.selected_candidate else ""
                st.caption(f"{c.operation} {c.terminal or ''}: {c.result}{mark}")
    if outcome.virtual_tokens:
        st.markdown("Inserted virtual tokens:")
        for v in outcome.virtual_tokens:
            st.caption(f"  - VIRTUAL {v.token_type} at position {v.position}: {v.reason}")


def render_incident_timeline(outcome: RecoveryOutcome, selected_index: int) -> int:
    """INCIDENT TIMELINE (Part 57/171) - a clickable, STABLE checkpoint
    selector (integer-derived labels, never a regenerated ID)."""
    st.markdown("**INCIDENT TIMELINE**")
    if not outcome.incidents:
        st.caption("(no incidents)")
        return 0
    labels = [f"Incident {inc.index}: {inc.failure.failure_kind} ({inc.provenance})" for inc in outcome.incidents]
    idx = max(0, min(selected_index, len(labels) - 1))
    choice = st.select_slider("Select incident", options=labels, value=labels[idx], key=f"timeline_{id(outcome)}")
    return labels.index(choice)


def render_run_sheet(sheet: RunSheet) -> None:
    """INCIDENT DOSSIER / RUN SHEET (Part 78/170) - every field from real
    execution state."""
    st.markdown("**INCIDENT DOSSIER**")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tokens", sheet.token_count)
    c2.metric("Incidents", len(sheet.dossier))
    c3.metric("Discarded", sheet.discarded_count)
    c4.metric("Virtual", sheet.virtual_count)
    for entry in sheet.dossier:
        with st.container():
            st.markdown(f"**INCIDENT {entry.incident_index}** — provenance: `{entry.provenance}`")
            st.markdown(f"- LOCATION: {entry.location if entry.location else '(end of input)'}")
            st.markdown(f"- UNEXPECTED: `{entry.unexpected}`")
            st.markdown(f"- EXPECTED: {', '.join(sorted(entry.expected)) if entry.expected else '(nothing)'}")
            st.markdown(f"- TOP: `{entry.parser_top}`")
            st.markdown(f"- DIAGNOSIS: {entry.diagnosis}")
            st.markdown(f"- HYPOTHESIS: {entry.hypothesis}")
            st.markdown(f"- RECOVERY: {entry.recovery_strategy or '(none)'}")
    if sheet.native_accepted:
        st.success(f"Final status: {sheet.final_status} - original input was natively valid.")
    else:
        st.error(f"Final status: {sheet.final_status} - the ORIGINAL input contained a real syntax error. "
                 "Any successful continuation reflects a RECOVERY INTERPRETATION, not source validity.")


def render_genealogy(edges: tuple[GenealogyEdge, ...]) -> None:
    """INCIDENT GENEALOGY GRAPH (Part 45/63) - explicit edge labels."""
    st.markdown("**INCIDENT GENEALOGY**")
    if not edges:
        st.caption("(single incident - no genealogy relationships)")
        return
    for e in edges:
        arrow = "recovery consequence" if e.relation == "recovery_consequence" else "independent"
        st.markdown(f"INCIDENT {e.from_index} → ({arrow}) → INCIDENT {e.to_index}")
