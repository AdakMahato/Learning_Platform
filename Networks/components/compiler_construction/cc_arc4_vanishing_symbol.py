"""Mission 4.3 "The Vanishing Symbol": nullable, formalized - direct
nullability, indirect nullability through a chain, sequence nullability,
one-blocker-prevents-it, the dependency graph, and real fixed-point
iteration shown step by step (never faked, Part 63).

Modes via config["mode"]:
    "empty_production"      - 4.3.1
    "define_nullable"       - 4.3.2
    "direct_nullability"    - 4.3.3
    "indirect_nullability"  - 4.3.4
    "sequence_nullability"  - 4.3.5
    "one_blocker"           - 4.3.6
    "dependency_graph"      - 4.3.7
    "fixed_point"           - 4.3.8
    "why_nullable_matters"  - 4.3.9
    "nullable_test_bench"   - 4.3.10
    "break_the_analysis"    - 4.3.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction.cc_arc3_grammar_model import Grammar, Production
from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc4_first_nullable_model as fn

_NAMESPACE = "cc_arc4_vanishing_symbol"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "empty_production": _render_empty_production,
        "define_nullable": _render_define_nullable,
        "direct_nullability": _render_direct_nullability,
        "indirect_nullability": _render_indirect_nullability,
        "sequence_nullability": _render_sequence_nullability,
        "one_blocker": _render_one_blocker,
        "dependency_graph": _render_dependency_graph,
        "fixed_point": _render_fixed_point,
        "why_nullable_matters": _render_why_nullable_matters,
        "nullable_test_bench": _render_nullable_test_bench,
        "break_the_analysis": _render_break_the_analysis,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc4_vanishing_symbol mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 4.3.1: The Empty Production ----------------------------------------------


def _render_empty_production(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ∅ The Empty Production")
    st.code("expression_tail → ε", language=None)
    st.caption("You met this earlier as 'the problem child'. Now we give it a name.")
    if st.button("Revisit expression_tail → ε", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Revisited the ε production that motivates this mission.")


# --- 4.3.2: Define Nullable ---------------------------------------------------


def _render_define_nullable(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📖 Define Nullable")
    st.info("**nullable(A)** iff **A ⇒\\* ε**  —  plain language: A can, through some chain of real derivation steps, completely disappear.")
    if st.button("I understand the definition of nullable", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Formal definition of nullable introduced.")


# --- 4.3.3: Direct Nullability ------------------------------------------------


def _render_direct_nullability(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 1️⃣ Direct Nullability")
    st.code("A → ε", language=None)
    st.markdown("**A ⇒ ε**  (one step - the production IS ε)")
    st.success("Therefore nullable(A) = true")
    if st.button("I see direct nullability", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Direct nullability: A → ε makes A nullable in one step.")


# --- 4.3.4: Indirect Nullability ----------------------------------------------


def _render_indirect_nullability(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 2️⃣ Indirect Nullability")
    st.code("A → B\nB → ε", language=None)
    st.markdown("**A ⇒ B ⇒ ε**")
    st.success("Therefore nullable(A) = true - even though A itself has no ε production.")
    if st.button("I see indirect nullability", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Indirect nullability: A depends on B's nullability, not its own ε production.")


# --- 4.3.5: Sequence Nullability ----------------------------------------------


def _render_sequence_nullability(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔗 Sequence Nullability")
    st.code("A → B C\nB → ε\nC → ε", language=None)
    st.markdown("**A ⇒ B C ⇒ ε C ⇒ ε**")
    st.success("Both B and C must be nullable for A → B C to be nullable.")
    if st.button("I see sequence nullability", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ A sequence is nullable only if EVERY symbol in it is nullable.")


# --- 4.3.6: One Blocker Prevents Nullability ----------------------------------


def _render_one_blocker(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚧 One Blocker Prevents Nullability")
    BG = Grammar(terminals=frozenset({"d"}), nonterminals=frozenset({"A", "B", "C", "D"}),
                 productions=(Production("A", ("B", "C", "D")), Production("B", ()), Production("C", ()), Production("D", ("d",))),
                 start_symbol="A")
    nullable, _, _, _, _ = sx.full_pipeline(BG)
    st.code("A → B C D\nB → ε\nC → ε\nD → d   (D is NOT nullable)", language=None)
    picked = st.radio("Is A nullable?", ["Yes", "No"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked == "No":
            st.success("Correct - D can never vanish, so no matter what B and C do, A → B C D always leaves at least the terminal 'd' behind.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("D is not nullable (D → d only), so A cannot fully disappear.")
    check_nullable = nullable.is_nullable("A")
    st.caption(f"(Engine check: nullable(A) = {check_nullable})")
    if is_complete(instance_id):
        st.caption("✓ Saw exactly why ONE non-nullable symbol blocks the whole sequence.")


# --- 4.3.7: Nullable Dependency Graph -----------------------------------------


def _render_dependency_graph(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🕸️ Nullable Dependency Graph")
    st.code("A depends on: B, C\nC depends on: D", language=None)
    st.markdown("If D becomes nullable, C can become nullable; if C AND B are both nullable, A can become nullable. Nullability PROPAGATES along these dependencies.")
    if st.button("I see how nullability propagates through dependencies", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Nullability is a propagated property, not an isolated fact about one production.")


# --- 4.3.8: Fixed-Point Iteration ---------------------------------------------


def _render_fixed_point(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔁 Fixed-Point Iteration")
    nullable = sx.NULLABLE
    st.caption("ForgeLang's REAL nullable computation, iteration by iteration (never faked):")
    for it in nullable.iterations:
        added = list(it.newly_added) or "(none - fixed point reached)"
        st.markdown(f"**Iteration {it.iteration}:** newly nullable = {added}")
    st.success(f"Converged. Final nullable set: {sorted(nullable.nullable)}")
    if st.button("I understand what 'no changes' means here", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched a real fixed-point computation converge, iteration by iteration.")


# --- 4.3.9: Why Nullable Matters to FIRST -------------------------------------


def _render_why_nullable_matters(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌉 Why Nullable Matters to FIRST")
    st.code("A → B C", language=None)
    st.markdown("If B is nullable, FIRST(A) cannot stop after inspecting B alone - B might contribute nothing, so the search MUST continue into C.")
    picked = st.radio("If B were NOT nullable, would we ever need to look at C to compute FIRST(A)?",
                       ["Yes, always", "No - FIRST(A) would just be FIRST(B)"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success("Correct - nullability is EXACTLY what forces FIRST's search to keep going past a symbol.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("If B could never vanish, whatever begins B always begins A → B C - there'd be no reason to look further.")
    if is_complete(instance_id):
        st.caption("✓ Connected nullable directly to why FIRST's sequence algorithm needs it.")


# --- 4.3.10: Nullable Test Bench -----------------------------------------------


def _render_nullable_test_bench(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧪 Nullable Test Bench")
    targets = ["statement_list", "expression_tail", "term_tail", "expression", "term", "factor", "statement"]
    all_correct = True
    for nt in targets:
        pick = st.radio(f"`{nt}` — nullable?", ["Nullable", "Not nullable"], key=f"{instance_id}_{nt}", index=None, horizontal=True)
        if pick is None:
            all_correct = False
        elif (pick == "Nullable") != sx.NULLABLE.is_nullable(nt):
            all_correct = False
    if st.button("Check my classifications", key=f"{instance_id}_check"):
        if all_correct:
            st.success("All correct - matches ForgeLang's real, computed nullable set exactly.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("At least one classification is wrong. Inspect the actual productions for evidence.")
    if is_complete(instance_id):
        st.caption("✓ Correctly classified every listed symbol against real derivation evidence.")


# --- 4.3.11: Break the Analysis -----------------------------------------------


def _render_break_the_analysis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💥 Break the Analysis")
    st.caption("Sandbox-only experiment (never touches the canonical grammar): remove `expression_tail → ε` and see what breaks.")
    broken = Grammar(
        terminals=_G.terminals, nonterminals=_G.nonterminals,
        productions=tuple(p for p in _G.productions if not (p.lhs == "expression_tail" and p.rhs == ())),
        start_symbol=_G.start_symbol,
    )
    b_nullable, b_first, b_follow, _, _ = sx.full_pipeline(broken)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Before (real ForgeLang grammar):**")
        st.markdown(f"nullable(expression_tail) = {sx.NULLABLE.is_nullable('expression_tail')}")
        st.markdown(f"FIRST(expression_tail) = {sorted(sx.FIRST.first_sets['expression_tail'])}")
        st.markdown(f"nullable(expression) = {sx.NULLABLE.is_nullable('expression')}")
    with col2:
        st.markdown("**After removing expression_tail → ε:**")
        st.markdown(f"nullable(expression_tail) = {b_nullable.is_nullable('expression_tail')}")
        st.markdown(f"FIRST(expression_tail) = {sorted(b_first.first_sets['expression_tail'])}")
        st.markdown(f"nullable(expression) = {b_nullable.is_nullable('expression')}")
    st.warning("Removing one ε production changed nullable AND FIRST for expression_tail. Later, FOLLOW will change too - this is the propagation chain you just mapped.")
    if st.button("I see how nullable → FIRST → FOLLOW all shift together", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Broke and compared a bounded experimental copy of the grammar - the canonical grammar was never touched.")
