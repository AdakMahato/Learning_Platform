"""Mission 5.5 "One Parse, One Trace": executing a complete predictive
parse and reasoning from its real trace - checkpoint replay, missing-step
reconstruction, impossible-trace detection, a real run report, and a
transfer run on an unseen valid input.

Modes via config["mode"]:
    "first_full_run"        - 5.5.1
    "freeze_the_trace"      - 5.5.2
    "predict_before_reveal" - 5.5.3
    "missing_step"          - 5.5.4
    "stack_input_sync"      - 5.5.5
    "count_what_changes"    - 5.5.6
    "find_first_epsilon"    - 5.5.7
    "explain_table_lookup"  - 5.5.8
    "impossible_trace"      - 5.5.9
    "run_report"            - 5.5.10
    "transfer_run"          - 5.5.11
"""

from __future__ import annotations

import dataclasses
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc5_trace_model as trm
from components.compiler_construction import cc_arc5_parser_visuals as viz
from components.compiler_construction import cc_arc5_runtime as rt

_NAMESPACE = "cc_arc5_one_trace"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "first_full_run": _render_first_full_run,
        "freeze_the_trace": _render_freeze_the_trace,
        "predict_before_reveal": _render_predict_before_reveal,
        "missing_step": _render_missing_step,
        "stack_input_sync": _render_stack_input_sync,
        "count_what_changes": _render_count_what_changes,
        "find_first_epsilon": _render_find_first_epsilon,
        "explain_table_lookup": _render_explain_table_lookup,
        "impossible_trace": _render_impossible_trace,
        "run_report": _render_run_report,
        "transfer_run": _render_transfer_run,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc5_one_trace mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


_CANONICAL = "int x = 3 + 4 * 2;"


# --- 5.5.1: First Full Run -------------------------------------------------------


def _render_first_full_run(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown(f"#### 🚀 First Full Run: `{_CANONICAL}`")
    trace, tokens, terms = rt.cached_run(instance_id, _CANONICAL)
    for step in trace.steps:
        st.caption(f"{step.step_index}. {step.action} {step.top_symbol}" + (f" → {step.selected_production.rhs_display()}" if step.selected_production else ""))
    if trace.accepted and st.button("I watched the full run to acceptance", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched a complete real predictive parse.")


# --- 5.5.2: Freeze the Trace -----------------------------------------------------


def _render_freeze_the_trace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧊 Freeze the Trace")
    trace, tokens, terms = rt.cached_run(instance_id, _CANONICAL)
    idx = trm.checkpoint_at(trace, len(trace.steps) // 2 - 1)
    st.markdown(f"Checkpoint: step {idx.step_index}, action {idx.action}, stack `{' '.join(idx.stack)}`, input {idx.input_index}/{idx.total_tokens}")
    if st.button("I froze and inspected this exact checkpoint", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Froze and inspected a real mid-run checkpoint.")


# --- 5.5.3: Predict Before Reveal ------------------------------------------------


def _render_predict_before_reveal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Predict Before Reveal")
    trace, tokens, terms = rt.cached_run(instance_id, _CANONICAL)
    step = trace.steps[8]
    prev = trace.steps[7]
    st.markdown(f"After step {prev.step_index} ({prev.action} {prev.top_symbol}), stack is `{' '.join(prev.stack_after)}`, lookahead `{prev.lookahead_after}`.")
    picked = st.radio("What is the NEXT action?", ["EXPAND", "MATCH", "EPSILON", "ACCEPT"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked == step.action:
            st.success(f"Correct - step {step.step_index} is {step.action}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"The real next action is {step.action}.")
    if is_complete(instance_id):
        st.caption("✓ Correctly predicted the next real action before revealing it.")


# --- 5.5.4: Missing-Step Reconstruction ------------------------------------------


def _render_missing_step(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧩 Missing-Step Reconstruction")
    trace, tokens, terms = rt.cached_run(instance_id, _CANONICAL)
    hidden_idx = 6
    before = trace.steps[hidden_idx - 1] if hidden_idx > 0 else None
    after = trace.steps[hidden_idx + 1]
    st.markdown(f"Step {hidden_idx} is HIDDEN. Step {hidden_idx - 1} left stack `{' '.join(before.stack_after)}`. Step {hidden_idx + 1} starts from stack `{' '.join(after.stack_before)}`.")
    real = trace.steps[hidden_idx]
    guess_action = st.radio("What action was the hidden step?", ["EXPAND", "MATCH", "EPSILON"], key=f"{instance_id}_action", index=None)
    guess_symbol = st.selectbox("What was its top symbol?", sorted(set(before.stack_after) | set(after.stack_before)), key=f"{instance_id}_symbol")
    if guess_action:
        if [guess_action, guess_symbol] == [real.action, real.top_symbol]:
            st.success(f"Correct - it was {real.action} {real.top_symbol}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"The real hidden step was {real.action} {real.top_symbol}.")
    if is_complete(instance_id):
        st.caption("✓ Reconstructed a hidden step from its surrounding stack evidence.")


# --- 5.5.5: Stack/Input Synchronization ------------------------------------------


def _render_stack_input_sync(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔗 Stack/Input Synchronization")
    trace, tokens, terms = rt.cached_run(instance_id, _CANONICAL)
    idx = st.slider("Checkpoint", 0, len(trace.steps) - 1, 0, key=f"{instance_id}_idx")
    step = trace.steps[idx]
    col1, col2 = st.columns(2)
    with col1:
        viz.render_stack(step.stack_after)
    with col2:
        viz.render_token_runway(terms, step.input_index_after, tokens)
    if st.button("I confirmed stack and input stay synchronized at every checkpoint", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Verified stack state and input position stay synchronized throughout a real run.")


# --- 5.5.6: Count What Changes ---------------------------------------------------


def _render_count_what_changes(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔢 Count What Changes")
    trace, tokens, terms = rt.cached_run(instance_id, _CANONICAL)
    counts = trace.action_counts()
    guess_match = st.number_input("How many MATCH actions occurred in this real run?", min_value=0, step=1, key=f"{instance_id}_match")
    guess_eps = st.number_input("How many EPSILON actions occurred?", min_value=0, step=1, key=f"{instance_id}_eps")
    if st.button("Check my counts", key=f"{instance_id}_check"):
        if int(guess_match) == counts["MATCH"] and int(guess_eps) == counts["EPSILON"]:
            st.success(f"Correct - {counts['MATCH']} MATCH, {counts['EPSILON']} EPSILON.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real counts: {counts['MATCH']} MATCH, {counts['EPSILON']} EPSILON.")
    if is_complete(instance_id):
        st.caption("✓ Correctly counted real action occurrences across a full trace.")


# --- 5.5.7: Find the First Epsilon -----------------------------------------------


def _render_find_first_epsilon(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🥇 Find the First Epsilon")
    trace, tokens, terms = rt.cached_run(instance_id, _CANONICAL)
    real_idx = trm.first_step_with_action(trace, "EPSILON")
    guess = st.number_input("At which step NUMBER does the first EPSILON occur?", min_value=1, step=1, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        real_step_number = trace.steps[real_idx].step_index
        if int(guess) == real_step_number:
            st.success(f"Correct - step {real_step_number} is the first EPSILON ({trace.steps[real_idx].top_symbol}).")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"The first EPSILON is at step {real_step_number}.")
    if is_complete(instance_id):
        st.caption("✓ Located the first real EPSILON event in a full trace.")


# --- 5.5.8: Explain a Table Lookup -----------------------------------------------


def _render_explain_table_lookup(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗣️ Explain a Table Lookup")
    trace, tokens, terms = rt.cached_run(instance_id, _CANONICAL)
    step = next(s for s in trace.steps if s.top_symbol == "term_tail")
    explanation = st.text_area(f"Explain why M[term_tail, {step.lookahead_before}] leads to {step.action}.", key=f"{instance_id}_explain")
    if len(explanation.strip()) >= 20:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Recorded.")
    if is_complete(instance_id):
        st.caption("✓ Explained a real table lookup from an actual trace step.")


# --- 5.5.9: Detect an Impossible Trace -------------------------------------------


def _render_impossible_trace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚨 Detect an Impossible Trace")
    trace, tokens, terms = rt.cached_run(instance_id, _CANONICAL)
    tampered_steps = list(trace.steps)
    match_pos = next(i for i, s in enumerate(tampered_steps) if s.action == "MATCH")
    tampered_steps[match_pos] = dataclasses.replace(tampered_steps[match_pos], input_index_after=tampered_steps[match_pos].input_index_before)
    tampered = dataclasses.replace(trace, steps=tuple(tampered_steps))
    report = trm.verify_trace_integrity(tampered)
    st.markdown(f"A student submitted a trace. `verify_trace_integrity` reports: valid={report.valid}")
    picked = st.radio("Is this trace genuinely valid?", ["Yes, it's a valid trace", "No - it violates a real invariant"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success(f"Correct - {report.issues[0] if report.issues else 'an invariant was violated'}.")
            from components.compiler_construction import cc_forge_state as forge
            forge.record_incident(
                "027", "Terminal Matched Without Cursor Advance",
                initial_assumption="A submitted trace that has the right shape (steps, actions, stack contents) must be a real, valid parser run.",
                observed_evidence=str(report.issues[0] if report.issues else "MATCH step's input index did not advance"),
                diagnosis="A MATCH action was recorded without actually advancing the input cursor - violating the input-consumption invariant that only MATCH may ever advance input.",
                learning_takeaway="Never trust a trace's surface shape - independently re-verify every step's invariants before treating it as evidence.",
            )
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Look at the integrity report above - it found a real violation.")
    if is_complete(instance_id):
        st.caption("✓ Detected a genuinely impossible trace using real invariant checking.")


# --- 5.5.10: Generate a Run Report -----------------------------------------------


def _render_run_report(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📊 Generate a Run Report")
    trace, tokens, terms = rt.cached_run(instance_id, _CANONICAL)
    report = pmod.build_run_report(trace)
    viz.render_run_report(report)
    if st.button("I generated and inspected a real run report", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Generated a structured run report from real execution state.")


# --- 5.5.11: Transfer Run (unseen input) -----------------------------------------


def _render_transfer_run(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌉 Transfer Run: an input you haven't seen before")
    unseen = "int total = (1 + 2) * (3 + 4);"
    st.caption(f"Run the parser on: `{unseen}`")
    trace, tokens, terms = rt.cached_run(instance_id, unseen)
    pos_key = f"{instance_id}_pos"
    pos = st.session_state.get(pos_key, 0)
    step = trace.steps[pos]
    viz.render_action_footer(step)
    if st.button("Next", key=f"{instance_id}_step_next", disabled=pos >= len(trace.steps) - 1):
        st.session_state[pos_key] = pos + 1
        st.rerun()
    if step.action == pmod.ACTION_ACCEPT:
        st.success("ACCEPTED - you transferred your understanding to an unfamiliar valid program.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Successfully ran the parser to acceptance on an unfamiliar valid program.")
