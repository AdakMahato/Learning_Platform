"""Mission 3.5 "Expression Wars" - Arc 3's signature mission (Part 15).
Makes ambiguity, precedence, and associativity necessary through actual
competing trees, never through the definition alone. Also backs the
Sandbox "Expression Structure Lab" (Part 36).

Modes via config["mode"]:
    "innocent_expression"     - 3.5.1
    "flat_expression_grammar" - 3.5.2
    "construct_tree_a"        - 3.5.3
    "construct_tree_b"        - 3.5.4
    "same_leaves_diff_trees"  - 3.5.5
    "name_ambiguity"          - 3.5.6
    "why_compiler_cares"      - 3.5.7
    "repair_with_precedence"  - 3.5.8
    "parentheses"             - 3.5.9
    "associativity"           - 3.5.10
    "expression_lab"          - Sandbox mode
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc3_grammar_model as gm
from components.compiler_construction import cc_arc3_expression_model as em
from components.compiler_construction import cc_arc3_syntax_model as sm
from components.compiler_construction import cc_arc3_ast_model as am
from components.compiler_construction import cc_arc3_tree_model as tm
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc3_expression_wars"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "innocent_expression": _render_innocent_expression,
        "flat_expression_grammar": _render_flat_expression_grammar,
        "construct_tree_a": _render_construct_tree_a,
        "construct_tree_b": _render_construct_tree_b,
        "same_leaves_diff_trees": _render_same_leaves_diff_trees,
        "name_ambiguity": _render_name_ambiguity,
        "why_compiler_cares": _render_why_compiler_cares,
        "repair_with_precedence": _render_repair_with_precedence,
        "parentheses": _render_parentheses,
        "associativity": _render_associativity,
        "expression_lab": _render_expression_lab,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc3_expression_wars mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _tree_text(node, prefix="", is_last=True, lines=None):
    if lines is None:
        lines = []
    connector = "└─ " if is_last else "├─ "
    lines.append(prefix + (connector if prefix else "") + node.symbol)
    child_prefix = prefix + ("   " if is_last else "│  ")
    for i, c in enumerate(node.children):
        _tree_text(c, child_prefix, i == len(node.children) - 1, lines)
    return lines


# --- 3.5.1: Innocent Expression --------------------------------------------------------


def _render_innocent_expression(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🤔 Innocent Expression")
    st.code("x + y * z", language=None)
    guess = st.radio("Before anything is explained: which two tokens do YOU think group together first?",
                      ["x and y (around +)", "y and z (around *)", "I'm not sure"], key=f"{instance_id}_guess", index=None)
    if guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info("Hold that prediction - the next stages will test it against two different grammars.")
    if is_complete(instance_id):
        st.caption("✓ Made a prediction before any precedence rule was taught.")


# --- 3.5.2: Flat Expression Grammar ----------------------------------------------------


def _render_flat_expression_grammar(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🥞 Flat Expression Grammar")
    st.code("expression\n  → expression operator expression\n  | IDENTIFIER\n  | INTEGER\n  | LPAREN expression RPAREN", language=None)
    st.caption("This is a real, valid-looking grammar for expressions. Let's actually build trees with it.")
    if st.button("Continue with this grammar", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Introduced the flat expression grammar (without being told it's ambiguous yet).")


# --- 3.5.3 / 3.5.4: Construct Tree A / Tree B ------------------------------------------


def _render_construct_tree_a(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅰️ Construct Tree A")
    st.caption("Build the tree for `(x + y) * z` under the flat grammar.")
    w = em.build_xyz_ambiguous_witness()
    st.code("\n".join(_tree_text(w.tree_a)), language=None)
    v = tm.validate_tree(gm.AMBIGUOUS_EXPRESSION_GRAMMAR, w.tree_a, w.token_sequence)
    st.success("This tree is valid under the flat grammar and yields `x + y * z`.") if v.valid else st.error(v.first_error)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Built and validated Tree A: (x + y) * z.")


def _render_construct_tree_b(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅱️ Construct Tree B")
    st.caption("Now build a DIFFERENT tree for the SAME tokens: `x + (y * z)`.")
    w = em.build_xyz_ambiguous_witness()
    st.code("\n".join(_tree_text(w.tree_b)), language=None)
    v = tm.validate_tree(gm.AMBIGUOUS_EXPRESSION_GRAMMAR, w.tree_b, w.token_sequence)
    st.success("This tree is ALSO valid under the flat grammar and ALSO yields `x + y * z`.") if v.valid else st.error(v.first_error)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Built and validated Tree B: x + (y * z) - a second, different, equally valid tree.")


# --- 3.5.5: Same Leaves, Different Trees -----------------------------------------------


def _render_same_leaves_diff_trees(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚡ Same Leaves, Different Trees")
    w = em.build_xyz_ambiguous_witness()
    r = em.verify_ambiguous_witness(w)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Tree A: {w.tree_a_label}**")
        st.code("\n".join(_tree_text(w.tree_a)), language=None)
    with col2:
        st.markdown(f"**Tree B: {w.tree_b_label}**")
        st.code("\n".join(_tree_text(w.tree_b)), language=None)
    st.markdown(f"**Same token sequence?** {'✅ Yes' if r['same_yield'] else '❌ No'}")
    st.markdown(f"**Same structure?** {'Yes' if not r['different_structure'] else '❌ No - genuinely different'}")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    forge.record_incident(
        "013", "The Two Interpretations",
        initial_assumption="A grammar that generates the right token sequences is a correct, usable grammar.",
        observed_evidence="`x + y * z` has two independently valid, structurally different parse trees under the flat expression grammar: (x+y)*z and x+(y*z).",
        diagnosis="The flat grammar `expression -> expression op expression | ...` does not constrain grouping at all, so more than one tree is legal for the same tokens.",
        learning_takeaway="A grammar generating the right STRINGS is not enough - it must also assign exactly one structure per string to be usable for compilation.",
    )
    if is_complete(instance_id):
        st.caption("✓ This is the discovery moment: identical tokens, two real, valid, different trees.")


# --- 3.5.6: Name the Problem ------------------------------------------------------------


def _render_name_ambiguity(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏷️ Name the Problem")
    st.info("**Ambiguity:** a grammar is ambiguous if some token sequence it generates has more than one distinct parse tree.")
    st.caption("You just built exactly two distinct, valid parse trees for `x + y * z` under the flat grammar - that IS the definition, demonstrated, not just stated.")
    if st.button("I connect the definition to the two real trees I built", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Named ambiguity using the concrete witness just constructed.")


# --- 3.5.7: Why the Compiler Cares -------------------------------------------------------


def _render_why_compiler_cares(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚙️ Why the Compiler Cares")
    st.code("Add(x, Multiply(y, z))          vs.          Multiply(Add(x, y), z)", language=None)
    st.caption("These are two different ASTs for the same input. A compiler that picks the wrong one computes a different program - no numerical evaluation is even needed to see they're structurally incompatible.")
    if st.button("I see why the structural difference alone matters", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Connected structural ambiguity to a real downstream compiler consequence.")


# --- 3.5.8: Repair with Precedence -------------------------------------------------------


def _render_repair_with_precedence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔧 Repair with Precedence")
    st.code("expression → term (PLUS term | MINUS term)*\nterm       → factor (STAR factor | SLASH factor)*", language=None)
    st.caption("This layered structure FORCES `*`/`/` to nest inside a `term`, below `+`/`-` in `expression` - there is no way to build the (x+y)*z-style tree anymore.")
    real_ast = sm.parse_expression("x + y * z").ast
    st.markdown(f"**The real ForgeLang grammar produces exactly ONE structure:** `{am.ast_shape(real_ast)}`")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Saw why layering the grammar removes the ambiguity structurally, not by convention.")


# --- 3.5.9: Parentheses -------------------------------------------------------------------


def _render_parentheses(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧮 Parentheses")
    a = sm.parse_expression("(x + y) * z").ast
    b = sm.parse_expression("x + (y * z)").ast
    st.markdown(f"`(x + y) * z` → `{am.ast_shape(a)}`")
    st.markdown(f"`x + (y * z)` → `{am.ast_shape(b)}`")
    st.caption("Parentheses let the programmer explicitly override the grammar's default grouping - and the real grammar's `factor → LPAREN expression RPAREN` rule is what makes that possible.")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Compared parenthesized structures directly against the default-precedence structure.")


# --- 3.5.10: Associativity ----------------------------------------------------------------


def _render_associativity(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Associativity")
    w = em.build_xyz_subtract_witness()
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**{w.tree_a_label}**")
        st.code("\n".join(_tree_text(w.tree_a)), language=None)
    with col2:
        st.markdown(f"**{w.tree_b_label}**")
        st.code("\n".join(_tree_text(w.tree_b)), language=None)
    st.caption("Both trees yield `x - y - z`. They differ structurally. **Associativity** decides which grouping is intended when the SAME-precedence operator repeats.")
    real_ast = sm.parse_expression("x - y - z").ast
    st.markdown(f"**ForgeLang's real grammar picks:** `{am.ast_shape(real_ast)}` (left-associative)")
    st.warning("**Precedence** decides which operator groups tighter (e.g. `*` over `+`). **Associativity** decides grouping direction for REPEATED same-precedence operators. These are not the same concept.")
    div_ast = sm.parse_expression("a / b * c").ast
    st.markdown(f"Same idea for mixed same-precedence operators: `a / b * c` → `{am.ast_shape(div_ast)}`")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Distinguished precedence from associativity using two real, structurally different witness trees.")


# --- Sandbox: Expression Structure Lab -----------------------------------------------------


def _render_expression_lab(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧪 Expression Structure Lab")
    st.caption("Pick an expression and inspect its real AST under ForgeLang's actual grammar. This never modifies the frozen syntax contract.")
    expr = st.selectbox("Expression", ["x + y * z", "(x + y) * z", "x - y - z", "a / b * c", "x + 2 * 3 - 1"], key=f"{instance_id}_expr")
    r = sm.parse_expression(expr)
    if r.ok:
        st.markdown(f"**AST:** `{am.ast_shape(r.ast)}`")
    else:
        st.error(r.error)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explored the Expression Structure Lab.")
