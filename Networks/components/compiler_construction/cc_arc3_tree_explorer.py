"""Mission 3.4 "The Tree Reveals the Program": parse trees as the
structural representation a derivation encodes (Part 14). Implements the
Parse Tree Explorer and the Token <-> Parse Tree Synchronization View
(Part 28, systems 5 and 6).

Modes via config["mode"]:
    "tree_appears"              - 3.4.1
    "parent_child"              - 3.4.2
    "internal_nodes_leaves"     - 3.4.3
    "tree_yield"                - 3.4.4
    "validate_tree"             - 3.4.5
    "break_tree"                - 3.4.6
    "token_tree_sync"           - 3.4.7
    "nested_tree"               - 3.4.8
    "tree_explorer"             - 3.4.9
    "tree_construction_challenge" - 3.4.10
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc3_grammar_model as gm
from components.compiler_construction import cc_arc3_derivation_model as dm
from components.compiler_construction import cc_arc3_tree_model as tm
from components.compiler_construction import cc_arc3_syntax_model as sm
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc3_tree_explorer"
_G = gm.FORGELANG_GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "tree_appears": _render_tree_appears,
        "parent_child": _render_parent_child,
        "internal_nodes_leaves": _render_internal_nodes_leaves,
        "tree_yield": _render_tree_yield,
        "validate_tree": _render_validate_tree,
        "break_tree": _render_break_tree,
        "token_tree_sync": _render_token_tree_sync,
        "nested_tree": _render_nested_tree,
        "tree_explorer": _render_tree_explorer,
        "tree_construction_challenge": _render_tree_construction_challenge,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc3_tree_explorer mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _render_tree_text(node: tm.TreeNode, prefix: str = "", is_last: bool = True, lines: list[str] | None = None) -> list[str]:
    if lines is None:
        lines = []
    connector = "└─ " if is_last else "├─ "
    label = f"{node.symbol}" if not node.is_terminal else f"{node.symbol}" + (f"('{node.token.lexeme}')" if node.token else "")
    lines.append(prefix + (connector if prefix else "") + label)
    child_prefix = prefix + ("   " if is_last else "│  ")
    for i, c in enumerate(node.children):
        _render_tree_text(c, child_prefix, i == len(node.children) - 1, lines)
    return lines


def _build_print_tree(source: str = "print(x);") -> tm.TreeNode:
    r = sm.parse_program(source)
    # program -> statement_list -> statement -> printStatement/declaration/assignment
    node = r.tree.children[0].children[0].children[0]
    node.parent = None  # detach for clean display as its own local root
    return node


def _build_program_tree(source: str) -> tm.TreeNode:
    r = sm.parse_program(source)
    return r.tree, r.tokens


def _cached_print_tree(instance_id: str, source: str = "print(x);") -> tm.TreeNode:
    # Node IDs come from a process-wide counter, so rebuilding the tree on every
    # Streamlit rerun would mint new IDs each time and silently break any widget
    # (selectbox/multiselect) whose option labels embed node_id, since the
    # widget's stored selection would no longer match the newly-labeled options.
    # Caching the tree per instance keeps node IDs (and therefore labels) stable
    # across reruns.
    cache = st.session_state.setdefault(f"{_NAMESPACE}_tree_cache", {})
    key = f"{instance_id}:{source}"
    if key not in cache:
        cache[key] = _build_print_tree(source)
    return cache[key]


def _cached_program_tree(instance_id: str, source: str):
    cache = st.session_state.setdefault(f"{_NAMESPACE}_program_tree_cache", {})
    key = f"{instance_id}:{source}"
    if key not in cache:
        cache[key] = _build_program_tree(source)
    return cache[key]


# --- 3.4.1: The Tree Appears -----------------------------------------------------------


def _render_tree_appears(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌳 The Tree Appears")
    src = "print(x);"
    st.code(src, language=None)
    tree = _build_print_tree(src)
    st.code("\n".join(_render_tree_text(tree)), language=None)
    st.caption("This tree was rendered directly from the derivation you just built by hand in Mission 3.3.")
    if st.button("I see the tree that the derivation encodes", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Saw a real parse tree rendered from a completed derivation.")


# --- 3.4.2: Parent and Child ------------------------------------------------------------


def _render_parent_child(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 👪 Parent and Child")
    tree = _cached_print_tree(instance_id)
    st.code("\n".join(_render_tree_text(tree)), language=None)
    nodes = tm.all_nodes(tree)
    labels = [f"{n.node_id}: {n.symbol}" for n in nodes]
    picked = st.selectbox("Click (select) a node", labels, key=f"{instance_id}_pick")
    node = nodes[labels.index(picked)]
    st.markdown(f"**Parent:** `{node.parent.symbol if node.parent else '(none - this is the root)'}`")
    st.markdown(f"**Children:** {', '.join(c.symbol for c in node.children) or '(none - this is a leaf)'}")
    st.markdown(f"**Subtree size:** {len(tm.all_nodes(node))} node(s)")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected real parent/child/subtree relationships by clicking through nodes.")


# --- 3.4.3: Internal Nodes and Leaves --------------------------------------------------


def _render_internal_nodes_leaves(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🍃 Internal Nodes and Leaves")
    tree = _build_print_tree()
    nodes = tm.all_nodes(tree)
    internal = [n.symbol for n in nodes if not n.is_terminal]
    leaves = [n.symbol for n in nodes if n.is_terminal]
    st.markdown(f"**Internal nodes (nonterminals):** {', '.join(internal)}")
    st.markdown(f"**Leaves (terminals, i.e. real ForgeLang tokens):** {', '.join(leaves)}")
    if st.button("I see the internal/leaf distinction", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Connected internal nodes to nonterminals and leaves to real tokens.")


# --- 3.4.4: Tree Yield -------------------------------------------------------------------


def _render_tree_yield(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌾 Tree Yield")
    tree = _build_print_tree()
    yield_syms = tm.yield_symbols(tree)
    st.markdown(f"Reading leaves left to right: `{' '.join(yield_syms)}`")
    original = tuple(gm.terminal_for_token(t) for t in sm.tokenize_syntax("print(x);"))
    match = yield_syms == original
    st.success("The yield reconstructs the exact original token sequence.") if match else st.error("Mismatch!")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed tree → leaves → token sequence.")


# --- 3.4.5: Validate the Tree ------------------------------------------------------------


def _render_validate_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ Validate the Tree")
    tree = _cached_print_tree(instance_id)
    st.code("\n".join(_render_tree_text(tree)), language=None)
    nodes = [n for n in tm.all_nodes(tree) if not n.is_terminal]
    labels = [f"{n.node_id}: {n.symbol} → {' '.join(c.symbol for c in n.children)}" for n in nodes]
    picked = st.multiselect("Select every internal node you've checked against the real grammar", labels, key=f"{instance_id}_checked")
    if len(picked) == len(labels):
        all_valid = all(tm.diff_children(n.symbol, tuple(c.symbol for c in n.children), _G).endswith("is valid.") for n in nodes)
        st.success("Every expansion checked out against a real production.") if all_valid else st.error("At least one expansion is invalid.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Validated every parent expansion against the real grammar, one production at a time.")


# --- 3.4.6: Break the Tree ---------------------------------------------------------------


def _render_break_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💥 Break the Tree")
    st.caption("This tree CLAIMS to represent `print(x);`, but it has a defect.")
    broken = tm.make_internal("printStatement", gm.Production("printStatement", ("PRINT", "IDENTIFIER", "SEMICOLON")),
                               [tm.make_leaf("PRINT"), tm.make_leaf("IDENTIFIER"), tm.make_leaf("SEMICOLON")])
    st.code("\n".join(_render_tree_text(broken)), language=None)
    guess = st.text_input("What is wrong with this tree? (name the defect in your own words)", key=f"{instance_id}_guess")
    if guess.strip():
        explanation = tm.diff_children("printStatement", ("PRINT", "IDENTIFIER", "SEMICOLON"), _G)
        st.info(f"Real evidence: {explanation}")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.record_incident(
            "012", "The Broken Tree",
            initial_assumption="If a tree's leaves read out the right tokens, the tree itself must be correct.",
            observed_evidence=explanation,
            diagnosis="The claimed printStatement node has children PRINT IDENTIFIER SEMICOLON, but no real production of printStatement has that shape.",
            learning_takeaway="Tree validity requires every internal expansion to match a real production - correct-looking leaves are not sufficient evidence.",
        )
    if is_complete(instance_id):
        st.caption("✓ Diagnosed a structurally broken tree using real grammar evidence.")


# --- 3.4.7: Token <-> Tree Synchronization (signature interaction) ---------------------


def _render_token_tree_sync(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔗 Token ↔ Tree Synchronization")
    src = "print(x + 2 * 3);"
    tree, tokens = _cached_program_tree(instance_id, src)
    st.code(src, language=None)
    mode = st.radio("Select from:", ["A token", "A tree node"], key=f"{instance_id}_mode", horizontal=True)
    if mode == "A token":
        labels = [f"{i}: {t.category}('{t.lexeme}') [{t.start.index},{t.end.index})" for i, t in enumerate(tokens)]
        picked = st.selectbox("Pick a token", labels, key=f"{instance_id}_tok")
        idx = labels.index(picked)
        target_token = tokens[idx]
        leaf = next(n for n in tm.all_nodes(tree) if n.token is target_token)
        path = tm.ancestor_path(leaf)
        st.markdown("**Ancestor path (root → leaf):** " + " → ".join(n.symbol for n in path))
    else:
        internal_nodes = [n for n in tm.all_nodes(tree) if not n.is_terminal]
        labels = [f"{n.node_id}: {n.symbol}" for n in internal_nodes]
        picked = st.selectbox("Pick a tree node", labels, key=f"{instance_id}_node")
        node = internal_nodes[labels.index(picked)]
        span = tm.node_span(node)
        covered = src[span[0]:span[1]] if span else "(no span)"
        st.markdown(f"**Source region this node covers:** `{covered}`  (span {span})")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Synchronized selections between real tokens, the parse tree, and source spans.")


# --- 3.4.8: Nested Tree ------------------------------------------------------------------


def _render_nested_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🪆 Nested Tree")
    src = "print((x + 2) * 3);"
    st.code(src, language=None)
    tree, _ = _build_program_tree(src)
    st.code("\n".join(_render_tree_text(tree)), language=None)
    if st.button("I see the nested expression hierarchy", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected a real deeply-nested parse tree.")


# --- 3.4.9: Tree Explorer ----------------------------------------------------------------


def _render_tree_explorer(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔬 Tree Explorer")
    src = st.text_input("ForgeLang statement to explore", value="print((x + 2) * (y - 3));", key=f"{instance_id}_src")
    cache = st.session_state.setdefault(f"{_NAMESPACE}_explorer_result_cache", {})
    key = f"{instance_id}:{src}"
    if key not in cache:
        cache[key] = sm.parse_program(src)
    result = cache[key]
    if not result.ok:
        st.error(result.error)
        return
    st.code("\n".join(_render_tree_text(result.tree)), language=None)
    nodes = tm.all_nodes(result.tree)
    labels = [f"{n.node_id}: {n.symbol}" for n in nodes]
    picked = st.selectbox("Inspect node", labels, key=f"{instance_id}_pick")
    node = nodes[labels.index(picked)]
    st.markdown(f"**Production used:** `{node.production.lhs} → {node.production.rhs_display()}`" if node.production else "**Leaf (terminal) - no production.**")
    st.markdown(f"**Source span:** {tm.node_span(node)}")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explored a real tree freely: collapse/expand via selection, production, and span inspection.")


# --- 3.4.10: Parse Tree Construction Challenge --------------------------------------------


def _render_tree_construction_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_challenge_instances", {}).setdefault(instance_id, {"form": ("declaration",), "trace": []})
    st.markdown("#### 🏆 Parse Tree Construction Challenge")
    target_src = "int x = 4;"
    target = sm.terminals_of(sm.tokenize_syntax(target_src))
    st.code(target_src, language=None)
    st.caption("Given the grammar and this token sequence, derive it completely (no parser - you choose every step) to construct its tree.")
    st.markdown(f"Current form: `{dm.sentential_form_display(state['form'])}`")
    if dm.is_terminal_string(_G, state["form"]):
        if state["form"] == target:
            trace = dm.DerivationTrace(("declaration",), tuple(
                dm.DerivationStep(f_before, pos, prod, f_after) for f_before, pos, prod, f_after in state["trace"]
            ))
            tree = tm.build_tree_from_derivation(_G, trace)
            st.code("\n".join(_render_tree_text(tree)), language=None)
            st.success("Tree constructed and validated.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Fully expanded but doesn't match the target.")
    else:
        pos = dm.leftmost_nonterminal(_G, state["form"])
        symbol = state["form"][pos]
        options = list(_G.productions_for(symbol))
        labels = [f"{p.lhs} → {p.rhs_display()}" for p in options]
        picked = st.selectbox("Production for the leftmost nonterminal", ["(choose)"] + labels, key=f"{instance_id}_prod")
        if picked != "(choose)" and st.button("Apply", key=f"{instance_id}_apply"):
            prod = options[labels.index(picked)]
            result = dm.apply_production(_G, state["form"], pos, prod)
            if result.ok:
                state["trace"].append((state["form"], pos, prod, result.new_form))
                state["form"] = result.new_form
                st.rerun()
            else:
                st.error(result.error)
    if is_complete(instance_id):
        st.caption("✓ Constructed and validated a complete parse tree from grammar + tokens, with no parser involved.")
