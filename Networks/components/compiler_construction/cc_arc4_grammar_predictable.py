"""Mission 4.5 "Make the Grammar Predictable": FIRST/FIRST conflicts, left
factoring, and left recursion (direct + indirect) - and their elimination.
Also hosts the "LL(1) Grammar Workshop" Sandbox tool (mode "ll1_workshop")
and the Grammar Transformation Workbench visual.

Modes via config["mode"]:
    "two_productions_one_lookahead" - 4.5.1
    "first_first_conflict"          - 4.5.2
    "conflict_evidence"             - 4.5.3
    "left_factoring_motivation"     - 4.5.4
    "left_factoring_transformation" - 4.5.5
    "left_factoring_workshop"       - 4.5.6
    "left_recursion_appears"        - 4.5.7
    "direct_left_recursion"         - 4.5.8
    "eliminate_direct_left_recursion" - 4.5.9
    "indirect_left_recursion"       - 4.5.10
    "ll1_readiness"                 - 4.5.11
    "ll1_workshop"                  - Sandbox
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction.cc_arc3_grammar_model import Grammar, Production
from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc4_prediction_model as pm
from components.compiler_construction import cc_arc4_transform_model as tm
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc4_grammar_predictable"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "two_productions_one_lookahead": _render_two_productions,
        "first_first_conflict": _render_first_first_conflict,
        "conflict_evidence": _render_conflict_evidence,
        "left_factoring_motivation": _render_left_factoring_motivation,
        "left_factoring_transformation": _render_left_factoring_transformation,
        "left_factoring_workshop": _render_left_factoring_workshop,
        "left_recursion_appears": _render_left_recursion_appears,
        "direct_left_recursion": _render_direct_left_recursion,
        "eliminate_direct_left_recursion": _render_eliminate_direct_left_recursion,
        "indirect_left_recursion": _render_indirect_left_recursion,
        "ll1_readiness": _render_ll1_readiness,
        "ll1_workshop": _render_ll1_workshop_sandbox,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc4_grammar_predictable mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 4.5.1: Two Productions, One Lookahead ------------------------------------


def _render_two_productions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚔️ Two Productions, One Lookahead")
    CG = gm.ID_CONFLICT_GRAMMAR
    a, b = CG.productions
    st.code(f"A → {a.rhs_display()}\nA → {b.rhs_display()}", language=None)
    from components.compiler_construction import cc_arc4_first_nullable_model as fn
    n2, f2, _, _, _ = sx.full_pipeline(CG)
    first_a = fn.first_of_sequence(a.rhs, CG, f2.first_sets, n2).first
    first_b = fn.first_of_sequence(b.rhs, CG, f2.first_sets, n2).first
    overlap = first_a & first_b
    st.markdown(f"FIRST(production 1) = {{{', '.join(sorted(first_a))}}}   FIRST(production 2) = {{{', '.join(sorted(first_b))}}}")
    if overlap:
        st.error(f"Overlap found: {{{', '.join(sorted(overlap))}}}")
    if st.button("I see the overlap", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Found a real, non-empty FIRST/FIRST intersection between two productions of the same nonterminal.")


# --- 4.5.2: FIRST/FIRST Conflict (hypothetical statement grammar) ------------


def _render_first_first_conflict(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💥 FIRST/FIRST Conflict")
    st.warning("This is a parser-design HYPOTHETICAL, not a change to canonical ForgeLang.")
    HG = gm.HYPOTHETICAL_STATEMENT_GRAMMAR
    action = HG.productions_for("action")[0]
    assignment = HG.productions_for("assignment_v2")[0]
    st.code(f"statement_v2 → action | assignment_v2\naction → {action.rhs_display()}\nassignment_v2 → {assignment.rhs_display()}", language=None)
    _, first, _, _, _ = sx.full_pipeline(HG)
    st.markdown(f"FIRST(action) = {{{', '.join(sorted(first.first_sets['action']))}}}")
    st.markdown(f"FIRST(assignment_v2) = {{{', '.join(sorted(first.first_sets['assignment_v2']))}}}")
    overlap = first.first_sets['action'] & first.first_sets['assignment_v2']
    picked = st.radio("Can one lookahead token select between statement_v2's two alternatives immediately?",
                       ["Yes, always", "No - IDENTIFIER predicts both"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No") and overlap:
            st.success(f"Correct - intersection = {{{', '.join(sorted(overlap))}}}. ForgeLang's REAL grammar avoids this entirely (statement uses INT/IDENTIFIER/PRINT, never two alternatives starting the same way).")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Compute FIRST for both alternatives and compare.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed a FIRST/FIRST conflict in a controlled hypothetical grammar.")


# --- 4.5.3: Conflict Evidence -------------------------------------------------


def _render_conflict_evidence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔍 Conflict Evidence")
    CG = gm.ID_CONFLICT_GRAMMAR
    _, first, _, pred, table = sx.full_pipeline(CG)
    a, b = CG.productions
    cell = table.cell("A", "ID")
    st.markdown(f"**Nonterminal:** A")
    st.markdown(f"**Production A:** {a.rhs_display()}  PREDICT = {{{', '.join(sorted(pred[a].prediction_set))}}}")
    st.markdown(f"**Production B:** {b.rhs_display()}  PREDICT = {{{', '.join(sorted(pred[b].prediction_set))}}}")
    st.markdown(f"**Overlapping lookahead:** {{{', '.join(sorted(pred[a].prediction_set & pred[b].prediction_set))}}}")
    st.error(f"Table status at M[A, ID]: {cell.status}")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected full structured conflict evidence, not just a 'CONFLICT' label.")


# --- 4.5.4: Left Factoring Motivation -----------------------------------------


def _render_left_factoring_motivation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🤔 Left Factoring Motivation")
    st.code("A → α β\nA → α γ", language=None)
    st.markdown("Both alternatives require α FIRST. One token of lookahead cannot distinguish them until α has already been matched - the decision-relevant information (β vs γ) comes AFTER the shared part.")
    if st.button("I see why the shared prefix defeats one-token prediction", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Motivated left factoring: shared prefixes hide the distinguishing token.")


# --- 4.5.5: Left Factoring Transformation -------------------------------------


def _render_left_factoring_transformation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔧 Left Factoring Transformation")
    CG = gm.ID_CONFLICT_GRAMMAR
    factoring = tm.left_factor(CG, "A")
    st.markdown("**Before:**")
    st.code("\n".join(f"A → {p.rhs_display()}" for p in CG.productions), language=None)
    for step in factoring.steps:
        st.markdown(f"- {step}")
    st.markdown("**After:**")
    CG2 = tm.apply_left_factoring(CG, factoring)
    st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in CG2.productions), language=None)
    _, _, _, _, table2 = sx.full_pipeline(CG2)
    st.success(f"M[A, ID] is now {table2.cell('A', 'ID').status}")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched every step of left factoring, then recomputed prediction to confirm the conflict is gone.")


# --- 4.5.6: Left Factoring Workshop -------------------------------------------


def _render_left_factoring_workshop(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏭 Left Factoring Workshop")
    TG = gm.TRANSFER_GRAMMAR
    st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in TG.productions_for("command")), language=None)
    guess = st.text_input("What is the shared prefix (space-separated symbols)?", key=f"{instance_id}_guess")
    if guess.strip():
        real_prefix = tm.detect_shared_prefix(TG, "command")
        submitted = tuple(guess.split())
        if submitted == real_prefix:
            st.success(f"Correct: {' '.join(real_prefix)}")
            factoring = tm.left_factor(TG, "command")
            st.markdown("**Transformed grammar:**")
            TG2 = tm.apply_left_factoring(TG, factoring)
            st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in TG2.productions_for("command") + TG2.productions_for(factoring.prime_nonterminal)), language=None)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Not quite - the real shared prefix is {len(real_prefix)} symbol(s) long.")
    if is_complete(instance_id):
        st.caption("✓ Applied left factoring to a bounded grammar and validated the shared prefix.")


# --- 4.5.7: Left Recursion Appears --------------------------------------------


def _render_left_recursion_appears(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌀 Left Recursion Appears")
    st.code("E → E PLUS T\n  | T", language=None)
    st.markdown("**E ⇒ E PLUS T ⇒ E PLUS T PLUS T ⇒ E PLUS T PLUS T PLUS T ⇒ ...**")
    st.warning("The recursive branch expands E again and again WITHOUT ever establishing a token-leading path - there's no terminal at the front to predict from.")
    if st.button("I see why this expansion never resolves to a lookahead", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched a left-recursive expansion fail to establish a predictable lookahead.")


# --- 4.5.8: Direct Left Recursion ---------------------------------------------


def _render_direct_left_recursion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 Direct Left Recursion")
    st.info("**Direct left recursion:** A ⇒ A α for some production A → A α (the SAME nonterminal reappears as the very first symbol).")
    LG = gm.LEFT_RECURSIVE_EXPR_GRAMMAR
    candidates = ["E", "T"]
    picked = st.multiselect("Which nonterminal(s) below have direct left recursion?", candidates, key=f"{instance_id}_picked")
    if picked:
        real = {nt for nt in candidates if tm.has_direct_left_recursion(LG, nt)}
        if set(picked) == real:
            st.success(f"Correct - {sorted(real)}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Check each nonterminal's productions for one whose RHS begins with itself.")
    if is_complete(instance_id):
        st.caption("✓ Correctly detected direct left recursion by inspecting real production structure.")


# --- 4.5.9: Eliminate Direct Left Recursion -----------------------------------


def _render_eliminate_direct_left_recursion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛠️ Eliminate Direct Left Recursion")
    LG = gm.LEFT_RECURSIVE_EXPR_GRAMMAR
    elim = tm.eliminate_direct_left_recursion(LG, "E")
    st.markdown("**Before:**")
    st.code("\n".join(f"E → {p.rhs_display()}" for p in LG.productions_for("E")), language=None)
    for step in elim.steps:
        st.markdown(f"- {step}")
    LG2 = tm.apply_direct_left_recursion_elimination(LG, elim)
    st.markdown("**After:**")
    st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in LG2.productions if p.lhs in ("E", elim.prime_nonterminal)), language=None)
    st.info("Important: this is NOT claiming the parse trees are identical. The helper nonterminal encodes the same repetition using different structure - later AST construction must fold it back into the intended left-associative shape (exactly like Arc 3's expression_tail did for +/-/*//).")
    if st.button("I understand this preserves the repetition, not tree shape", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Eliminated direct left recursion step by step, with the associativity caveat made explicit.")


# --- 4.5.10: Indirect Left Recursion ------------------------------------------


def _render_indirect_left_recursion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔄 Indirect Left Recursion")
    IRG = gm.INDIRECT_LEFT_RECURSIVE_GRAMMAR
    st.code("A → B a\nB → A b", language=None)
    st.markdown("**A ⇒ B a ⇒ A b a ⇒ B a b a ⇒ ...**  - A returns to itself THROUGH B, not directly.")
    cycles = tm.detect_indirect_left_recursion(IRG)
    picked = st.radio("Does A have DIRECT left recursion (A → A ...)?", ["Yes", "No - it's indirect, through B"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success(f"Correct. Detected cycle: {' → '.join(cycles[0].cycle) if cycles else '(none)'}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Look at A's own productions - none of them start with A directly.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished indirect left recursion from direct, and traced the real cycle.")


# --- 4.5.11: LL(1) Readiness ---------------------------------------------------


def _render_ll1_readiness(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ LL(1) Readiness")
    st.info("A grammar is **LL(1)-compatible** when every nonterminal/lookahead pair identifies AT MOST ONE production.")
    st.markdown("**FIRST/FIRST conflict:** two alternatives of the SAME nonterminal share a starting token directly.")
    st.markdown("**FIRST/FOLLOW conflict:** one alternative's FIRST overlaps with another (often the ε) alternative's FOLLOW-based prediction.")
    report = sx.LL1_REPORT
    st.success(f"ForgeLang's real parser-ready grammar: {len(report.conflict_cells)} conflicts found -> "
               f"{'LL(1)-compatible for this grammar' if report.is_ll1_for_this_grammar else 'NOT yet LL(1)-compatible'}.")
    forge.set_prediction_strategy("LL(1) predictive parsing (one-token lookahead)")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Distinguished FIRST/FIRST from FIRST/FOLLOW conflicts, before the full table is built.")


# --- Sandbox: LL(1) Grammar Workshop ------------------------------------------


def _render_ll1_workshop_sandbox(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏭 LL(1) Grammar Workshop")
    st.caption("Experiment with the conflict/left-recursion fixture grammars. Nothing here touches ForgeLang's canonical grammar.")
    choice = st.selectbox("Choose a fixture grammar", ["FIRST/FIRST conflict (ID X | ID Y)", "Direct left recursion (E → E + T | T)", "Transfer grammar (SET/SHOW)"], key=f"{instance_id}_choice")
    if choice.startswith("FIRST/FIRST"):
        G2 = gm.ID_CONFLICT_GRAMMAR
        nt = "A"
    elif choice.startswith("Direct"):
        G2 = gm.LEFT_RECURSIVE_EXPR_GRAMMAR
        nt = "E"
    else:
        G2 = gm.TRANSFER_GRAMMAR
        nt = "command"
    _, _, _, pred2, table2 = sx.full_pipeline(G2)
    st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in G2.productions), language=None)
    conflicts = table2.conflicts()
    if conflicts:
        st.error(f"{len(conflicts)} conflict cell(s) found.")
        for c in conflicts:
            st.markdown(f"- M[{c.nonterminal}, {c.lookahead}]: {[p.rhs_display() for p in c.productions]}")
    if tm.has_direct_left_recursion(G2, nt):
        st.warning(f"{nt} has direct left recursion.")
        if st.button(f"Eliminate direct left recursion on {nt}", key=f"{instance_id}_elim"):
            elim = tm.eliminate_direct_left_recursion(G2, nt)
            G3 = tm.apply_direct_left_recursion_elimination(G2, elim)
            st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in G3.productions if p.lhs in (nt, elim.prime_nonterminal)), language=None)
            # Recompute the FULL pipeline on the TRANSFORMED grammar G3 - the
            # conflict list above was computed for G2 and must never be shown
            # as if it still described the grammar after this transformation.
            _, _, _, _, table3 = sx.full_pipeline(G3)
            new_conflicts = table3.conflicts()
            if new_conflicts:
                st.warning(f"{len(new_conflicts)} conflict cell(s) remain in the transformed grammar.")
            else:
                st.success("Recomputed the table for the transformed grammar: no conflicts remain.")
    shared = tm.detect_shared_prefix(G2, nt)
    if shared:
        st.warning(f"{nt} has a shared prefix: {' '.join(shared)}")
        if st.button(f"Left-factor {nt}", key=f"{instance_id}_factor"):
            factoring = tm.left_factor(G2, nt)
            G3 = tm.apply_left_factoring(G2, factoring)
            st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in G3.productions if p.lhs in (nt, factoring.prime_nonterminal)), language=None)
            # Recompute the FULL pipeline on the TRANSFORMED grammar G3 - see
            # the matching comment in the elimination branch above.
            _, _, _, _, table3 = sx.full_pipeline(G3)
            new_conflicts = table3.conflicts()
            if new_conflicts:
                st.warning(f"{len(new_conflicts)} conflict cell(s) remain in the transformed grammar.")
            else:
                st.success("Recomputed the table for the transformed grammar: no conflicts remain.")
    if not conflicts and not tm.has_direct_left_recursion(G2, nt) and not shared:
        st.success(f"{nt} is already conflict-free with no detected left recursion or shared prefix.")
