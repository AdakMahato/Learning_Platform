"""Mission 3.8 "The Structure Incident Room": Arc 3's integrated capstone
(Part 18) - inspection, construction, diagnosis, repair, evidence, and
transfer, never a conventional final quiz.

Modes via config["mode"]:
    "incident_intake"              - 3.8.1
    "incident_missing_structure"   - 3.8.2 (Incident A)
    "incident_undergeneration"     - 3.8.3 (Incident B)
    "incident_ambiguous"           - 3.8.4 (Incident C)
    "incident_wrong_associativity" - 3.8.5 (Incident D)
    "incident_wrong_ast"           - 3.8.6 (Incident E)
    "incident_semantic_boundary"   - 3.8.7 (Incident F)
    "transfer_language"            - 3.8.8
    "complete_forgelang_structure" - 3.8.9
    "forge_handoff"                - 3.8.10
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc3_grammar_model as gm
from components.compiler_construction import cc_arc3_derivation_model as dm
from components.compiler_construction import cc_arc3_tree_model as tm
from components.compiler_construction import cc_arc3_syntax_model as sm
from components.compiler_construction import cc_arc3_ast_model as am
from components.compiler_construction import cc_arc3_expression_model as em
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc3_structure_incidents"
_G = gm.FORGELANG_GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "incident_intake": _render_incident_intake,
        "incident_missing_structure": _render_incident_missing_structure,
        "incident_undergeneration": _render_incident_undergeneration,
        "incident_ambiguous": _render_incident_ambiguous,
        "incident_wrong_associativity": _render_incident_wrong_associativity,
        "incident_wrong_ast": _render_incident_wrong_ast,
        "incident_semantic_boundary": _render_incident_semantic_boundary,
        "transfer_language": _render_transfer_language,
        "complete_forgelang_structure": _render_complete_forgelang_structure,
        "forge_handoff": _render_forge_handoff,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc3_structure_incidents mode: '{mode}'")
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


# --- 3.8.1: Incident Intake ------------------------------------------------------------


def _render_incident_intake(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚨 Incident Intake")
    src = "int x = 4;"
    st.code(src, language=None)
    st.markdown("**Token stream:** " + ", ".join(f"{t.category}('{t.lexeme}')" for t in sm.tokenize_syntax(src)))
    st.markdown(f"**Grammar:** {len(_G.productions)} productions, start symbol `{_G.start_symbol}`")
    st.caption("Six real incidents are waiting. Each is a genuine broken structural component - you diagnose from its own evidence, with no bug category given in advance.")
    if st.button("Begin the incident room", key=f"{instance_id}_begin"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Reviewed the intake case before the incidents begin.")


# --- 3.8.2: Incident A: Missing Structure -----------------------------------------------


def _render_incident_missing_structure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅰️ Incident A: Missing Structure")
    src = "int x = 4;"
    st.code(src, language=None)
    st.caption("The token stream is correct. This CLAIMED tree is not:")
    broken = tm.make_internal("declaration", gm.Production("declaration", ("INT", "IDENTIFIER", "expression", "SEMICOLON")),
                               [tm.make_leaf("INT"), tm.make_leaf("IDENTIFIER"), tm.make_internal("expression", gm.Production("expression", ("term", "expression_tail")), []), tm.make_leaf("SEMICOLON")])
    st.code("\n".join(_tree_text(broken)), language=None)
    guess = st.text_area("Find the first structural inconsistency (name it)", key=f"{instance_id}_guess")
    if guess.strip():
        explanation = tm.diff_children("declaration", ("INT", "IDENTIFIER", "expression", "SEMICOLON"), _G)
        st.info(f"Real evidence: {explanation}")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Diagnosed Incident A from real structural evidence.")


# --- 3.8.3: Incident B: Grammar Under-generation -----------------------------------------


def _render_incident_undergeneration(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅱️ Incident B: Grammar Under-generation")
    broken = gm.Grammar(_G.terminals, _G.nonterminals,
                         tuple(p for p in _G.productions if p.lhs != "factor") + (gm.Production("factor", ("INTEGER",)), gm.Production("factor", ("IDENTIFIER",))),
                         _G.start_symbol)
    src = "print((x + 2) * 3);"
    result = dm.check_derivability(broken, sm.terminals_of(sm.tokenize_syntax(src)), start_symbol="program")
    st.code(src, language=None)
    st.error(f"Derivable under the deployed grammar? {result.derivable} - a genuinely valid program is being rejected.")
    fix = st.radio("Repair?", ["Remove parentheses support entirely", "Add `factor → LPAREN expression RPAREN` back"], key=f"{instance_id}_fix", index=None)
    if fix is not None:
        correct = fix.startswith("Add")
        st.success("Correct - repaired.") if correct else st.warning("That would make under-generation worse, not better.")
        if correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Repaired a real under-generation defect.")


# --- 3.8.4: Incident C: Ambiguous Expression --------------------------------------------


def _render_incident_ambiguous(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅲 Incident C: Ambiguous Expression")
    st.code("x + y * z", language=None)
    w = em.build_xyz_ambiguous_witness()
    r = em.verify_ambiguous_witness(w)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**{w.tree_a_label}**")
        st.code("\n".join(_tree_text(w.tree_a)), language=None)
    with col2:
        st.markdown(f"**{w.tree_b_label}**")
        st.code("\n".join(_tree_text(w.tree_b)), language=None)
    st.markdown(f"Both valid under the flat grammar? **{r['tree_a_valid'] and r['tree_b_valid']}**  |  Same yield? **{r['same_yield']}**  |  Different structure? **{r['different_structure']}**")
    if st.button("This IS ambiguity - I've constructed two competing trees", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Identified genuine ambiguity by constructing two competing real trees.")


# --- 3.8.5: Incident D: Wrong Associativity ---------------------------------------------


def _render_incident_wrong_associativity(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅳 Incident D: Wrong Associativity")
    st.code("x - y - z", language=None)
    w = em.build_xyz_subtract_witness()
    st.markdown(f"**Deployed (wrong) tree: {w.tree_b_label}**")
    st.code("\n".join(_tree_text(w.tree_b)), language=None)
    real = sm.parse_expression("x - y - z").ast
    st.markdown(f"**ForgeLang's real, tested AST:** `{am.ast_shape(real)}` ({w.tree_a_label})")
    fix = st.radio("What must the AST-builder do differently?", ["Nothing - both are equally valid", "Fold the operator chain LEFT-to-right, not right-to-left"], key=f"{instance_id}_fix", index=None)
    if fix is not None:
        correct = fix.endswith("not right-to-left")
        st.success("Correct.") if correct else st.warning("Compare the two trees again - they disagree on which subtraction happens first.")
        if correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Found and repaired an incorrect associativity assumption.")


# --- 3.8.6: Incident E: Wrong AST --------------------------------------------------------


def _render_incident_wrong_ast(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅴 Incident E: Wrong AST")
    src = "x + 2 * 3"
    st.code(src, language=None)
    st.caption("The parse tree for this expression is correct. This CLAIMED AST is not:")
    st.code("Multiply(\n  Add(Identifier(x), IntegerLiteral(2)),\n  IntegerLiteral(3)\n)", language=None)
    real = sm.parse_expression(src).ast
    guess = st.text_area("Find the mismatch between the claimed AST and the real transform's output", key=f"{instance_id}_guess")
    if guess.strip():
        st.info(f"Real transform output: `{am.ast_shape(real)}` - the claimed AST groups `+` OUTSIDE `*`, but the parse tree (and precedence) requires `*` to nest inside `+`.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.record_incident(
            "017", "The Wrong AST",
            initial_assumption="If the parse tree is correct, any reasonable-looking AST built from it is probably fine.",
            observed_evidence=f"Claimed AST Multiply(Add(x,2),3) does not match the real transform's output {am.ast_shape(real)} for `{src}`.",
            diagnosis="The claimed AST mapping inverted the precedence relationship - it nested the addition around the multiplication instead of the reverse.",
            learning_takeaway="The parse-tree -> AST mapping must be checked as carefully as the parse tree itself - correctness does not carry over automatically.",
        )
    if is_complete(instance_id):
        st.caption("✓ Found a genuine parse-tree-to-AST mapping error using the real transform as the oracle.")


# --- 3.8.7: Incident F: Semantic Boundary -----------------------------------------------


def _render_incident_semantic_boundary(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🅵 Incident F: Semantic Boundary")
    src = "int x = x;"
    st.code(src, language=None)
    result = sm.parse_program(src)
    st.markdown(f"**Syntactically valid under ForgeLang's real grammar?** {result.ok}")
    choice = st.radio("Can Arc 3's syntax engine reject this program?", ["Yes - using `x` before it's declared is clearly wrong", "No - the grammar can describe this structure; that question is later work"],
                       key=f"{instance_id}_q", index=None)
    if choice is not None:
        correct = choice.startswith("No")
        st.success("Correct - this is syntactically fine. Whether it's SEMANTICALLY sound is a separate, later question.") if correct else \
            st.warning("Re-run the real parser above - it succeeds. Syntax analysis cannot see what a name refers to.")
        if correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Correctly located the lexical/syntax/semantic boundary using real evidence, not assumption.")


# --- 3.8.8: Transfer Language ------------------------------------------------------------


def _tiny_tokenize(source: str) -> list[tuple[str, str]]:
    """A tiny hand-written tokenizer for the transfer mini-language only -
    not reusing or re-teaching Arc 2's lexer, since this transfer language
    is deliberately trivial (Part 69)."""
    keywords = {"emit": "EMIT", "set": "SET"}
    i, n, out = 0, len(source), []
    while i < n:
        c = source[i]
        if c.isspace():
            i += 1
        elif c.isalpha():
            j = i
            while j < n and source[j].isalnum():
                j += 1
            word = source[i:j]
            out.append((keywords.get(word, "IDENTIFIER"), word))
            i = j
        elif c.isdigit():
            j = i
            while j < n and source[j].isdigit():
                j += 1
            out.append(("INTEGER", source[i:j]))
            i = j
        elif c == "(":
            out.append(("LPAREN", c)); i += 1
        elif c == ")":
            out.append(("RPAREN", c)); i += 1
        elif c == ";":
            out.append(("SEMICOLON", c)); i += 1
        elif c == "=":
            out.append(("ASSIGN", c)); i += 1
        else:
            i += 1
    return out


_TRANSFER_GRAMMAR = gm.Grammar(
    terminals=frozenset({"EMIT", "SET", "IDENTIFIER", "INTEGER", "LPAREN", "RPAREN", "SEMICOLON", "ASSIGN"}),
    nonterminals=frozenset({"program", "statement_list", "statement", "emitStatement", "setStatement", "expression"}),
    productions=(
        gm.Production("program", ("statement_list",)),
        gm.Production("statement_list", ("statement", "statement_list")),
        gm.Production("statement_list", ()),
        gm.Production("statement", ("emitStatement",)),
        gm.Production("statement", ("setStatement",)),
        gm.Production("emitStatement", ("EMIT", "LPAREN", "expression", "RPAREN", "SEMICOLON")),
        gm.Production("setStatement", ("SET", "IDENTIFIER", "ASSIGN", "expression", "SEMICOLON")),
        gm.Production("expression", ("IDENTIFIER",)),
        gm.Production("expression", ("INTEGER",)),
    ),
    start_symbol="program",
)


def _render_transfer_language(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌉 Transfer Language")
    st.caption("A brand-new, unfamiliar mini-language: `emit(expr);` and `set IDENTIFIER = expr;`.")
    st.code("program ::= statement*\nstatement ::= emitStatement | setStatement\nemitStatement ::= EMIT LPAREN expression RPAREN SEMICOLON\nsetStatement ::= SET IDENTIFIER ASSIGN expression SEMICOLON\nexpression ::= IDENTIFIER | INTEGER", language=None)

    st.markdown("**Step 1 - classify:**")
    item = st.selectbox("Is `EMIT` a terminal or nonterminal?", ["(choose)", "terminal", "nonterminal"], key=f"{instance_id}_c1")
    item2 = st.selectbox("Is `emitStatement` a terminal or nonterminal?", ["(choose)", "terminal", "nonterminal"], key=f"{instance_id}_c2")

    st.markdown("**Step 2 - derive:** `emit(x);`")
    src = "emit(x);"
    tokens = _tiny_tokenize(src)
    term_seq = tuple(cat for cat, _ in tokens)
    trace = dm.bounded_derive(_TRANSFER_GRAMMAR, term_seq, start_symbol="emitStatement")
    derivable = trace is not None
    st.markdown(f"Real derivability check: **{derivable}**")

    st.markdown("**Step 3 - build the tree and AST:**")
    if trace is not None:
        tree = tm.build_tree_from_derivation(_TRANSFER_GRAMMAR, trace)

        class _Tok:
            def __init__(self, category, lexeme):
                self.category, self.lexeme = category, lexeme
        real_tokens = tuple(_Tok(cat, lex) for cat, lex in tokens)
        tm.attach_tokens(tree, real_tokens)
        st.code("\n".join(_tree_text(tree)), language=None)
        st.caption("A minimal AST here is simply: Emit(Identifier(x)) - the same abstraction principle as ForgeLang's Print(...).")

    if item == "terminal" and item2 == "nonterminal" and derivable:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Transferred the structural concepts to a language you've never seen before.")
    if is_complete(instance_id):
        st.caption("✓ Applied grammar/derivation/tree/AST concepts to a genuinely unfamiliar language.")


# --- 3.8.9: Complete ForgeLang Structure ------------------------------------------------


def _render_complete_forgelang_structure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧩 Complete ForgeLang Structure")
    src = "int result = (3 + 4) * 2;\nprint(result);"
    st.code(src, language=None)
    result = sm.parse_program(src)
    st.markdown("**Token-level structure:** " + ", ".join(f"{t.category}('{t.lexeme}')" for t in result.tokens))
    st.markdown(f"**Derivable from `program`?** {result.ok}")
    st.code("\n".join(_tree_text(result.tree)), language=None)
    for stmt in result.ast.statements:
        st.code(str(am.ast_shape(stmt)), language=None)
    explanation = st.text_area("Explain the precedence/grouping decisions this program's structure required", key=f"{instance_id}_exp")
    if explanation.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Produced the full token/derivation/tree/AST picture for a complete two-statement program.")


# --- 3.8.10: Compiler Forge Handoff -----------------------------------------------------


def _render_forge_handoff(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🤝 Compiler Forge Handoff")
    if st.button("Freeze the syntax contract for parser development", key=f"{instance_id}_freeze"):
        forge.set_ast_schema(["Program", "Declaration", "Assignment", "Print", "BinaryExpression", "Identifier", "IntegerLiteral"])
        forge.add_parse_tree_fixture("fx_print_ident", "print(x);", "basic print statement")
        forge.add_parse_tree_fixture("fx_declaration", "int x = 4;", "basic declaration")
        forge.add_parse_tree_fixture("fx_nested", "print((x + 2) * (y - 3));", "nested parenthesized expression")
        forge.add_ast_mapping("am_precedence", "x + 2 * 3", str(am.ast_shape(sm.parse_expression("x + 2 * 3").ast)))
        forge.set_syntax_contract_status("frozen_for_parser_development")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    project = forge.ensure_project()
    if project["syntax_contract"]["status"] == "frozen_for_parser_development":
        st.json(project["syntax_contract"])
        st.success("Arc 3 complete.")
        st.info("The compiler can now describe the structure it expects. The next challenge is teaching the parser how to predict and construct that structure from incoming tokens.")
    if is_complete(instance_id):
        st.caption("✓ Received the Arc 4 handoff with a real, frozen syntax contract.")
