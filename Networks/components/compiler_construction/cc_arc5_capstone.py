"""Mission 5.8 "The Parser Run": the Arc 5 capstone. Assesses EXECUTION,
not recognition - the learner must choose a real input, reconstruct real
checkpoints, complete a real run to acceptance, and produce a run sheet
whose evidence is independently verified by the real engine. No bare MCQ
may serve as the mastery gate (Part 27/31/58's explicit requirement).

Modes via config["mode"]:
    "run_brief"          - 5.8.1
    "choose_input"       - 5.8.2
    "inspect_tokens"     - 5.8.3
    "predict_opening"    - 5.8.4
    "run_to_checkpoint"  - 5.8.5
    "reconstruct_checkpoint" - 5.8.6
    "explain_epsilon"    - 5.8.7
    "complete_run"       - 5.8.8
    "inspect_tree"       - 5.8.9
    "run_sheet"          - 5.8.10
    "transfer_run"       - 5.8.11
"""

from __future__ import annotations

import zlib
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_forge_state as forge
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc3_tree_model as tm
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction.cc_arc4_grammar_model import EOF
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc5_tree_execution as te
from components.compiler_construction import cc_arc5_parser_visuals as viz
from components.compiler_construction import cc_arc5_runtime as rt

_NAMESPACE = "cc_arc5_capstone"
_G = sx.GRAMMAR

_BRIEF_PROGRAMS = [
    "int x = 3 + 4 * 2;",
    "print(x + 4);",
    "int x = 3; x = x + 4; print(x);",
]
_TRANSFER_PROGRAM = "int total = (1 + 2) * (3 + 4); print(total);"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "run_brief": _render_run_brief,
        "choose_input": _render_choose_input,
        "inspect_tokens": _render_inspect_tokens,
        "predict_opening": _render_predict_opening,
        "run_to_checkpoint": _render_run_to_checkpoint,
        "reconstruct_checkpoint": _render_reconstruct_checkpoint,
        "explain_epsilon": _render_explain_epsilon,
        "complete_run": _render_complete_run,
        "inspect_tree": _render_inspect_tree,
        "run_sheet": _render_run_sheet,
        "transfer_run": _render_transfer_run,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc5_capstone mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _chosen_program(instance_id: str) -> str:
    return st.session_state.get(f"{instance_id}_chosen_program", _BRIEF_PROGRAMS[0])


def _stable_id(text: str) -> str:
    """A deterministic id derived from `text` - NEVER Python's built-in
    `hash()`, which is randomized per-process (PYTHONHASHSEED) and would
    silently break the idempotent-by-id persistence contract every other
    `add_*` function in cc_forge_state.py relies on."""
    return format(zlib.crc32(text.encode("utf-8")), "08x")


# --- 5.8.1: Parser Run Brief ------------------------------------------------------


def _render_run_brief(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 Parser Run Brief")
    st.markdown(
        "You are the Parser Operator. You will choose a real ForgeLang program, run the actual "
        "table-driven parser on it, reconstruct real checkpoints, complete the run to acceptance, "
        "inspect the resulting tree, and produce a run sheet - all validated against the real engine."
    )
    if st.button("I accept the run brief", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Accepted the capstone parser-run brief.")


# --- 5.8.2: Choose an Input --------------------------------------------------------


def _render_choose_input(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 Choose an Input")
    picked = st.selectbox("Choose the program you will operate the parser on:", _BRIEF_PROGRAMS, key=f"{instance_id}_program_pick")
    if st.button("Lock in this program", key=f"{instance_id}_lock"):
        st.session_state[f"{instance_id}_chosen_program"] = picked
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption(f"✓ Locked in program: `{_chosen_program(instance_id)}`")


# --- 5.8.3: Inspect the Token Stream ------------------------------------------------


def _render_inspect_tokens(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔤 Inspect the Token Stream")
    src = _chosen_program(instance_id)
    trace, tokens, terms = rt.cached_run(instance_id, src)
    st.markdown(f"Program: `{src}`")
    st.markdown(f"Real terminal stream: {terms}")
    guess = st.number_input("How many real tokens (not counting EOF) does this program produce?", min_value=0, step=1, key=f"{instance_id}_count_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if int(guess) == len(terms):
            st.success(f"Correct - {len(terms)} tokens.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real count: {len(terms)}.")
    if is_complete(instance_id):
        st.caption("✓ Correctly inspected the real token stream for the chosen program.")


# --- 5.8.4: Predict the Opening Actions ---------------------------------------------


def _render_predict_opening(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Predict the Opening Actions")
    src = _chosen_program(instance_id)
    trace, tokens, terms = rt.cached_run(instance_id, src)
    real_opening = [s.action for s in trace.steps[:3]]
    # Three independent selectboxes (one per position), NOT a multiselect -
    # the real opening sequence can legitimately repeat the same action
    # (e.g. EXPAND, EXPAND, EXPAND), which a multiselect could never
    # represent since each option can only be chosen once.
    guesses = [
        st.selectbox(f"Action #{i + 1}", ["EXPAND", "MATCH", "EPSILON"], key=f"{instance_id}_guess_{i}")
        for i in range(3)
    ]
    if st.button("Check my prediction", key=f"{instance_id}_check"):
        if guesses == real_opening:
            st.success(f"Correct - {real_opening}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real opening sequence: {real_opening}")
    if is_complete(instance_id):
        st.caption("✓ Correctly predicted the real opening action sequence.")


# --- 5.8.5: Run to Checkpoint A -------------------------------------------------------


def _render_run_to_checkpoint(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏃 Run to Checkpoint A")
    src = _chosen_program(instance_id)
    trace, tokens, terms = rt.cached_run(instance_id, src)
    target = min(4, len(trace.steps) - 1)
    pos_key = f"{instance_id}_pos"
    pos = st.session_state.get(pos_key, 0)
    step = trace.steps[pos]
    viz.render_action_footer(step)
    if st.button("Step forward", key=f"{instance_id}_step", disabled=pos >= target):
        st.session_state[pos_key] = pos + 1
        st.rerun()
    if pos >= target:
        st.success(f"Reached Checkpoint A (step {trace.steps[target].step_index}).")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Ran the real parser forward to Checkpoint A.")


# --- 5.8.6: Reconstruct Checkpoint B ----------------------------------------------------


def _render_reconstruct_checkpoint(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧩 Reconstruct Checkpoint B")
    src = _chosen_program(instance_id)
    trace, tokens, terms = rt.cached_run(instance_id, src)
    target_idx = min(len(trace.steps) // 2, len(trace.steps) - 1)
    target = trace.steps[target_idx]
    st.markdown(f"Checkpoint B is step {target.step_index}. You are given the step BEFORE it and the step AFTER it.")
    before = trace.steps[target_idx - 1] if target_idx > 0 else None
    after = trace.steps[target_idx + 1] if target_idx + 1 < len(trace.steps) else None
    if before:
        st.markdown(f"Step {before.step_index}: {before.action} {before.top_symbol}, stack after `{' '.join(before.stack_after)}`")
    if after:
        st.markdown(f"Step {after.step_index}: {after.action} {after.top_symbol}, stack before `{' '.join(after.stack_before)}`")
    guess_action = st.radio("Checkpoint B's action:", ["EXPAND", "MATCH", "EPSILON", "ACCEPT"], key=f"{instance_id}_action", index=None)
    symbol_options = sorted(set((before.stack_after if before else ()) + (after.stack_before if after else ())) | {target.top_symbol})
    guess_symbol = st.selectbox("Checkpoint B's top symbol:", symbol_options, key=f"{instance_id}_symbol")
    if guess_action:
        if [guess_action, guess_symbol] == [target.action, target.top_symbol]:
            st.success(f"Correct - Checkpoint B is {target.action} {target.top_symbol}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real Checkpoint B: {target.action} {target.top_symbol}.")
    if is_complete(instance_id):
        st.caption("✓ Reconstructed a real hidden checkpoint from its surrounding evidence.")


# --- 5.8.7: Explain a Difficult Epsilon Decision -----------------------------------------


def _render_explain_epsilon(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌀 Explain a Difficult Epsilon Decision")
    src = _chosen_program(instance_id)
    trace, tokens, terms = rt.cached_run(instance_id, src)
    eps_steps = [s for s in trace.steps if s.action == pmod.ACTION_EPSILON]
    if not eps_steps:
        st.info("This program's real trace has no EPSILON step - explain why not, instead.")
        explanation = st.text_area("Why might this particular program never trigger an ε-production?", key=f"{instance_id}_explain")
    else:
        step = eps_steps[-1]
        explanation = st.text_area(f"Explain why M[{step.top_symbol}, {step.lookahead_before}] selects the ε-production here.", key=f"{instance_id}_explain")
    if len(explanation.strip()) >= 25:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Recorded.")
    if is_complete(instance_id):
        st.caption("✓ Explained a genuine epsilon decision from the chosen program's real trace.")


# --- 5.8.8: Complete the Run -------------------------------------------------------------


def _render_complete_run(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏁 Complete the Run")
    src = _chosen_program(instance_id)
    trace, tokens, terms = rt.cached_run(instance_id, src)
    pos_key = f"{instance_id}_final_pos"
    pos = st.session_state.get(pos_key, 0)
    step = trace.steps[pos]
    viz.render_action_footer(step)
    if st.button("Step", key=f"{instance_id}_step", disabled=pos >= len(trace.steps) - 1):
        st.session_state[pos_key] = pos + 1
        st.rerun()
    if step.action == pmod.ACTION_ACCEPT:
        st.success("ACCEPTED - the run is complete.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Completed a full real parser run to acceptance.")


# --- 5.8.9: Inspect the Resulting Tree ----------------------------------------------------


def _render_inspect_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌳 Inspect the Resulting Tree")
    src = _chosen_program(instance_id)
    trace, tokens, terms = rt.cached_run(instance_id, src)
    result = rt.cached_tree(instance_id, src)
    viz.render_tree_pane(result.root)
    agreement = te.verify_tree_matches_trace(_G, trace, result)
    if st.button("Verify parser/tree agreement", key=f"{instance_id}_verify"):
        if agreement.agrees:
            st.success("Verified - this tree genuinely agrees with the real parser trace.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Disagreement found: {agreement.issues}")
    if is_complete(instance_id):
        st.caption("✓ Inspected and independently verified the resulting parse tree.")


# --- 5.8.10: Produce the Run Sheet --------------------------------------------------------


def _render_run_sheet(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📄 Produce the Run Sheet")
    src = _chosen_program(instance_id)
    trace, tokens, terms = rt.cached_run(instance_id, src)
    report = pmod.build_run_report(trace)
    viz.render_run_report(report)
    if st.button("Produce and persist the run sheet", key=f"{instance_id}_produce"):
        forge.set_parser_mode("table-driven LL(1)")
        forge.set_parser_symbols(_G.start_symbol, EOF)
        forge.add_verified_example(f"cc5_run_{_stable_id(src)}", src, report.accepted)
        forge.set_last_run_summary({
            "token_count": report.token_count, "total_steps": report.total_steps,
            "expand_count": report.expand_count, "match_count": report.match_count,
            "epsilon_count": report.epsilon_count, "status": report.status,
        })
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Produced a real, engine-generated run sheet.")


# --- 5.8.11: Transfer Run (second unfamiliar valid input) --------------------------------


def _render_transfer_run(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown(f"#### 🌉 Transfer Run: `{_TRANSFER_PROGRAM}`")
    trace, tokens, terms = rt.cached_run(instance_id, _TRANSFER_PROGRAM)
    pos_key = f"{instance_id}_pos"
    pos = st.session_state.get(pos_key, 0)
    step = trace.steps[pos]
    viz.render_action_footer(step)
    if st.button("Step", key=f"{instance_id}_step", disabled=pos >= len(trace.steps) - 1):
        st.session_state[pos_key] = pos + 1
        st.rerun()
    if step.action == pmod.ACTION_ACCEPT:
        st.success("ACCEPTED - you transferred your operating skill to a second unfamiliar program.")
        forge.set_parser_ready_status("verified via capstone transfer run")
        forge.add_verified_example(f"cc5_transfer_{_stable_id(_TRANSFER_PROGRAM)}", _TRANSFER_PROGRAM, True)
        forge.set_parser_contract_status("verified")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Successfully transferred parser-operation skill to a second unfamiliar valid program.")
