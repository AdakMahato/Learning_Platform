"""Mission 3.7 "From Tree to Meaningful Structure": ASTs as a purposeful
compiler representation (Part 17). Also backs the Sandbox "AST Explorer"
(Part 36). Implements the CST/Parse Tree -> AST Condenser and AST
Inspector (Part 28, systems 10 and 11).

Modes via config["mode"]:
    "concrete_tree_explosion"     - 3.7.1
    "what_matters"                - 3.7.2
    "introduce_ast"               - 3.7.3
    "what_disappeared"            - 3.7.4
    "ast_node_types"              - 3.7.5
    "binary_expression"           - 3.7.6
    "ast_construction_workshop"   - 3.7.7
    "source_spans"                - 3.7.8
    "ast_inspector"               - 3.7.9
    "ast_construction_challenge"  - 3.7.10
    "ast_explorer"                - Sandbox mode
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc3_syntax_model as sm
from components.compiler_construction import cc_arc3_tree_model as tm
from components.compiler_construction import cc_arc3_ast_model as am
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc3_ast_workshop"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "concrete_tree_explosion": _render_concrete_tree_explosion,
        "what_matters": _render_what_matters,
        "introduce_ast": _render_introduce_ast,
        "what_disappeared": _render_what_disappeared,
        "ast_node_types": _render_ast_node_types,
        "binary_expression": _render_binary_expression,
        "ast_construction_workshop": _render_ast_construction_workshop,
        "source_spans": _render_source_spans,
        "ast_inspector": _render_ast_inspector,
        "ast_construction_challenge": _render_ast_construction_challenge,
        "ast_explorer": _render_ast_explorer,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc3_ast_workshop mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _tree_text(node, prefix="", is_last=True, lines=None):
    if lines is None:
        lines = []
    connector = "└─ " if is_last else "├─ "
    label = node.symbol if not node.is_terminal else node.symbol + (f"('{node.token.lexeme}')" if node.token else "")
    lines.append(prefix + (connector if prefix else "") + label)
    child_prefix = prefix + ("   " if is_last else "│  ")
    for i, c in enumerate(node.children):
        _tree_text(c, child_prefix, i == len(node.children) - 1, lines)
    return lines


def _statement_node(source: str):
    r = sm.parse_program(source)
    return r.tree.children[0].children[0].children[0], r  # unwrap to printStatement/declaration/assignment


# --- 3.7.1: The Concrete Tree Explosion --------------------------------------------------


def _render_concrete_tree_explosion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💥 The Concrete Tree Explosion")
    src = "print(x + 2);"
    st.code(src, language=None)
    node, _ = _statement_node(src)
    st.code("\n".join(_tree_text(node)), language=None)
    st.caption("Many of these nodes exist only to describe grammar STRUCTURE - not the program's actual meaning.")
    if st.button("I see how much scaffolding is here", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.record_incident(
            "016", "The Concrete Tree Explosion",
            initial_assumption="The parse tree is already the representation later compiler stages should work with.",
            observed_evidence=f"`{src}`'s concrete parse tree contains statement/printStatement/expression/term/factor/PRINT/LPAREN/RPAREN/SEMICOLON scaffolding nodes just to describe grammar structure.",
            diagnosis="Most of these nodes exist only because the GRAMMAR needed them to stay unambiguous - they carry no independent meaning.",
            learning_takeaway="A dedicated AST abstraction step is needed to strip grammar scaffolding while preserving real program meaning.",
        )
    if is_complete(instance_id):
        st.caption("✓ Saw the full, detailed concrete parse tree for a tiny statement.")


# --- 3.7.2: What Actually Matters? -----------------------------------------------------


def _render_what_matters(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_matters_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🎯 What Actually Matters?")
    items = ["PRINT (keyword)", "LPAREN (punctuation)", "x + 2 (the expression)", "the + operator", "RPAREN (punctuation)", "SEMICOLON (punctuation)"]
    for item in items:
        choice = st.radio(f"`{item}`:", ["meaningful content", "punctuation scaffolding"], key=f"{instance_id}_{item}", index=None, horizontal=True)
        if choice is not None:
            state[item] = choice
    if len(state) == len(items):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Right - the expression and its operator carry meaning; the keyword's ROLE matters (it's a Print statement) but the punctuation around it does not need to survive.")
    if is_complete(instance_id):
        st.caption("✓ Separated meaningful content from grammar-only punctuation.")


# --- 3.7.3: Introduce AST ---------------------------------------------------------------


def _render_introduce_ast(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌲 Introduce AST")
    st.code("Print\n  └── Add\n       ├── Identifier(x)\n       └── IntegerLiteral(2)", language=None)
    st.info("**Abstract syntax tree (AST):** a tree that preserves meaningful program structure while omitting the grammar scaffolding later compiler stages don't need.")
    if st.button("I see how much cleaner this is than the concrete tree", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Introduced the AST as a purposeful abstraction, not an arbitrary simplification.")


# --- 3.7.4: What Disappeared? -----------------------------------------------------------


def _render_what_disappeared(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 👻 What Disappeared?")
    src = "print(x + 2);"
    node, r = _statement_node(src)
    cst_symbols = {n.symbol for n in tm.all_nodes(node)}
    st.markdown(f"**Concrete tree nodes:** {', '.join(sorted(cst_symbols))}")
    st.markdown(f"**AST for the same statement:** `{am.ast_shape(r.ast.statements[0])}`")
    kept = st.multiselect("Which of these survive into the AST as real nodes?", sorted(cst_symbols), key=f"{instance_id}_kept")
    if kept:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        correct_kept = {"IDENTIFIER", "INTEGER", "PLUS"}
        st.success("Right - the identifier, the literal, and the operator survive (as Identifier/IntegerLiteral/BinaryExpression); PRINT/LPAREN/RPAREN/SEMICOLON/expression/term/factor scaffolding does not.") if set(kept) & correct_kept else \
            st.info("Compare against the AST shape above - which symbols actually appear there?")
    if is_complete(instance_id):
        st.caption("✓ Inspected exactly which concrete-tree nodes disappear during AST conversion.")


# --- 3.7.5: AST Node Types --------------------------------------------------------------


def _render_ast_node_types(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏷️ AST Node Types")
    for name, desc in [
        ("Program", "the whole program - a list of statements"),
        ("Declaration", "`int name = initializer;`"),
        ("Assignment", "`target = value;`"),
        ("Print", "`print(value);`"),
        ("BinaryExpression", "`operator, left, right`"),
        ("Identifier", "a name reference"),
        ("IntegerLiteral", "a literal integer value"),
    ]:
        st.markdown(f"- **{name}** — {desc}")
    st.caption("No semantic types here - just the structural shape ForgeLang programs actually have.")
    if st.button("I know every ForgeLang AST node type", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Reviewed every real ForgeLang AST node type.")


# --- 3.7.6: Binary Expression -----------------------------------------------------------


def _render_binary_expression(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➕ Binary Expression")
    add = sm.parse_expression("x + 2").ast
    mul = sm.parse_expression("2 * 3").ast
    st.markdown(f"`x + 2` → `BinaryExpression(\"{add.operator}\", left={am.ast_shape(add.left)}, right={am.ast_shape(add.right)})`")
    st.markdown(f"`2 * 3` → `BinaryExpression(\"{mul.operator}\", left={am.ast_shape(mul.left)}, right={am.ast_shape(mul.right)})`")
    st.caption("The operator remains explicit AST data on every BinaryExpression node - it never disappears.")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected real BinaryExpression nodes for two different operators.")


# --- 3.7.7: AST Construction Workshop --------------------------------------------------


def _render_ast_construction_workshop(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ AST Construction Workshop")
    src = "x + 2 * 3"
    node = sm.parse_expression(src).tree
    st.code(src, language=None)
    st.code("\n".join(_tree_text(node)), language=None)
    st.caption("Given this real parse tree, predict the AST it should fold into.")
    root_op = st.selectbox("Root BinaryExpression operator", ["(choose)", "+", "*"], key=f"{instance_id}_root")
    left = st.selectbox("Left operand", ["(choose)", "Identifier(x)", "IntegerLiteral(2)"], key=f"{instance_id}_left")
    right_op = st.selectbox("Right operand", ["(choose)", "Identifier(x)", "BinaryExpression(*, 2, 3)"], key=f"{instance_id}_right")
    if root_op == "+" and left == "Identifier(x)" and right_op == "BinaryExpression(*, 2, 3)":
        st.success("Correct: Add(Identifier(x), Multiply(IntegerLiteral(2), IntegerLiteral(3))) - matching the real transform's output.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    elif "(choose)" not in (root_op, left, right_op):
        st.warning("Compare against the real parse tree above - which operand is deeper (nested under `*`)?")
    if is_complete(instance_id):
        st.caption("✓ Predicted a real AST shape directly from a parse tree, verified against the actual transform.")


# --- 3.7.8: Source Spans ----------------------------------------------------------------


def _render_source_spans(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📍 Source Spans")
    src = "print(x + 2);"
    r = sm.parse_program(src)
    add_node = r.ast.statements[0].value
    st.code(src, language=None)
    st.markdown(f"**Add node span:** {add_node.span} → covers `{src[add_node.span[0]:add_node.span[1]]}`")
    st.markdown(f"**Identifier(x) span:** {add_node.left.span} → covers `{src[add_node.left.span[0]:add_node.left.span[1]]}`")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed real source spans propagate from tokens through the tree into the AST.")


# --- 3.7.9: AST Inspector ---------------------------------------------------------------


def _all_ast_nodes(node) -> list:
    result = [node]
    for attr in ("left", "right", "value", "initializer"):
        child = getattr(node, attr, None)
        if isinstance(child, am.ASTNode):
            result.extend(_all_ast_nodes(child))
    for stmt in getattr(node, "statements", []):
        result.extend(_all_ast_nodes(stmt))
    return result


def _render_ast_inspector(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔬 AST Inspector")
    src = st.text_input("ForgeLang program", value="print((x + 2) * (y - 3));", key=f"{instance_id}_src")
    r = sm.parse_program(src)
    if not r.ok:
        st.error(r.error)
        return
    nodes = _all_ast_nodes(r.ast)
    labels = [f"{i}: {n.kind}" + (f"({getattr(n,'operator','') or getattr(n,'name','') or getattr(n,'value','')})" if n.kind != "Program" else "") for i, n in enumerate(nodes)]
    picked = st.selectbox("Inspect node", labels, key=f"{instance_id}_pick")
    node = nodes[labels.index(picked)]
    st.markdown(f"**Type:** {node.kind}")
    for attr in ("operator", "name", "value", "target"):
        if hasattr(node, attr):
            st.markdown(f"**{attr}:** {getattr(node, attr)}")
    st.markdown(f"**Span:** {node.span}" + (f" → `{src[node.span[0]:node.span[1]]}`" if node.span else ""))
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected type, value/operator, children, and source span for real AST nodes.")


# --- 3.7.10: AST Construction Challenge --------------------------------------------------


def _render_ast_construction_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏆 AST Construction Challenge")
    src = "int result = (3 + 4) * 2;"
    st.code(src, language=None)
    node, r = _statement_node(src)
    st.code("\n".join(_tree_text(node)), language=None)
    st.caption("Given this real parse tree, construct the AST for the declaration.")
    name = st.text_input("Declaration name", key=f"{instance_id}_name")
    op = st.selectbox("Initializer's top-level operator", ["(choose)", "+", "*"], key=f"{instance_id}_op")
    if name.strip() and op != "(choose)":
        decl = r.ast.statements[0]
        correct = name.strip() == decl.name and op == decl.initializer.operator
        if correct:
            st.success(f"Correct: {am.ast_shape(decl)}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.warning("Check the declaration's name and look at which operator sits at the TOP of the initializer expression.")
    if is_complete(instance_id):
        st.caption("✓ Constructed and verified a full Declaration AST against the real transform.")


# --- Sandbox: AST Explorer ----------------------------------------------------------------


def _render_ast_explorer(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔭 AST Explorer")
    src = st.text_area("ForgeLang source", value="int x = 4;\nprint(x + 2 * 3);", key=f"{instance_id}_src")
    r = sm.parse_program(src)
    if not r.ok:
        st.error(r.error)
        return
    st.markdown("**Tokens:**")
    st.caption(", ".join(f"{t.category}('{t.lexeme}')" for t in r.tokens))
    st.markdown("**Parse tree:**")
    st.code("\n".join(_tree_text(r.tree)), language=None)
    st.markdown("**AST:**")
    for stmt in r.ast.statements:
        st.code(str(am.ast_shape(stmt)), language=None)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explored tokens, parse tree, and AST together for your own source.")
