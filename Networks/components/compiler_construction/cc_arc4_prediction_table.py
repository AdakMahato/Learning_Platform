"""Mission 4.6 "The Prediction Table": build the real predictive parsing
table for ForgeLang, cell by cell, with full provenance. Also hosts the
"Predictive Table Lab" Sandbox tool (mode "table_lab") and the Predictive
Table Builder / Table Cell Evidence Inspector signature visuals.

Modes via config["mode"]:
    "prediction_sets_intro"  - 4.6.1
    "worked_example_integer" - 4.6.2
    "worked_example_paren"   - 4.6.3
    "worked_example_epsilon" - 4.6.4
    "one_table_cell"         - 4.6.5
    "build_forgelang_table"  - 4.6.6
    "empty_cells"            - 4.6.7
    "conflict_cell"          - 4.6.8
    "cell_evidence_inspector"- 4.6.9
    "repair_the_grammar"     - 4.6.10
    "parser_ready_blueprint" - 4.6.11
    "table_lab"              - Sandbox
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc4_prediction_model as pm
from components.compiler_construction import cc_arc4_transform_model as tm
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc4_prediction_table"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "prediction_sets_intro": _render_prediction_sets_intro,
        "worked_example_integer": _render_worked_example_integer,
        "worked_example_paren": _render_worked_example_paren,
        "worked_example_epsilon": _render_worked_example_epsilon,
        "one_table_cell": _render_one_table_cell,
        "build_forgelang_table": _render_build_forgelang_table,
        "empty_cells": _render_empty_cells,
        "conflict_cell": _render_conflict_cell,
        "cell_evidence_inspector": _render_cell_evidence_inspector,
        "repair_the_grammar": _render_repair_the_grammar,
        "parser_ready_blueprint": _render_parser_ready_blueprint,
        "table_lab": _render_table_lab_sandbox,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc4_prediction_table mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _explain_prediction(ev) -> None:
    st.markdown(f"FIRST(RHS) = {{ {', '.join(sorted(ev.first_of_rhs))} }}")
    if ev.epsilon_in_first:
        st.markdown(f"ε is present, so also union FOLLOW(LHS) = {{ {', '.join(sorted(ev.follow_of_lhs))} }}")
    st.success(f"PREDICT = {{ {', '.join(sorted(ev.prediction_set))} }}")


# --- 4.6.1: Prediction Sets Intro ---------------------------------------------


def _render_prediction_sets_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📐 Prediction Sets")
    st.info(
        "For `A → α`:\n\n"
        "- If ε ∉ FIRST(α): **PREDICT(A→α) = FIRST(α)**\n"
        "- If ε ∈ FIRST(α): **PREDICT(A→α) = (FIRST(α) − {ε}) ∪ FOLLOW(A)**\n\n"
        "Read the second rule literally: take every real starting token from FIRST(α), remove ε because ε is "
        "not an input token, then add every token that may legally follow A - because if α vanishes, the very "
        "next token IS whatever legally comes after A."
    )
    if st.button("I understand both cases of the PREDICT formula", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ PREDICT formula introduced, symbol by symbol.")


# --- 4.6.2/4.6.3: Worked examples ---------------------------------------------


def _render_worked_example_integer(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔢 Worked Prediction Example: factor → INTEGER")
    p = [x for x in _G.productions_for("factor") if x.rhs == ("INTEGER",)][0]
    ev = sx.PREDICTION[p]
    st.code(f"factor → {p.rhs_display()}", language=None)
    _explain_prediction(ev)
    if st.button("I followed every step", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Worked a non-ε PREDICT example end to end.")


def _render_worked_example_paren(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔢 Worked Prediction Example: factor → LPAREN expression RPAREN")
    p = [x for x in _G.productions_for("factor") if x.rhs and x.rhs[0] == "LPAREN"][0]
    ev = sx.PREDICTION[p]
    st.code(f"factor → {p.rhs_display()}", language=None)
    _explain_prediction(ev)
    if st.button("I followed every step", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Worked a second non-ε PREDICT example, confirming the pattern.")


# --- 4.6.4: ε Example ----------------------------------------------------------


def _render_worked_example_epsilon(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌫️ ε Worked Example: expression_tail → ε")
    p = [x for x in _G.productions_for("expression_tail") if x.rhs == ()][0]
    ev = sx.PREDICTION[p]
    st.code("expression_tail → ε", language=None)
    st.markdown("FIRST(ε) = {ε}. Because ε IS present:")
    _explain_prediction(ev)
    if st.button("I see why the ε production predicts on FOLLOW", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Worked the single most important ε/FOLLOW prediction example in the arc.")


# --- 4.6.5: One Table Cell -----------------------------------------------------


def _render_one_table_cell(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔲 One Table Cell")
    cell = sx.TABLE.cell("factor", "INTEGER")
    st.markdown("**Row:** factor   **Column:** INTEGER")
    st.markdown(f"**Candidate production:** factor → INTEGER")
    st.markdown(f"**PREDICT(factor→INTEGER):** contains INTEGER? {'Yes' if 'INTEGER' in sx.PREDICTION[cell.productions[0]].prediction_set else 'No'}")
    st.success(f"Cell M[factor, INTEGER] = {cell.productions[0].rhs_display()}  (status: {cell.status})")
    if st.button("I see how one cell is constructed", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Constructed a single real table cell from prediction-set evidence.")


# --- 4.6.6: Build ForgeLang Table ----------------------------------------------


def _render_build_forgelang_table(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Build ForgeLang Table")
    st.caption("Build it row by row - pick a nonterminal to reveal its row.")
    nt = st.selectbox("Nonterminal (row)", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    cols = sorted(sx.TABLE.columns)
    for col in cols:
        cell = sx.TABLE.cell(nt, col)
        if cell.status == pm.CELL_EMPTY:
            continue
        display = " / ".join(p.rhs_display() for p in cell.productions)
        st.markdown(f"- **M[{nt}, {col}]** = {display}  `{cell.status}`")
    seen = st.session_state.setdefault(f"{instance_id}_seen", set())
    seen.add(nt)
    if len(seen) >= 3:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Built at least three real table rows, one nonterminal at a time.")


# --- 4.6.7: Empty Cells --------------------------------------------------------


def _render_empty_cells(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⬜ Empty Cells")
    st.info("An EMPTY cell means: no production is predicted for this nonterminal/lookahead pair under the current grammar. "
            "This is a structural fact about the grammar - NOT an error-recovery rule (that belongs to Arc 5).")
    cell = sx.TABLE.cell("factor", "SEMICOLON")
    st.markdown(f"Example: M[factor, SEMICOLON] = **{cell.status}** (no production of factor is ever predicted by SEMICOLON).")
    picked = st.radio("Does an EMPTY cell tell the parser how to recover from an error?",
                       ["Yes, it lists a recovery action", "No - it's just a structural fact"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success("Correct.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Arc 4 stops at prediction - error recovery is explicitly out of scope here.")
    if is_complete(instance_id):
        st.caption("✓ Correctly distinguished an EMPTY table fact from error-recovery machinery.")


# --- 4.6.8: Conflict Cell -------------------------------------------------------


def _render_conflict_cell(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧨 Conflict Cell")
    CG = gm.ID_CONFLICT_GRAMMAR
    _, _, _, _, table2 = sx.full_pipeline(CG)
    cell = table2.cell("A", "ID")
    st.code("\n".join(f"A → {p.rhs_display()}" for p in CG.productions), language=None)
    st.error(f"M[A, ID] = {[p.rhs_display() for p in cell.productions]}   status: {cell.status}")
    st.markdown("The table does NOT automatically pick one - it records the conflict as a fact.")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Saw a real CONFLICT cell with both competing productions listed, not silently resolved.")


# --- 4.6.9: Table Cell Evidence Inspector ---------------------------------------


def _render_cell_evidence_inspector(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔬 Table Cell Evidence Inspector")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    col = st.selectbox("Lookahead", sorted(sx.TABLE.columns), key=f"{instance_id}_col")
    cell = sx.TABLE.cell(nt, col)
    st.markdown(f"**Row:** {nt}  **Lookahead:** {col}")
    st.markdown(f"**Candidate productions:** {[f'{p.lhs} → {p.rhs_display()}' for p in _G.productions_for(nt)]}")
    for p in _G.productions_for(nt):
        ev = sx.PREDICTION[p]
        st.markdown(f"- `{p.rhs_display()}`: FIRST(RHS)={sorted(ev.first_of_rhs)}, nullable_rhs={ev.epsilon_in_first}, "
                    f"FOLLOW(lhs) used={ev.follow_of_lhs if ev.epsilon_in_first else '(not needed)'}, PREDICT={sorted(ev.prediction_set)}")
    st.markdown(f"**Final table entry:** {[p.rhs_display() for p in cell.productions] or '(empty)'}")
    st.markdown(f"**Conflict state:** {cell.status}")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected full cell-level evidence for any nonterminal/lookahead pair on demand.")


# --- 4.6.10: Repair the Grammar --------------------------------------------------


def _render_repair_the_grammar(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛠️ Repair the Grammar")
    st.caption("You cannot edit the table directly - repair the underlying GRAMMAR, then everything recomputes.")
    CG = gm.ID_CONFLICT_GRAMMAR
    _, _, _, _, before_table = sx.full_pipeline(CG)
    st.markdown("**Before:**")
    st.code("\n".join(f"A → {p.rhs_display()}" for p in CG.productions), language=None)
    st.error(f"M[A, ID] = {before_table.cell('A','ID').status}")
    if st.button("Apply left factoring to repair it", key=f"{instance_id}_repair"):
        factoring = tm.left_factor(CG, "A")
        CG2 = tm.apply_left_factoring(CG, factoring)
        _, _, _, _, after_table = sx.full_pipeline(CG2)
        st.markdown("**After:**")
        st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in CG2.productions), language=None)
        st.success(f"M[A, ID] = {after_table.cell('A','ID').status}")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Repaired a conflict by transforming the grammar, then recomputed the table from scratch.")


# --- 4.6.11: Parser-Ready Blueprint ----------------------------------------------


def _render_parser_ready_blueprint(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📘 Parser-Ready Blueprint")
    report = sx.LL1_REPORT
    st.markdown(f"**Normalized grammar:** ForgeLang's real Arc 3 grammar (nonterminals: {len(_G.nonterminals)}, productions: {len(_G.productions)})")
    st.markdown(f"**Nullable:** {sorted(sx.NULLABLE.nullable)}")
    st.markdown(f"**Conflicts:** {len(report.conflict_cells)}")
    st.success(f"**Result:** {'LL(1)-compatible for this bounded grammar/model.' if report.is_ll1_for_this_grammar else 'Not yet LL(1)-compatible.'}")
    st.caption("This claims only what the algorithm established for THIS finite grammar - not a guarantee about all future programs.")
    if st.button("Persist this blueprint and mark it tested", key=f"{instance_id}_persist"):
        forge.set_normalized_grammar_reference("Arc 3 syntax_contract (frozen_for_parser_development)")
        forge.set_parser_ready_grammar_status("identical to Arc 3 grammar - already LL(1), no transformation needed")
        forge.set_prediction_spec_status("tested")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Persisted the parser-ready blueprint and marked it tested.")


# --- Sandbox: Predictive Table Lab -----------------------------------------------


def _render_table_lab_sandbox(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📊 Predictive Table Lab")
    st.caption("Inspect any cell of ForgeLang's real predictive table, or run a one-step prediction.")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    col = st.selectbox("Lookahead", sorted(sx.TABLE.columns), key=f"{instance_id}_col")
    cell = sx.TABLE.cell(nt, col)
    st.markdown(f"**M[{nt}, {col}]** = {[p.rhs_display() for p in cell.productions] or '(empty)'}   status: **{cell.status}**")
    if st.button("Run one-step prediction", key=f"{instance_id}_predict"):
        outcome = pm.predict_production(sx.TABLE, _G, sx.PREDICTION, nt, col)
        if outcome.status == pm.CELL_UNIQUE:
            st.success(f"Predicted: {nt} → {outcome.predicted.rhs_display()}")
        elif outcome.status == pm.CELL_EMPTY:
            st.warning("No production predicted for this pair.")
        else:
            st.error(f"Conflict: {[p.rhs_display() for p in outcome.candidates if col in outcome.prediction_sets[p]]}")
