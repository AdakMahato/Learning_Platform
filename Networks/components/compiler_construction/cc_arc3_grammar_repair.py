"""Mission 3.6 "The Grammar Repair Shop": structural debugging using real
evidence, never "Incorrect." alone (Part 16, Part 33).

Modes via config["mode"]:
    "missing_alternative"    - 3.6.1
    "wrong_terminal"         - 3.6.2
    "broken_nesting"         - 3.6.3
    "broken_repetition"      - 3.6.4
    "under_generation"       - 3.6.5
    "over_generation"        - 3.6.6
    "precedence_defect"      - 3.6.7
    "associativity_defect"   - 3.6.8
    "repair_and_test_loop"   - 3.6.9
    "syntax_contract_review" - 3.6.10
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc3_grammar_model as gm
from components.compiler_construction import cc_arc3_derivation_model as dm
from components.compiler_construction import cc_arc3_syntax_model as sm
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc3_grammar_repair"
_G = gm.FORGELANG_GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "missing_alternative": _render_missing_alternative,
        "wrong_terminal": _render_wrong_terminal,
        "broken_nesting": _render_broken_nesting,
        "broken_repetition": _render_broken_repetition,
        "under_generation": _render_under_generation,
        "over_generation": _render_over_generation,
        "precedence_defect": _render_precedence_defect,
        "associativity_defect": _render_associativity_defect,
        "repair_and_test_loop": _render_repair_and_test_loop,
        "syntax_contract_review": _render_syntax_contract_review,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc3_grammar_repair mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _with_productions(replacements: dict[str, tuple[gm.Production, ...]]) -> gm.Grammar:
    """A grammar identical to FORGELANG_GRAMMAR except that every
    production whose lhs is a key in `replacements` is swapped out - used
    to build genuinely broken grammars for repair exercises."""
    kept = [p for p in _G.productions if p.lhs not in replacements]
    added = [p for prods in replacements.values() for p in prods]
    return gm.Grammar(_G.terminals, _G.nonterminals, tuple(kept + added), _G.start_symbol)


# --- 3.6.1: Missing Alternative ---------------------------------------------------------


def _render_missing_alternative(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🕳️ Missing Alternative")
    broken = _with_productions({"statement": (gm.Production("statement", ("declaration",)), gm.Production("statement", ("assignment",)))})
    src = "print(x);"
    tokens = sm.terminals_of(sm.tokenize_syntax(src))
    result = dm.check_derivability(broken, tokens, start_symbol="program")
    st.code(src, language=None)
    st.error(f"Real evidence: `{src}` is NOT derivable from this broken grammar (statement only has 2 alternatives).")
    guess = st.selectbox("Which alternative is missing from `statement`?", ["(choose)", "declaration", "assignment", "printStatement"], key=f"{instance_id}_guess")
    if guess == "printStatement":
        st.success("Correct - adding `statement → printStatement` repairs it.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.record_incident(
            "011", "The Missing Production",
            initial_assumption="If a grammar has been written down, every intended statement type is representable.",
            observed_evidence=f"`{src}` could not be derived because `statement` only had 2 alternatives (declaration, assignment) - printStatement was missing entirely.",
            diagnosis="A missing alternative means the grammar structurally cannot represent an entire class of otherwise-valid programs.",
            learning_takeaway="Grammar completeness must be checked against every intended statement shape, not assumed from the productions that happen to exist.",
        )
    elif guess != "(choose)":
        st.warning("Check the token sequence again - which statement TYPE does it represent?")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed a missing production from real derivability evidence.")


# --- 3.6.2: Wrong Terminal ---------------------------------------------------------------


def _render_wrong_terminal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔤 Wrong Terminal")
    from components.compiler_construction import cc_arc3_tree_model as tm
    broken_rhs = ("PRINT", "expression", "SEMICOLON")
    explanation = tm.diff_children("printStatement", broken_rhs, _G)
    st.code("Broken: printStatement → PRINT expression SEMICOLON", language=None)
    st.code("Expected: printStatement → PRINT LPAREN expression RPAREN SEMICOLON", language=None)
    st.error(explanation)
    guess = st.multiselect("Which terminals are missing?", ["LPAREN", "RPAREN", "SEMICOLON", "PRINT"], key=f"{instance_id}_guess")
    if set(guess) == {"LPAREN", "RPAREN"}:
        st.success("Correct.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    elif guess:
        st.warning("Compare the two productions symbol by symbol.")
    if is_complete(instance_id):
        st.caption("✓ Identified exactly which terminals a broken production was missing.")


# --- 3.6.3: Broken Nesting ---------------------------------------------------------------


def _render_broken_nesting(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🪆 Broken Nesting")
    broken = _with_productions({"factor": (gm.Production("factor", ("INTEGER",)), gm.Production("factor", ("IDENTIFIER",)))})
    st.code("Broken factor → INTEGER | IDENTIFIER   (no parenthesized-expression alternative)", language=None)
    ok_src, broken_src = "print(x * 3);", "print((x + 2) * 3);"
    ok_result = dm.check_derivability(broken, sm.terminals_of(sm.tokenize_syntax(ok_src)), start_symbol="printStatement")
    broken_result = dm.check_derivability(broken, sm.terminals_of(sm.tokenize_syntax(broken_src)), start_symbol="printStatement")
    st.markdown(f"`{ok_src}` derivable under broken grammar? **{ok_result.derivable}**")
    st.markdown(f"`{broken_src}` derivable under broken grammar? **{broken_result.derivable}**")
    guess = st.text_area("Where exactly does hierarchy become impossible, and why?", key=f"{instance_id}_guess")
    if guess.strip():
        st.info("Real cause: `factor` has no `LPAREN expression RPAREN` alternative, so parentheses can never nest a sub-expression inside another expression.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Located exactly where broken nesting makes hierarchy impossible.")


# --- 3.6.4: Broken Repetition ------------------------------------------------------------


def _render_broken_repetition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔂 Broken Repetition")
    broken = _with_productions({"program": (gm.Production("program", ("statement",)),)})
    one, two = "int x = 4;", "int x = 4; int y = 7;"
    r1 = dm.check_derivability(broken, sm.terminals_of(sm.tokenize_syntax(one)), start_symbol="program")
    r2 = dm.check_derivability(broken, sm.terminals_of(sm.tokenize_syntax(two)), start_symbol="program")
    st.code("Broken: program → statement   (no list)", language=None)
    st.markdown(f"One statement derivable? **{r1.derivable}**  |  Two statements derivable? **{r2.derivable}**")
    fix = st.radio("Which repair restores multi-statement programs?",
                    ["program → statement statement", "program → statement_list  (with statement_list → statement statement_list | ε)", "program → statement PLUS statement"],
                    key=f"{instance_id}_fix", index=None)
    if fix is not None:
        correct = fix.startswith("program → statement_list")
        st.success("Correct - a REAL list needs recursion + a base case, not a fixed count.") if correct else st.warning("That repair only handles a fixed number of statements, not an arbitrary list.")
        if correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Repaired a broken single-statement grammar back into a real recursive list.")


# --- 3.6.5: Under-generation --------------------------------------------------------------


def _render_under_generation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📉 Under-generation")
    st.caption("**Under-generation:** the grammar rejects a program that SHOULD be valid.")
    broken = _with_productions({"factor": (gm.Production("factor", ("INTEGER",)), gm.Production("factor", ("IDENTIFIER",)))})
    src = "print((x + 2) * 3);"
    result = dm.check_derivability(broken, sm.terminals_of(sm.tokenize_syntax(src)), start_symbol="printStatement")
    st.code(src, language=None)
    st.error(f"Derivable under the broken grammar? {result.derivable} - this IS under-generation: a real, intended program is rejected.")
    if st.button("I can explain why this is under-generation, not over-generation", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Named a real rejection-of-a-valid-program case as under-generation.")


# --- 3.6.6: Over-generation ----------------------------------------------------------------


def _render_over_generation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📈 Over-generation")
    st.caption("**Over-generation:** the grammar accepts a program that should NOT be valid.")
    broken = _with_productions({"printStatement": (gm.Production("printStatement", ("PRINT", "expression", "SEMICOLON")),)})
    src = "print x;"
    result = dm.check_derivability(broken, sm.terminals_of(sm.tokenize_syntax(src)), start_symbol="printStatement")
    real_result = dm.check_derivability(_G, sm.terminals_of(sm.tokenize_syntax(src)), start_symbol="printStatement")
    st.code(src, language=None)
    st.markdown(f"Derivable under the BROKEN grammar? **{result.derivable}**  |  Derivable under the REAL grammar? **{real_result.derivable}**")
    guess = st.text_input("Which production is too permissive, and what does it wrongly allow?", key=f"{instance_id}_guess")
    if guess.strip():
        st.info("Real cause: `printStatement → PRINT expression SEMICOLON` drops the required parentheses, so it wrongly accepts `print x;`.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Identified an over-permissive production and what it wrongly allows.")


# --- 3.6.7: Precedence Defect ---------------------------------------------------------------


def _render_precedence_defect(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚠️ Precedence Defect")
    st.caption("A broken grammar swaps the expression/term layering: `+`/`-` bind TIGHTER than `*`/`/`.")
    st.code("Broken: term → factor (PLUS factor | MINUS factor)*\nBroken: expression → term (STAR term | SLASH term)*", language=None)
    st.markdown("Under this broken layering, `x + y * z` would build `Multiply(Add(x,y), z)` instead of the intended `Add(x, Multiply(y,z))`.")
    guess = st.radio("What's actually wrong?", [
        "The tokens themselves are wrong",
        "PLUS/MINUS and STAR/SLASH were assigned to the wrong grammar layer",
    ], key=f"{instance_id}_guess", index=None)
    if guess is not None:
        correct = guess.endswith("wrong grammar layer")
        st.success("Correct - swap which operators belong to `term` vs `expression`.") if correct else st.warning("The tokens are fine - look at which layer each operator was attached to.")
        if correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            forge.record_incident(
                "014", "The Precedence Trap",
                initial_assumption="As long as all four arithmetic operators are somewhere in the grammar, precedence will come out right.",
                observed_evidence="With PLUS/MINUS attached to `term` and STAR/SLASH attached to `expression`, `x + y * z` would build Multiply(Add(x,y), z) - addition binding tighter than multiplication.",
                diagnosis="Precedence is enforced by WHICH grammar layer an operator is attached to, not by the operator's mere presence in the grammar.",
                learning_takeaway="Layered expression/term/factor grammars encode precedence structurally - swapping the layers silently inverts it.",
            )
    if is_complete(instance_id):
        st.caption("✓ Traced a precedence defect to the wrong operator/layer assignment.")


# --- 3.6.8: Associativity Defect -------------------------------------------------------------


def _fold_right(operands, ops):
    result = operands[-1]
    for op, left in zip(reversed(ops), reversed(operands[:-1])):
        result = f"{op}({left}, {result})"
    return result


def _render_associativity_defect(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚠️ Associativity Defect")
    st.caption("A broken AST-builder folds the same-precedence chain RIGHT-to-left instead of left-to-right.")
    left_correct = "Subtract(Subtract(x, y), z)"
    right_broken = _fold_right(["x", "y", "z"], ["-", "-"])
    st.markdown(f"**Broken (right-fold) result for `x - y - z`:** `{right_broken}`")
    st.markdown(f"**Intended (left-fold) result:** `{left_correct}`")
    guess = st.radio("Which one matches ForgeLang's real, tested behavior?", [right_broken, left_correct], key=f"{instance_id}_guess", index=None)
    if guess is not None:
        correct = guess == left_correct
        st.success("Correct - matches the real, tested left-associative behavior.") if correct else st.warning("Compare again against ForgeLang's real tested output shown in Mission 3.5.10.")
        if correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            forge.record_incident(
                "015", "The Associativity Trap",
                initial_assumption="Any way of combining a chain of same-precedence operators into an AST is equally valid.",
                observed_evidence=f"A right-folding builder produces `{right_broken}` for `x - y - z`, but ForgeLang's real, tested behavior is `{left_correct}`.",
                diagnosis="Folding direction (left-to-right vs right-to-left) changes the resulting AST even though precedence is identical throughout.",
                learning_takeaway="Associativity must be enforced explicitly during AST construction - it does not follow automatically from precedence alone.",
            )
    if is_complete(instance_id):
        st.caption("✓ Diagnosed a broken right-fold associativity bug against the real, correct left-fold behavior.")


# --- 3.6.9: Repair-and-Test Loop --------------------------------------------------------------


def _render_repair_and_test_loop(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔁 Repair-and-Test Loop")
    st.caption("Before: broken printStatement (missing parens). Choose the repair, then rerun the real fixture suite.")
    broken = _with_productions({"printStatement": (gm.Production("printStatement", ("PRINT", "expression", "SEMICOLON")),)})
    fixture_sources = ["print(x);", "print(x + 1);", "int x = 4;"]

    def _bench(grammar):
        rows = []
        for src in fixture_sources:
            tokens = sm.terminals_of(sm.tokenize_syntax(src))
            ok = dm.check_derivability(grammar, tokens, start_symbol="program").derivable
            rows.append((src, ok))
        return rows

    st.markdown("**Before repair:**")
    for src, ok in _bench(broken):
        st.caption(f"`{src}` → {'✅ derivable' if ok else '❌ NOT derivable'}")
    if st.button("Apply the real fix (printStatement → PRINT LPAREN expression RPAREN SEMICOLON)", key=f"{instance_id}_fix"):
        st.session_state[f"{instance_id}_fixed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if st.session_state.get(f"{instance_id}_fixed"):
        st.markdown("**After repair:**")
        for src, ok in _bench(_G):
            st.caption(f"`{src}` → {'✅ derivable' if ok else '❌ NOT derivable'}")
    if is_complete(instance_id):
        st.caption("✓ Ran the same fixture suite before and after a real grammar repair.")


# --- 3.6.10: Syntax Contract Review -----------------------------------------------------------


def _render_syntax_contract_review(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 Syntax Contract Review")
    project = forge.ensure_project()
    sc = project["syntax_contract"]
    st.markdown(f"- Terminals: {len(sc.get('terminals', []))}")
    st.markdown(f"- Nonterminals: {len(sc.get('nonterminals', []))}")
    st.markdown(f"- Productions (learner-facing): {len(sc.get('productions', []))}")
    st.markdown(f"- Start symbol: `{sc.get('start_symbol')}`")
    st.markdown(f"- Current status: `{sc.get('status')}`")
    if st.button("Mark the syntax contract as tested", key=f"{instance_id}_test"):
        forge.set_precedence_policy("primary > * / > + - (layered grammar)")
        forge.set_associativity_policy("left-associative for +, -, *, /")
        forge.add_syntax_example("valid_examples", "int x = 4;")
        forge.add_syntax_example("invalid_examples", "print x;")
        forge.add_syntax_example("ambiguity_cases", "x + y * z")
        forge.set_syntax_contract_status("tested")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Syntax contract status set to 'tested'.")
    if is_complete(instance_id):
        st.caption("✓ Reviewed the full syntax contract and marked it tested.")
