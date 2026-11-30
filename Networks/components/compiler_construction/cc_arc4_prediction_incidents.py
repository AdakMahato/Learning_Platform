"""Mission 4.8 "The Prediction Incident Room": the integrated Arc 4
capstone. No generic final quiz - every stage is a real diagnosis, repair,
or transfer task validated against actual model state.

Modes via config["mode"]:
    "incident_intake"           - 4.8.1
    "incident_missing_first"    - 4.8.2
    "incident_phantom_nullable" - 4.8.3
    "incident_missing_follow"   - 4.8.4
    "incident_first_first"      - 4.8.5
    "incident_first_follow"     - 4.8.6
    "incident_left_recursion"   - 4.8.7
    "incident_left_factoring"   - 4.8.8
    "transfer_grammar"          - 4.8.9
    "forgelang_review"          - 4.8.10
    "freeze_prediction_spec"    - 4.8.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction.cc_arc3_grammar_model import Grammar, Production
from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc4_first_nullable_model as fn
from components.compiler_construction import cc_arc4_prediction_model as pm
from components.compiler_construction import cc_arc4_transform_model as tm
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc4_prediction_incidents"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "incident_intake": _render_incident_intake,
        "incident_missing_first": _render_incident_missing_first,
        "incident_phantom_nullable": _render_incident_phantom_nullable,
        "incident_missing_follow": _render_incident_missing_follow,
        "incident_first_first": _render_incident_first_first,
        "incident_first_follow": _render_incident_first_follow,
        "incident_left_recursion": _render_incident_left_recursion,
        "incident_left_factoring": _render_incident_left_factoring,
        "transfer_grammar": _render_transfer_grammar,
        "forgelang_review": _render_forgelang_review,
        "freeze_prediction_spec": _render_freeze_prediction_spec,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc4_prediction_incidents mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 4.8.1: Incident Intake ---------------------------------------------------


def _render_incident_intake(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📥 Incident Intake")
    st.caption("You have the grammar, nullable sets, FIRST sets, FOLLOW sets, and the prediction table. Something in the following pages is wrong. Investigate.")
    st.markdown(f"Nullable: {sorted(sx.NULLABLE.nullable)}")
    st.markdown(f"Conflicts in ForgeLang's real table: {len(sx.LL1_REPORT.conflict_cells)}")
    if st.button("Begin the investigation", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Intake reviewed.")


# --- 4.8.2: Incident A - Missing FIRST ----------------------------------------


def _render_incident_missing_first(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅰️ Incident A: Missing FIRST")
    NG = gm.NULLABLE_CHAIN_GRAMMAR  # A -> B C D, B/C nullable, D not
    nullable, first, _, _, _ = sx.full_pipeline(NG)
    real_first_a = first.first_sets["A"]
    submitted = real_first_a - {"c"}
    st.code("A → B C D\nB → ε | b\nC → ε | c\nD → d", language=None)
    st.error(f"Submitted (incorrect): FIRST(A) = {{{', '.join(sorted(submitted))}}}")
    picked = st.selectbox("Which nullable chain step was missed?", [
        "B is nullable, so C's contribution was never inspected",
        "D is nullable, so nothing after D was inspected",
        "A itself has an ε production that was missed",
    ], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("B is nullable"):
            st.success("Correct - because B can vanish, the scan must continue into C, and C contributes 'c'.")
            forge.record_incident("018", "The Blind Prediction",
                initial_assumption="FIRST only needs to look at the very first symbol of a sequence.",
                observed_evidence=f"Submitted FIRST(A)={sorted(submitted)} missed 'c' from FIRST(A)={sorted(real_first_a)}.",
                diagnosis="B is nullable, so FIRST's scan must continue past B into C, which contributes 'c'.",
                learning_takeaway="A FIRST calculation over a sequence is never done after one symbol unless that symbol is non-nullable.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Re-check which symbol's nullability was the reason the scan should have continued.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed Incident 018: The Blind Prediction (missing FIRST through a nullable chain).")


# --- 4.8.3: Incident B - Phantom Nullable -------------------------------------


def _render_incident_phantom_nullable(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅱️ Incident B: Phantom Nullable")
    st.error("Submitted (incorrect): nullable(term) = True")
    st.code("term → factor term_tail", language=None)
    picked = st.radio("Why is this wrong?", [
        "factor has no ε production and is never nullable, so term can never fully vanish",
        "term_tail is not nullable",
        "term has too many productions",
    ], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("factor has no"):
            st.success(f"Correct. nullable(factor) = {sx.NULLABLE.is_nullable('factor')}, so term → factor term_tail can never fully disappear no matter what term_tail does.")
            forge.record_incident("020", "The Phantom ε",
                initial_assumption="If a production ends in a nullable helper nonterminal, the whole production is nullable.",
                observed_evidence="term → factor term_tail was marked nullable, but factor has no path to ε.",
                diagnosis="Sequence nullability requires EVERY symbol to be nullable - factor blocks it.",
                learning_takeaway="One non-nullable symbol anywhere in a sequence prevents the whole sequence from being nullable.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Check factor's own productions for an ε alternative - there isn't one.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed Incident 020: The Phantom ε (a symbol incorrectly marked nullable).")


# --- 4.8.4: Incident C - Missing FOLLOW ---------------------------------------


def _render_incident_missing_follow(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅲️ Incident C: Missing FOLLOW")
    real_follow = sx.FOLLOW.follow_sets["factor"]
    submitted = real_follow - {"PLUS", "MINUS"}
    st.error(f"Submitted (incorrect): FOLLOW(factor) = {{{', '.join(sorted(submitted))}}}")
    st.code("term → factor term_tail\nterm_tail → ε", language=None)
    picked = st.radio("What propagation step was missed?", [
        "term_tail is nullable, so FOLLOW(term) must also propagate into FOLLOW(factor)",
        "factor should never have any FOLLOW tokens",
        "PLUS and MINUS belong only to FOLLOW(expression_tail)",
    ], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("term_tail is nullable"):
            st.success(f"Correct - since term_tail can vanish right after factor, whatever follows term (PLUS, MINUS, ...) can end up right after factor too. Real FOLLOW(factor) = {{{', '.join(sorted(real_follow))}}}.")
            forge.record_incident("021", "The Missing Exit Sign",
                initial_assumption="FOLLOW only needs the FIRST of whatever literally comes next in the production.",
                observed_evidence=f"Submitted FOLLOW(factor) was missing PLUS/MINUS, present in real FOLLOW(factor)={sorted(real_follow)}.",
                diagnosis="term_tail (the region after factor) is nullable, so FOLLOW(term) must propagate into FOLLOW(factor) too.",
                learning_takeaway="A nullable following region means the FOLLOW set of the LHS also becomes a source of the trailing nonterminal's FOLLOW.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Look at what follows factor in `term → factor term_tail`, and whether that region is nullable.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed Incident 021: The Missing Exit Sign (FOLLOW not propagated through a nullable suffix).")


# --- 4.8.5: Incident D - FIRST/FIRST Conflict ---------------------------------


def _render_incident_first_first(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅳️ Incident D: FIRST/FIRST Conflict")
    CG = gm.ID_CONFLICT_GRAMMAR
    _, _, _, pred, table = sx.full_pipeline(CG)
    st.code("\n".join(f"A → {p.rhs_display()}" for p in CG.productions), language=None)
    cell = table.cell("A", "ID")
    st.error(f"M[A, ID] = {[p.rhs_display() for p in cell.productions]}")
    guess = st.text_input("What is the overlapping lookahead token?", key=f"{instance_id}_guess")
    if guess.strip():
        if guess.strip().upper() == "ID":
            st.success("Correct - both productions predict on ID.")
            forge.add_conflict_diagnosis("cf_incident_d", "A", "ID",
                                          [p.rhs_display() for p in cell.productions], "left-factoring resolves it")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Look at the table cell coordinates again.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed Incident 022: The Shared Prefix (a real FIRST/FIRST conflict).")


# --- 4.8.6: Incident E - FIRST/FOLLOW Conflict --------------------------------

_FF_CONFLICT_GRAMMAR = Grammar(
    terminals=frozenset({"c"}),
    nonterminals=frozenset({"S", "A", "B"}),
    productions=(
        Production("S", ("A", "B")),
        Production("A", ("c",)),
        Production("A", ()),
        Production("B", ("c",)),
    ),
    start_symbol="S",
)


def _render_incident_first_follow(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅴️ Incident E: FIRST/FOLLOW Conflict")
    _, _, _, pred, table = sx.full_pipeline(_FF_CONFLICT_GRAMMAR)
    st.code("S → A B\nA → c | ε\nB → c", language=None)
    cell = table.cell("A", "c")
    st.error(f"M[A, c] = {[p.rhs_display() for p in cell.productions]}   status: {cell.status}")
    picked = st.radio("What KIND of conflict is this?", [
        "FIRST/FIRST - two non-ε alternatives of A share a token",
        "FIRST/FOLLOW - A's non-ε alternative and A's ε alternative (predicting on FOLLOW) both reach 'c'",
    ], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("FIRST/FOLLOW"):
            st.success("Correct - A → c predicts on FIRST={c}; A → ε predicts on FOLLOW(A), which contains 'c' because B follows A and FIRST(B)={c}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("A has only ONE non-ε alternative here - the conflict is between that alternative and the ε alternative.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished a FIRST/FOLLOW conflict from a FIRST/FIRST conflict.")


# --- 4.8.7: Incident F - Left Recursion ---------------------------------------


def _render_incident_left_recursion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅵️ Incident F: Left Recursion")
    LG = gm.LEFT_RECURSIVE_EXPR_GRAMMAR
    st.code("E → E PLUS T | T", language=None)
    if st.button("Trace the recursion", key=f"{instance_id}_trace"):
        st.markdown("E ⇒ E PLUS T ⇒ E PLUS T PLUS T ⇒ ... (never reaches a lookahead-establishing token)")
    if st.button("Repair by eliminating direct left recursion", key=f"{instance_id}_repair"):
        elim = tm.eliminate_direct_left_recursion(LG, "E")
        LG2 = tm.apply_direct_left_recursion_elimination(LG, elim)
        st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in LG2.productions if p.lhs in ("E", elim.prime_nonterminal)), language=None)
        forge.add_transformation("t_incident_f", "left_recursion_elimination", "E", "Incident F repair")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Diagnosed Incident 023: The Recursive Spiral, and repaired it.")


# --- 4.8.8: Incident G - Left Factoring ---------------------------------------


def _render_incident_left_factoring(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅶️ Incident G: Left Factoring")
    CG = gm.ID_CONFLICT_GRAMMAR
    st.code("\n".join(f"A → {p.rhs_display()}" for p in CG.productions), language=None)
    if st.button("Left-factor A", key=f"{instance_id}_factor"):
        factoring = tm.left_factor(CG, "A")
        CG2 = tm.apply_left_factoring(CG, factoring)
        _, _, _, _, table2 = sx.full_pipeline(CG2)
        st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in CG2.productions), language=None)
        st.markdown(f"M[A, ID] is now **{table2.cell('A', 'ID').status}**")
        forge.add_transformation("t_incident_g", "left_factor", "A", "Incident G repair")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Diagnosed Incident 022's twin and repaired it via left factoring, then recomputed FIRST/FOLLOW/prediction/table.")


# --- 4.8.9: Transfer Grammar ---------------------------------------------------


def _render_transfer_grammar(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌍 Transfer Grammar")
    st.warning("This is an UNFAMILIAR miniature language - it is NOT ForgeLang.")
    TG = gm.TRANSFER_GRAMMAR
    st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in TG.productions), language=None)
    shared = tm.detect_shared_prefix(TG, "command")
    guess = st.text_input("What shared prefix causes a prediction problem?", key=f"{instance_id}_guess")
    if guess.strip():
        if tuple(guess.split()) == shared:
            st.success(f"Correct: {' '.join(shared)}")
            factoring = tm.left_factor(TG, "command")
            TG2 = tm.apply_left_factoring(TG, factoring)
            _, _, follow2, pred2, table2 = sx.full_pipeline(TG2)
            st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in TG2.productions), language=None)
            st.markdown(f"M[command, SET] = **{table2.cell('command','SET').status}**   "
                        f"M[command, SHOW] = **{table2.cell('command','SHOW').status}**")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Compare the two SET-prefixed alternatives symbol by symbol.")
    if is_complete(instance_id):
        st.caption("✓ Transferred left-factoring skill to a genuinely unfamiliar grammar.")


# --- 4.8.10: ForgeLang Prediction Review --------------------------------------


def _render_forgelang_review(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔎 ForgeLang Prediction Review")
    nt = st.selectbox("Inspect nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    st.markdown(f"**Nullable:** {sx.NULLABLE.is_nullable(nt)}")
    st.markdown(f"**FIRST:** {sorted(sx.FIRST.first_sets[nt])}")
    st.markdown(f"**FOLLOW:** {sorted(sx.FOLLOW.follow_sets[nt])}")
    for p in _G.productions_for(nt):
        st.markdown(f"- `{p.rhs_display()}` → PREDICT = {sorted(sx.PREDICTION[p].prediction_set)}")
    seen = st.session_state.setdefault(f"{instance_id}_seen", set())
    seen.add(nt)
    if len(seen) >= 4:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Reviewed real evidence (not a summary report) for at least four ForgeLang nonterminals.")


# --- 4.8.11: Freeze the Prediction Specification ------------------------------


def _render_freeze_prediction_spec(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧊 Freeze the Prediction Specification")
    st.markdown(f"**Conflicts remaining in ForgeLang's real grammar:** {len(sx.LL1_REPORT.conflict_cells)}")
    if st.button("Freeze the Parser Prediction Specification", key=f"{instance_id}_freeze"):
        forge.set_prediction_strategy("LL(1) predictive parsing (one-token lookahead)")
        forge.set_normalized_grammar_reference("Arc 3 syntax_contract (frozen_for_parser_development)")
        forge.set_parser_ready_grammar_status("identical to Arc 3 grammar - already LL(1), no transformation needed")
        forge.set_prediction_spec_status("frozen_for_parser_execution")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success(
            "The compiler now knows what production to choose when it sees the next token.\n\n"
            "The next challenge is teaching the parser how to carry out those decisions while remembering the unfinished structure."
        )
        st.caption("✓ Froze the Parser Prediction Specification.")
