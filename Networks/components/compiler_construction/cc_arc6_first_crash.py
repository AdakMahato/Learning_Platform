"""Mission 6.1 "The First Crash": creating the need for diagnostics - a
real valid run, a real failure, freezing the crash, and separating parser
evidence from a judgment about the source.

Modes via config["mode"]:
    "a_program_that_works"       - 6.1.1
    "something_changed"          - 6.1.2
    "freeze_the_crash"           - 6.1.3
    "not_the_program_is_wrong"   - 6.1.4
    "what_did_parser_see"        - 6.1.5
    "the_incident_record"        - 6.1.6
    "locate_the_failure"         - 6.1.7
    "last_known_good_state"      - 6.1.8
    "evidence_before_interpretation" - 6.1.9
    "can_we_continue"            - 6.1.10
    "why_failure_is_not_the_end" - 6.1.11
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
from components.compiler_construction import cc_arc6_recovery_model as rm
from components.compiler_construction import cc_arc6_incident_model as im
from components.compiler_construction import cc_arc6_runtime as rt

_NAMESPACE = "cc_arc6_first_crash"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "a_program_that_works": _render_works,
        "something_changed": _render_something_changed,
        "freeze_the_crash": _render_freeze_crash,
        "not_the_program_is_wrong": _render_not_wrong,
        "what_did_parser_see": _render_what_did_see,
        "the_incident_record": _render_incident_record,
        "locate_the_failure": _render_locate_failure,
        "last_known_good_state": _render_last_good,
        "evidence_before_interpretation": _render_evidence_first,
        "can_we_continue": _render_can_we_continue,
        "why_failure_is_not_the_end": _render_why_not_end,
        "incident_room_sandbox": _render_incident_room_sandbox,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc6_first_crash mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


_MALFORMED = "print(2;"


def _malformed_failure():
    tokens = sm3.tokenize_syntax(_MALFORMED)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, sx.TABLE, terms, tokens=tokens)
    return dm.capture_failure(trace), terms, tokens, trace


# --- 6.1.1: A Program That Works --------------------------------------------


def _render_works(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ A Program That Works")
    tokens = sm3.tokenize_syntax("print(2);")
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, sx.TABLE, terms, tokens=tokens)
    viz.render_failure_snapshot(dm.capture_failure(trace))
    if st.button("I confirmed this real program is accepted with no failure", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed a valid real ForgeLang program produces no failure.")


# --- 6.1.2: Something Changed ------------------------------------------------


def _render_something_changed(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💥 Something Changed")
    st.caption(f"`{_MALFORMED}` - one character removed from a program that worked.")
    fail, terms, tokens, trace = _malformed_failure()
    viz.render_failure_snapshot(fail)
    if st.button("I observed a real parser failure", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Observed a real, genuine parser failure.")


# --- 6.1.3: Freeze the Crash --------------------------------------------------


def _render_freeze_crash(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧊 Freeze the Crash")
    fail, terms, tokens, trace = _malformed_failure()
    viz.render_source_lens(_MALFORMED, fail)
    viz.render_crash_site_stack(fail)
    if st.button("I froze and inspected the exact crash state", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Froze and inspected a real crash snapshot.")


# --- 6.1.4: Not "The Program Is Wrong" ----------------------------------------


def _render_not_wrong(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚫 Not \"The Program Is Wrong\"")
    fail, terms, tokens, trace = _malformed_failure()
    st.markdown(f"A casual judgment: *\"this program is wrong.\"* The parser's actual evidence:")
    st.markdown(f"- stack top: `{fail.top_symbol}`  - lookahead: `{fail.lookahead}`")
    picked = st.radio(
        "Which statement is an actual FACT the parser observed, vs a vague judgment?",
        ["\"The program is wrong.\"", f"\"The parser expected {fail.top_symbol} but found {fail.lookahead}.\""],
        key=f"{instance_id}_pick", index=None,
    )
    if picked:
        if picked.startswith(f"\"The parser expected"):
            st.success("Correct - this is a specific, evidence-backed fact, not a vague judgment.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("\"The program is wrong\" carries no evidence - it doesn't say what specifically failed.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished a vague source judgment from specific parser evidence.")


# --- 6.1.5: What Did the Parser Actually See? ---------------------------------


def _render_what_did_see(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 👁️ What Did the Parser Actually See?")
    fail, terms, tokens, trace = _malformed_failure()
    top_guess = st.selectbox("Stack top at failure:", sorted(_G.terminals | _G.nonterminals), key=f"{instance_id}_top")
    la_guess = st.selectbox("Lookahead at failure:", sorted(sx.TABLE.columns), key=f"{instance_id}_la")
    pos_guess = st.number_input("Token index at failure:", min_value=0, max_value=len(terms), step=1, key=f"{instance_id}_pos")
    if st.button("Check", key=f"{instance_id}_check"):
        if top_guess == fail.top_symbol and la_guess == fail.lookahead and int(pos_guess) == fail.input_index:
            st.success("Correct - all three match the real captured failure state.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real values: top={fail.top_symbol}, lookahead={fail.lookahead}, index={fail.input_index}")
    if is_complete(instance_id):
        st.caption("✓ Correctly read the real parser state at the moment of failure.")


# --- 6.1.6: The Incident Record -----------------------------------------------


def _render_incident_record(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 The Incident Record")
    fail, terms, tokens, trace = _malformed_failure()
    diag = dm.build_diagnostic(_G, sx.TABLE, fail)
    viz.render_evidence_panel(diag)
    if st.button("I constructed the structured incident record", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Constructed a real, structured incident record.")


# --- 6.1.7: Locate the Failure ------------------------------------------------


def _render_locate_failure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📍 Locate the Failure")
    fail, terms, tokens, trace = _malformed_failure()
    labels = [f"index {i}: {t}" for i, t in enumerate(terms)] + [f"index {len(terms)}: EOF"]
    picked = st.selectbox("Which token index is the failure point?", labels, key=f"{instance_id}_pick")
    if st.button("Check", key=f"{instance_id}_check"):
        real_label = labels[fail.input_index] if fail.input_index < len(labels) else labels[-1]
        if picked == real_label:
            st.success(f"Correct - {real_label}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real failure point: {real_label}")
    if is_complete(instance_id):
        st.caption("✓ Precisely located the real failure token/span.")


# --- 6.1.8: Last Known Good State ---------------------------------------------


def _render_last_good(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⏮️ Last Known Good State")
    fail, terms, tokens, trace = _malformed_failure()
    if fail.last_successful_step:
        s = fail.last_successful_step
        st.markdown(f"Last successful action: **{s.action}** on `{s.top_symbol}` (step {s.step_index})")
    picked = st.radio("Is there a real trace checkpoint immediately BEFORE the failure?",
                       ["No, the failure is the very first thing that happens", "Yes, there was at least one real successful step before it"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("Yes") == (fail.last_successful_step is not None):
            st.success("Correct.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Check the real trace - inspect whether a successful step precedes the failure.")
    if is_complete(instance_id):
        st.caption("✓ Inspected the real last-known-good checkpoint before the failure.")


# --- 6.1.9: Evidence Before Interpretation ------------------------------------


_CLASSIFY_ITEMS = [
    ("The parser's lookahead was SEMICOLON.", "FACT"),
    ("The parser expected RPAREN here.", "FACT"),
    ("The programmer probably forgot a closing parenthesis.", "HYPOTHESIS"),
    ("One possible recovery is to insert a virtual RPAREN.", "HYPOTHESIS"),
]


def _render_evidence_first(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Evidence Before Interpretation")
    st.caption("Classify each statement as an observed FACT or a labeled HYPOTHESIS.")
    guesses = []
    for i, (text, _) in enumerate(_CLASSIFY_ITEMS):
        guesses.append(st.radio(text, ["FACT", "HYPOTHESIS"], key=f"{instance_id}_item_{i}", index=None))
    if st.button("Check my classification", key=f"{instance_id}_check"):
        real = [c for _, c in _CLASSIFY_ITEMS]
        if guesses == real:
            st.success("Correct on all four.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("At least one classification is wrong - facts come from real parser state; hypotheses are labeled guesses.")
    if is_complete(instance_id):
        st.caption("✓ Correctly separated observed facts from labeled hypotheses.")


# --- 6.1.10: Can We Continue? -------------------------------------------------


def _render_can_we_continue(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ❓ Can We Continue?")
    st.markdown("The parser stopped. Nothing forces it to stop FOREVER - but continuing requires a deliberate recovery decision.")
    if st.button("I recognize this introduces the recovery problem", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Recognized that continuing past a failure requires a real recovery decision.")


# --- 6.1.11: Why Failure Is Not the End ---------------------------------------


def _render_why_not_end(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌅 Why Failure Is Not the End")
    picked = st.radio(
        "Stopping at the first error vs. attempting recovery - which is 'wrong'?",
        ["Stopping is always wrong", "Recovering is always wrong", "Neither - both are legitimate strategies with different tradeoffs"],
        key=f"{instance_id}_pick", index=None,
    )
    if picked:
        if picked.startswith("Neither"):
            st.success("Correct - stopping and recovering are both legitimate engineering choices, not right/wrong answers.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Neither stopping nor recovering is inherently wrong - they trade off differently.")
    if is_complete(instance_id):
        st.caption("✓ Recognized stop-at-first-error as a legitimate baseline, not an inferior choice.")


# --- Sandbox 1: Parser Incident Room -------------------------------------------


_SANDBOX_PROGRAMS = [
    "print(2;", "int x = 3", "print(2));", "int x = 3 + ;", "print(3 *);",
    "int x = 3\nprint(x);", "int x = 3\nprint(x;\nx = + 4;",
]


def _render_incident_room_sandbox(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚨 Parser Incident Room")
    st.caption("Pick any real malformed ForgeLang program and choose a strategy - every pane reflects real, synchronized recovery state.")
    src = st.selectbox("ForgeLang program", _SANDBOX_PROGRAMS, key=f"{instance_id}_src")
    strategy = st.selectbox("Strategy", list(rm.STRATEGIES), key=f"{instance_id}_strategy")
    outcome = rt.cached_recovery(instance_id, src, strategy)

    if not outcome.incidents:
        st.success("This program is natively accepted - no incident to inspect.")
        return

    pos_key = f"{instance_id}_pos_{src}_{strategy}"
    pos = st.session_state.get(pos_key, 0)
    new_pos = viz.render_incident_timeline(outcome, pos)
    if new_pos != pos:
        st.session_state[pos_key] = new_pos
        pos = new_pos
    incident = outcome.incidents[pos]

    col1, col2, col3 = st.columns(3)
    with col1:
        viz.render_source_lens(src, incident.failure)
    with col2:
        discarded_idx = frozenset(t.original_index for t in outcome.discarded_tokens)
        viz.render_token_runway(outcome.terminals, incident.failure, discarded_idx)
    with col3:
        viz.render_failure_snapshot(incident.failure)
    viz.render_evidence_panel(incident.diagnostic)
    viz.render_recovery_route(incident, outcome)
    sheet = im.build_run_sheet(outcome)
    viz.render_genealogy(sheet.genealogy)
    if st.button("I explored the full real Parser Incident Room", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
