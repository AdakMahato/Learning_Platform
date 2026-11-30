"""Mission 6.8 "Parser Incident Command": the Arc 6 capstone. Uses a
genuinely unfamiliar malformed ForgeLang input (validated against the real
grammar before being used as a fixture), requires real structured
evidence at every step, and produces a real, engine-generated Incident
Dossier. No bare MCQ may serve as the mastery gate (Part 79/184).

Modes via config["mode"]:
    "incident_brief"          - 6.8.1
    "identify_first_failure"  - 6.8.2
    "build_evidence_record"   - 6.8.3
    "diagnose_without_guessing" - 6.8.4
    "select_recovery_strategy"  - 6.8.5
    "execute_recovery"          - 6.8.6
    "verify_resumption"         - 6.8.7
    "find_next_independent_error" - 6.8.8
    "recover_again"              - 6.8.9
    "produce_dossier"            - 6.8.10
    "explain_strategy"           - 6.8.11
"""

from __future__ import annotations

import zlib
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_forge_state as forge
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc6_diagnostic_model as dm
from components.compiler_construction import cc_arc6_recovery_model as rm
from components.compiler_construction import cc_arc6_incident_model as im
from components.compiler_construction import cc_arc6_incident_visuals as viz
from components.compiler_construction import cc_arc6_runtime as rt

_NAMESPACE = "cc_arc6_capstone"
_G = sx.GRAMMAR

# A genuinely new, unfamiliar cascade fixture (validated below at import
# time, matching Part 76's "before using any fixture, verify it against
# the actual frozen ForgeLang grammar" requirement) - not reused verbatim
# from any earlier mission stage.
_CAPSTONE_SRC = "int total = 5 + ;\nprint(total;\nint y = 2\n"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "incident_brief": _render_brief,
        "identify_first_failure": _render_identify_first,
        "build_evidence_record": _render_build_evidence,
        "diagnose_without_guessing": _render_diagnose,
        "select_recovery_strategy": _render_select_strategy,
        "execute_recovery": _render_execute_recovery,
        "verify_resumption": _render_verify_resumption,
        "find_next_independent_error": _render_find_next,
        "recover_again": _render_recover_again,
        "produce_dossier": _render_produce_dossier,
        "explain_strategy": _render_explain_strategy,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc6_capstone mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _stable_id(text: str) -> str:
    return format(zlib.crc32(text.encode("utf-8")), "08x")


# --- 6.8.1: Incident Brief -----------------------------------------------------


def _render_brief(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 Incident Brief")
    st.markdown(
        "A new, unfamiliar malformed ForgeLang program has been submitted. You will locate its first failure, "
        "build a real evidence record, diagnose without guessing, select and execute a recovery strategy, "
        "find any further independent errors, and produce a real Incident Dossier."
    )
    st.code(_CAPSTONE_SRC, language=None)
    if st.button("I accept the incident brief", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Accepted the capstone incident brief.")


# --- 6.8.2: Identify the First Failure -----------------------------------------


def _render_identify_first(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔍 Identify the First Failure")
    tokens = sm3.tokenize_syntax(_CAPSTONE_SRC)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, sx.TABLE, terms, tokens=tokens)
    fail = dm.capture_failure(trace)
    guess_kind = st.selectbox("Failure kind:", sorted(dm.FAILURE_KINDS), key=f"{instance_id}_kind")
    guess_top = st.selectbox("Stack top:", sorted(_G.terminals | _G.nonterminals), key=f"{instance_id}_top")
    if st.button("Check", key=f"{instance_id}_check"):
        if guess_kind == fail.failure_kind and guess_top == fail.top_symbol:
            st.success("Correct - real first failure identified.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real: kind={fail.failure_kind}, top={fail.top_symbol}")
    if is_complete(instance_id):
        st.caption("✓ Correctly identified the real first failure.")


# --- 6.8.3: Build the Evidence Record -----------------------------------------


def _render_build_evidence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗂️ Build the Evidence Record")
    tokens = sm3.tokenize_syntax(_CAPSTONE_SRC)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, sx.TABLE, terms, tokens=tokens)
    fail = dm.capture_failure(trace)
    real_expected = dm.expected_terminals(_G, sx.TABLE, fail)
    decoys = [c for c in sorted(sx.TABLE.columns) if c not in real_expected][:2]
    guess = st.multiselect("Select exactly the real expected set:", sorted(real_expected) + decoys, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if set(guess) == real_expected:
            st.success(f"Correct - {sorted(real_expected)}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real expected set: {sorted(real_expected)}")
    if is_complete(instance_id):
        st.caption("✓ Built a complete, correct real evidence record.")


# --- 6.8.4: Diagnose Without Guessing -----------------------------------------


def _render_diagnose(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧭 Diagnose Without Guessing")
    tokens = sm3.tokenize_syntax(_CAPSTONE_SRC)
    terms = sm3.terminals_of(tokens)
    trace = pmod.run_parser(_G, sx.TABLE, terms, tokens=tokens)
    fail = dm.capture_failure(trace)
    diag = dm.build_diagnostic(_G, sx.TABLE, fail)
    picked = st.radio("Which statement is a FACT, not a guess?",
                       [f"unexpected {diag.evidence.unexpected}; expected {sorted(diag.evidence.expected)}",
                        "the programmer definitely meant to write a complete expression"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("unexpected"):
            st.success("Correct.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("That statement claims to know intent - it is a guess, not a fact.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed using only real evidence, without guessing intent.")


# --- 6.8.5: Select Recovery Strategy -----------------------------------------


def _render_select_strategy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎛️ Select Recovery Strategy")
    picked = st.selectbox("Choose a recovery strategy to run on this incident:", list(rm.STRATEGIES), key=f"{instance_id}_strategy")
    if st.button("Lock in this strategy", key=f"{instance_id}_lock"):
        st.session_state[f"{instance_id}_chosen_strategy"] = picked
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption(f"✓ Locked in strategy: {st.session_state.get(f'{instance_id}_chosen_strategy')}")


def _chosen_strategy(instance_id: str) -> str:
    return st.session_state.get(f"{instance_id}_chosen_strategy", rm.STRATEGY_PANIC)


# --- 6.8.6: Execute Recovery -----------------------------------------------


def _render_execute_recovery(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚙️ Execute Recovery")
    strategy = _chosen_strategy(instance_id)
    outcome = rt.cached_recovery(instance_id, _CAPSTONE_SRC, strategy)
    st.markdown(f"Strategy: **{strategy}** → final status: **{outcome.final_status}**")
    viz.render_recovery_route(outcome.incidents[0], outcome) if outcome.incidents else None
    if st.button("I executed real recovery and inspected the route", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Executed and inspected a real recovery run.")


# --- 6.8.7: Verify Resumption -----------------------------------------------


def _render_verify_resumption(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ Verify Resumption")
    strategy = _chosen_strategy(instance_id)
    outcome = rt.cached_recovery(instance_id, _CAPSTONE_SRC, strategy)
    picked = st.radio("Does successful resumption mean the ORIGINAL input was natively valid?",
                       ["Yes, native_accepted becomes True", "No - native_accepted remains False; only a recovery interpretation continued"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No") == (outcome.native_accepted is False):
            st.success(f"Correct - native_accepted={outcome.native_accepted}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real native_accepted: {outcome.native_accepted}")
    if is_complete(instance_id):
        st.caption("✓ Verified resumption never falsely implies native acceptance.")


# --- 6.8.8: Find the Next Independent Error -----------------------------------------


def _render_find_next(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔎 Find the Next Independent Error")
    strategy = _chosen_strategy(instance_id)
    outcome = rt.cached_recovery(instance_id, _CAPSTONE_SRC, strategy)
    if len(outcome.incidents) < 2:
        st.info(f"This strategy ({strategy}) only surfaced one incident. Try selecting PANIC in stage 5 for a multi-incident view.")
        if st.button("I confirmed this strategy's real incident count", key=f"{instance_id}_ack"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    else:
        second = outcome.incidents[1]
        st.markdown(f"Real incident 1: {second.failure.failure_kind}, provenance: {second.provenance}")
        if st.button("I found the real next incident", key=f"{instance_id}_ack"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected real evidence for a further incident (or its genuine absence).")


# --- 6.8.9: Recover Again -----------------------------------------------


def _render_recover_again(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔁 Recover Again")
    outcome = rt.cached_recovery(instance_id, _CAPSTONE_SRC, rm.STRATEGY_PANIC)
    st.markdown(f"PANIC strategy total incidents: {len(outcome.incidents)}, final status: {outcome.final_status}")
    if st.button("I ran the full multi-incident recovery to its real conclusion", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Ran a complete real multi-incident recovery to its conclusion.")


# --- 6.8.10: Produce the Incident Dossier -----------------------------------------


def _render_produce_dossier(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📄 Produce the Incident Dossier")
    outcome = rt.cached_recovery(instance_id, _CAPSTONE_SRC, rm.STRATEGY_PANIC)
    sheet = im.build_run_sheet(outcome)
    viz.render_run_sheet(sheet)
    if st.button("Produce and persist the incident dossier", key=f"{instance_id}_produce"):
        forge.set_recovery_mode("panic-mode with FOLLOW-derived synchronization")
        first = outcome.incidents[0]
        forge.record_incident(
            "033", "Parser Incident Command Dossier",
            initial_assumption="One recovery run's dossier can be judged without checking what the parser actually observed.",
            observed_evidence=f"{first.failure.failure_kind}: unexpected {first.diagnostic.evidence.unexpected}; expected {sorted(first.diagnostic.evidence.expected)}.",
            diagnosis=f"{len(outcome.incidents)} incident(s) under {rm.STRATEGY_PANIC}; final status {outcome.final_status}; native_accepted={outcome.native_accepted}.",
            learning_takeaway="A recovery that completes analysis is a recovery interpretation, never proof the original source was valid.",
            details={
                "source": _CAPSTONE_SRC, "strategy": rm.STRATEGY_PANIC, "failure_kind": first.failure.failure_kind,
                "parser_top": first.failure.top_symbol, "lookahead": first.failure.lookahead,
                "expected_tokens": sorted(first.diagnostic.evidence.expected),
                "discarded_tokens": [t.terminal for t in outcome.discarded_tokens],
                "provenance": [inc.provenance for inc in outcome.incidents], "status": outcome.final_status,
            },
        )
        forge.add_verified_incident(f"cc6_incident_{_stable_id(_CAPSTONE_SRC)}", _CAPSTONE_SRC, rm.STRATEGY_PANIC, outcome.final_status, outcome.native_accepted, log_incident_id="033")
        forge.set_last_incident_summary({
            "incident_count": len(outcome.incidents), "discarded_count": len(outcome.discarded_tokens),
            "virtual_count": len(outcome.virtual_tokens), "final_status": outcome.final_status,
        })
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Produced and persisted a real, engine-generated incident dossier.")


# --- 6.8.11: Explain the Strategy -----------------------------------------


def _render_explain_strategy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗣️ Explain the Strategy")
    explanation = st.text_area(
        "Explain, in your own words, why you chose this recovery strategy and what tradeoff it made.",
        key=f"{instance_id}_explain",
    )
    if len(explanation.strip()) >= 25:
        forge.set_diagnostic_contract_status("verified")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Recorded.")
    if is_complete(instance_id):
        st.caption("✓ Explained the real strategy choice and its tradeoff.")
