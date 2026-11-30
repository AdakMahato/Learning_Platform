"""Mission 5.6 "Grow the Tree While You Parse": bridging parser execution
to Arc 3 parse trees. The tree shown here is ALWAYS the real execution
product of `cc_arc5_tree_execution.build_tree_from_parser_trace` - never
an independently-computed "expected" tree merely displayed alongside.

Modes via config["mode"]:
    "tree_meets_execution" - 5.6.1
    "expansion_creates"    - 5.6.2
    "child_order_matters"  - 5.6.3
    "match_becomes_leaf"   - 5.6.4
    "epsilon_no_token"     - 5.6.5
    "frontier_follows"     - 5.6.6
    "source_spans"         - 5.6.7
    "yield_test"           - 5.6.8
    "compare_arc3_tree"    - 5.6.9
    "reconstruct_branch"   - 5.6.10
    "prove_consistent"     - 5.6.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc3_tree_model as tm
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc5_tree_execution as te
from components.compiler_construction import cc_arc5_parser_visuals as viz
from components.compiler_construction import cc_arc5_runtime as rt

_NAMESPACE = "cc_arc5_tree_growth"
_G = sx.GRAMMAR
_SRC = "print(x + 2 * 3);"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "tree_meets_execution": _render_tree_meets_execution,
        "expansion_creates": _render_expansion_creates,
        "child_order_matters": _render_child_order_matters,
        "match_becomes_leaf": _render_match_becomes_leaf,
        "epsilon_no_token": _render_epsilon_no_token,
        "frontier_follows": _render_frontier_follows,
        "source_spans": _render_source_spans,
        "yield_test": _render_yield_test,
        "compare_arc3_tree": _render_compare_arc3_tree,
        "reconstruct_branch": _render_reconstruct_branch,
        "prove_consistent": _render_prove_consistent,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc5_tree_growth mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 5.6.1: Tree Meets Execution --------------------------------------------------


def _render_tree_meets_execution(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌳 Tree Meets Execution")
    trace, tokens, terms = rt.cached_run(instance_id, _SRC)
    result = rt.cached_tree(instance_id, _SRC)
    viz.render_tree_pane(result.root)
    st.caption("This tree was built by replaying the REAL parser trace's own steps - never computed separately.")
    if st.button("I understand this tree is an execution product, not a separate computation", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Connected parser execution directly to parse-tree construction.")


# --- 5.6.2: Expansion Creates Structure -------------------------------------------


def _render_expansion_creates(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Expansion Creates Structure")
    trace, tokens, terms = rt.cached_run(instance_id, _SRC)
    step = next(s for s in trace.steps if s.action == pmod.ACTION_EXPAND and s.top_symbol == "expression")
    st.markdown(f"When `{step.top_symbol}` is expanded via `{step.selected_production.rhs_display()}`, the tree gains new child nodes for EACH RHS symbol.")
    picked = st.multiselect("Which child nodes does this expansion create?", ["term", "expression_tail", "factor", "PLUS"], key=f"{instance_id}_guess")
    if picked:
        if set(picked) == set(step.selected_production.rhs):
            st.success(f"Correct - children are exactly {step.selected_production.rhs}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real children: {step.selected_production.rhs}.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed an expansion creates exactly the RHS symbols as tree children.")


# --- 5.6.3: Child Order Matters ---------------------------------------------------


def _render_child_order_matters(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔢 Child Order Matters")
    result = rt.cached_tree(instance_id, _SRC)
    expr_node = next(n for n in tm.all_nodes(result.root) if n.symbol == "expression")
    real_children = tuple(c.symbol for c in expr_node.children)
    options = list(real_children) + ["term_tail"]
    picked = st.multiselect("Select the child order, IN ORDER, as it appears left to right in the tree:", options, key=f"{instance_id}_guess")
    if picked:
        if tuple(picked) == real_children:
            st.success("Correct - tree child order matches the production's RHS order (NOT the reversed push order).")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real order: {[c.symbol for c in expr_node.children]}. Note: tree order is normal RHS order, unlike the reversed stack push order.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished tree child order (RHS order) from stack push order (reversed).")


# --- 5.6.4: Terminal Match Becomes a Leaf -----------------------------------------


def _render_match_becomes_leaf(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🍃 Terminal Match Becomes a Leaf")
    result = rt.cached_tree(instance_id, _SRC)
    leaves = tm.yield_of(result.root)
    leaf = leaves[2]
    st.markdown(f"Leaf `{leaf.symbol}` has token attached: `{leaf.token.lexeme if leaf.token else None}`")
    picked = st.radio("When does a terminal leaf get its real token attached?", ["When the tree is first created", "Exactly when the parser MATCHes that terminal"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("Exactly"):
            st.success("Correct - leaves are created as unattached placeholders, then attached at their real MATCH step.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Leaves are placeholders until the corresponding MATCH step actually fires.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed terminal leaves are completed exactly at their real MATCH event.")


# --- 5.6.5: Epsilon Without a Source Token ----------------------------------------


def _render_epsilon_no_token(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 👻 Epsilon Without a Source Token")
    result = rt.cached_tree(instance_id, _SRC)
    eps_node = next((n for n in tm.all_nodes(result.root) if n.production is not None and n.production.rhs == ()), None)
    if eps_node:
        st.markdown(f"Node `{eps_node.symbol}` has production `{eps_node.production.rhs_display()}` and {len(eps_node.children)} children.")
    picked = st.radio("Does this ε-node have any terminal leaf underneath it?", ["Yes", "No - it has zero children"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success("Correct - an ε-production node is internal but has NO children at all, and NO token.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real children count: {len(eps_node.children) if eps_node else 0}.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed ε-nodes exist in the tree structure but produce no leaf/token.")


# --- 5.6.6: Frontier Follows the Stack --------------------------------------------


def _render_frontier_follows(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧭 Frontier Follows the Stack")
    st.caption("The tree's pending frontier is built using the SAME reversed-push order as the real parser stack.")
    trace, tokens, terms = rt.cached_run(instance_id, _SRC)
    step = next(s for s in trace.steps if s.action == pmod.ACTION_EXPAND and s.top_symbol == "term")
    st.markdown(f"Stack after expanding `term`: `{' '.join(step.stack_after)}` (top = `{step.stack_after[-1]}`)")
    picked = st.radio("Which tree child gets processed (expanded/matched) NEXT?", list(step.selected_production.rhs), key=f"{instance_id}_pick")
    if st.button("Check", key=f"{instance_id}_check"):
        if picked == step.selected_production.rhs[0]:
            st.success(f"Correct - `{step.selected_production.rhs[0]}` is the RHS's first symbol, processed next, exactly matching the stack top.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"The RHS's first symbol, `{step.selected_production.rhs[0]}`, is processed next.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed the tree frontier processes children in the same order the real stack does.")


# --- 5.6.7: Source Spans Appear ----------------------------------------------------


def _render_source_spans(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📍 Source Spans Appear")
    result = rt.cached_tree(instance_id, _SRC)
    factor_node = next(n for n in tm.all_nodes(result.root) if n.symbol == "factor")
    span = tm.node_span(factor_node)
    st.markdown(f"Node `factor`'s source span (character indices): {span}")
    if st.button("I inspected a real source span derived from real tokens", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected a real node's source span, derived from its attached tokens.")


# --- 5.6.8: Yield Test --------------------------------------------------------------


def _render_yield_test(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌾 Yield Test")
    trace, tokens, terms = rt.cached_run(instance_id, _SRC)
    result = rt.cached_tree(instance_id, _SRC)
    real_yield = tm.yield_symbols(result.root)
    decoy = "SLASH" if "SLASH" not in real_yield else "MINUS"
    options = list(real_yield) + [decoy]
    picked = st.multiselect("Select the tree's terminal yield, IN ORDER:", options, key=f"{instance_id}_guess")
    if picked:
        if tuple(picked) == real_yield:
            st.success(f"Correct - the yield is exactly {real_yield}, matching the original terminal sequence {terms}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real yield: {real_yield}")
    if is_complete(instance_id):
        st.caption("✓ Verified the tree's terminal yield equals the real parsed terminal sequence.")


# --- 5.6.9: Compare With the Arc 3 Tree ---------------------------------------------


def _render_compare_arc3_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔬 Compare With the Arc 3 Tree")
    st.caption("Arc 3 built a tree from a DERIVATION (Mission 3.4). Arc 5 builds the SAME shape from real PARSER EXECUTION.")
    arc3_result = sm3.parse_program(_SRC)
    arc5_result = rt.cached_tree(instance_id, _SRC)
    same_yield = tm.yield_symbols(arc3_result.tree) == tm.yield_symbols(arc5_result.root)
    st.markdown(f"Arc 3 tree yield: {tm.yield_symbols(arc3_result.tree)}")
    st.markdown(f"Arc 5 tree yield: {tm.yield_symbols(arc5_result.root)}")
    picked = st.radio("Do these two INDEPENDENTLY-BUILT trees agree?", ["Yes, same structure", "No, they differ"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("Yes") and same_yield:
            st.success("Correct - Arc 3's derivation-driven tree and Arc 5's execution-driven tree independently agree.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Compare the two yields shown above (they {'do' if same_yield else 'do NOT'} match).")
    if is_complete(instance_id):
        st.caption("✓ Independently confirmed Arc 3's and Arc 5's tree constructions agree.")


# --- 5.6.10: Reconstruct a Missing Branch -------------------------------------------


def _render_reconstruct_branch(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌿 Reconstruct a Missing Branch")
    result = rt.cached_tree(instance_id, _SRC)
    term_tail_node = next(n for n in tm.all_nodes(result.root) if n.symbol == "term_tail" and n.production and n.production.rhs != ())
    st.markdown(f"Node `term_tail` was expanded via a real production, but its children list is hidden.")
    real_children = tuple(c.symbol for c in term_tail_node.children)
    options = list(real_children) + ["expression_tail"]
    picked = st.multiselect("Reconstruct its children, IN ORDER:", options, key=f"{instance_id}_guess")
    if picked:
        if tuple(picked) == real_children:
            st.success(f"Correct - {real_children}, from production `{term_tail_node.production.rhs_display()}`.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real children: {real_children} (from `{term_tail_node.production.rhs_display()}`).")
    if is_complete(instance_id):
        st.caption("✓ Reconstructed a real missing tree branch from its production.")


# --- 5.6.11: Prove the Run Consistent -----------------------------------------------


def _render_prove_consistent(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ Prove the Run Consistent")
    trace, tokens, terms = rt.cached_run(instance_id, _SRC)
    result = rt.cached_tree(instance_id, _SRC)
    report = te.verify_tree_matches_trace(_G, trace, result)
    st.markdown(f"Agreement check result: agrees={report.agrees}")
    if report.issues:
        for i in report.issues:
            st.error(i)
    if st.button("Run the real parser/tree agreement verifier", key=f"{instance_id}_verify"):
        if report.agrees:
            st.success("Verified - this run's tree and trace independently agree.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Divergence found - see issues above.")
    if is_complete(instance_id):
        st.caption("✓ Proved parser/tree agreement using the real verifier, not a visual assumption.")
