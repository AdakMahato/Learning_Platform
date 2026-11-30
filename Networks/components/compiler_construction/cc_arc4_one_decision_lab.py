"""Mission 4.7 "One Token, One Decision": the prediction lens, repeated
local decisions, and real production-selection traces for actual ForgeLang
programs - explicitly NOT a parser (no stack, no token-consumption loop
over an entire program is ever maintained by this component).

Modes via config["mode"]:
    "prediction_lens"       - 4.7.1
    "make_a_prediction"     - 4.7.2
    "inspect_evidence"      - 4.7.3
    "nullable_decision"     - 4.7.4
    "wrong_prediction"      - 4.7.5
    "prediction_trace"      - 4.7.6
    "expression_trace"      - 4.7.7
    "prediction_vs_parsing" - 4.7.8
    "prediction_stress_test"- 4.7.9
    "empty_prediction"      - 4.7.10
    "lab_completion"        - 4.7.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc4_prediction_model as pm
from components.compiler_construction import cc_arc3_syntax_model as sm3

_NAMESPACE = "cc_arc4_one_decision_lab"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "prediction_lens": _render_prediction_lens,
        "make_a_prediction": _render_make_a_prediction,
        "inspect_evidence": _render_inspect_evidence,
        "nullable_decision": _render_nullable_decision,
        "wrong_prediction": _render_wrong_prediction,
        "prediction_trace": _render_prediction_trace,
        "expression_trace": _render_expression_trace,
        "prediction_vs_parsing": _render_prediction_vs_parsing,
        "prediction_stress_test": _render_prediction_stress_test,
        "empty_prediction": _render_empty_prediction,
        "lab_completion": _render_lab_completion,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc4_one_decision_lab mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_trace(src: str) -> None:
    toks = sm3.terminals_of(sm3.tokenize_syntax(src))
    trace = pm.decision_trace_for_target(_G, toks, sx.PREDICTION, start_symbol="program")
    if not trace.reached_target:
        st.error("Could not build a decision trace for this source.")
        return
    for step in trace.steps:
        st.markdown(
            f"**Step {step.step_number}** — current: `{step.current_nonterminal}`, lookahead: `{step.lookahead}` "
            f"→ selected **{step.selected.lhs} → {step.selected.rhs_display()}**"
        )


# --- 4.7.1: Prediction Lens ---------------------------------------------------


def _render_prediction_lens(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔍 Prediction Lens")
    st.markdown("**Nonterminal:** `factor`   **Lookahead:** `INTEGER`")
    candidates = _G.productions_for("factor")
    for p in candidates:
        st.markdown(f"- `{p.rhs_display()}`  PREDICT = {{{', '.join(sorted(sx.PREDICTION[p].prediction_set))}}}")
    cell = sx.TABLE.cell("factor", "INTEGER")
    st.success(f"Selected: `{cell.productions[0].rhs_display()}`" if cell.productions else "No production selected.")
    if st.button("I see how the lens focuses on one decision", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Viewed a single nonterminal+lookahead decision through the prediction lens.")


# --- 4.7.2: Make a Prediction -------------------------------------------------


def _render_make_a_prediction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 Make a Prediction")
    nt = st.selectbox("Nonterminal", ["factor", "statement", "term_tail"], key=f"{instance_id}_nt")
    candidates = _G.productions_for(nt)
    relevant = sorted({t for p in candidates for t in sx.PREDICTION[p].prediction_set})
    lookahead = st.selectbox("Lookahead", relevant, key=f"{instance_id}_la_{nt}")
    labels = [f"{p.lhs} → {p.rhs_display()}" for p in candidates]
    picked = st.radio("Which production do you predict?", labels, key=f"{instance_id}_pick_{nt}_{lookahead}", index=None)
    if picked:
        chosen = candidates[labels.index(picked)]
        outcome = pm.predict_production(sx.TABLE, _G, sx.PREDICTION, nt, lookahead)
        correct = outcome.status == pm.CELL_UNIQUE and outcome.predicted == chosen
        if correct:
            st.success("Correct - validated against the real prediction model.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"The real table entry for M[{nt},{lookahead}] is {outcome.status}"
                     + (f": {outcome.predicted.rhs_display()}" if outcome.predicted else ""))
    if is_complete(instance_id):
        st.caption("✓ Made a validated one-token production prediction.")


# --- 4.7.3: Inspect the Evidence ----------------------------------------------


def _render_inspect_evidence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 Inspect the Evidence")
    p = [x for x in _G.productions_for("factor") if x.rhs == ("INTEGER",)][0]
    ev = sx.PREDICTION[p]
    st.markdown(f"**Lookahead:** INTEGER")
    st.markdown(f"**Production:** {p.lhs} → {p.rhs_display()}")
    st.markdown(f"**Prediction set:** {{{', '.join(sorted(ev.prediction_set))}}}")
    st.success("Result: unique prediction")
    if st.button("I opened the evidence before deciding", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Made a habit of inspecting evidence, not just guessing.")


# --- 4.7.4: Nullable Decision --------------------------------------------------


def _render_nullable_decision(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 👻 Nullable Decision")
    st.markdown("**Nonterminal:** `expression_tail`   **Lookahead:** `RPAREN`")
    candidates = _G.productions_for("expression_tail")
    labels = [f"{p.rhs_display()}" for p in candidates]
    picked = st.radio("Which production does RPAREN predict?", labels, key=f"{instance_id}_pick", index=None)
    if picked:
        idx = labels.index(picked)
        chosen = candidates[idx]
        correct = chosen.rhs == ()
        if correct:
            st.success(f"Correct - RPAREN ∉ FIRST(PLUS...) and RPAREN ∉ FIRST(MINUS...), but RPAREN ∈ FOLLOW(expression_tail) = "
                       f"{{{', '.join(sorted(sx.FOLLOW.follow_sets['expression_tail']))}}}. So the ε production is predicted.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"`{chosen.rhs_display()}` begins with a real token that isn't RPAREN - check FOLLOW instead.")
    if is_complete(instance_id):
        st.caption("✓ Discovered PLUS/MINUS/RPAREN's ε-branch decision unaided.")


# --- 4.7.5: Wrong Prediction ---------------------------------------------------


def _render_wrong_prediction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ❌ Wrong Prediction")
    st.caption("A (deliberately wrong) prediction was submitted: `expression_tail → PLUS term expression_tail` for lookahead RPAREN.")
    wrong = [p for p in _G.productions_for("expression_tail") if p.rhs and p.rhs[0] == "PLUS"][0]
    ev = sx.PREDICTION[wrong]
    st.error(f"The lookahead RPAREN is not in this production's prediction set: {{{', '.join(sorted(ev.prediction_set))}}}")
    picked = st.radio("What's the correct fix?", ["Pick the MINUS production instead", "Pick the ε production instead"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("Pick the ε"):
            st.success("Correct - RPAREN is in FOLLOW(expression_tail), which is exactly the ε production's prediction set.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("MINUS's prediction set is {MINUS} - RPAREN still isn't in it.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed and corrected a wrong prediction using real prediction-set evidence.")


# --- 4.7.6/4.7.7: Prediction traces --------------------------------------------


def _render_prediction_trace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧵 Prediction Trace: `int x = 4;`")
    st.caption("A sequence of LOCAL decisions - not a parser stack, not token consumption over the whole program.")
    _render_trace("int x = 4;")
    if st.button("I followed the whole decision sequence", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Traced a full sequence of one-token production decisions for a real declaration.")


def _render_expression_trace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧵 Prediction Trace: `print(x + 2 * 3);`")
    _render_trace("print(x + 2 * 3);")
    if st.button("I followed this more complex trace", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Traced a full sequence of decisions through a nested expression, including the ε branches at the end.")


# --- 4.7.8: Prediction vs Parsing Boundary --------------------------------------


def _render_prediction_vs_parsing(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚧 Prediction vs Parsing Boundary")
    st.warning(
        "We are selecting productions from lookahead. We are NOT yet managing the unfinished parser state, "
        "maintaining a stack, or consuming an entire program in a loop. That machine comes in Arc 5."
    )
    if st.button("I understand exactly where prediction stops", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explicitly located the prediction/parsing boundary.")


# --- 4.7.9: Prediction Stress Test ----------------------------------------------


def _render_prediction_stress_test(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏋️ Prediction Stress Test")
    programs = ["int x = 4;", "print(x);", "print((x + 2) * 3);"]
    done = st.session_state.setdefault(f"{instance_id}_done", set())
    for src in programs:
        with st.expander(src):
            _render_trace(src)
            if st.button(f"I traced {src!r}", key=f"{instance_id}_ack_{src}"):
                done.add(src)
    if set(programs) <= done:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Successfully traced decisions across three different real programs.")


# --- 4.7.10: Empty Prediction ---------------------------------------------------


def _render_empty_prediction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⬜ Empty Prediction")
    st.caption("Find a nonterminal/lookahead pair whose table cell is EMPTY.")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    col = st.selectbox("Lookahead", sorted(sx.TABLE.columns), key=f"{instance_id}_col")
    cell = sx.TABLE.cell(nt, col)
    if cell.status == pm.CELL_EMPTY:
        st.success(f"Found one: M[{nt}, {col}] is EMPTY - no production predicted, and this is a structural fact, not an error-recovery rule.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    else:
        st.info(f"M[{nt}, {col}] is {cell.status} - keep looking.")
    if is_complete(instance_id):
        st.caption("✓ Located a genuine empty table cell and correctly identified what it means.")


# --- 4.7.11: Prediction Lab Completion -------------------------------------------

_REQUIRED_SYMBOLS = ["statement", "declaration", "assignment", "printStatement",
                     "expression", "term", "factor", "expression_tail", "term_tail"]


def _render_lab_completion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏁 Prediction Lab Completion")
    st.caption("Demonstrate one correct prediction for each of these nonterminals:")
    done = st.session_state.setdefault(f"{instance_id}_done", set())
    for nt in _REQUIRED_SYMBOLS:
        candidates = _G.productions_for(nt)
        relevant = sorted({t for p in candidates for t in sx.PREDICTION[p].prediction_set})
        if not relevant:
            done.add(nt)
            continue
        col1, col2 = st.columns(2)
        with col1:
            lookahead = st.selectbox(f"{nt}: lookahead", relevant, key=f"{instance_id}_la_{nt}")
        with col2:
            outcome = pm.predict_production(sx.TABLE, _G, sx.PREDICTION, nt, lookahead)
            st.markdown(f"predicted: `{outcome.predicted.rhs_display()}`" if outcome.predicted else f"({outcome.status})")
        if st.button(f"Confirm prediction for {nt}", key=f"{instance_id}_confirm_{nt}"):
            done.add(nt)
    st.progress(len(done) / len(_REQUIRED_SYMBOLS))
    if set(_REQUIRED_SYMBOLS) <= done:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Demonstrated correct prediction for every required ForgeLang nonterminal, using real table evidence.")
