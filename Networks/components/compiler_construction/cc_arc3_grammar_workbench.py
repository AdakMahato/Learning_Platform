"""Mission 3.2 "The Grammar Blueprint": building ForgeLang's real grammar
(Part 12). Also backs the Sandbox "Grammar Studio" (Part 36).

Modes via config["mode"]:
    "first_production"       - 3.2.1
    "terminal_vs_nonterminal" - 3.2.2
    "production_anatomy"     - 3.2.3
    "alternatives"           - 3.2.4
    "start_symbol"           - 3.2.5
    "lists_and_recursion"    - 3.2.6
    "ebnf_repetition"        - 3.2.7
    "expression_layers"      - 3.2.8
    "grammar_test_bench"     - 3.2.9
    "freeze_draft"           - 3.2.10
    "grammar_studio"         - Sandbox mode
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc3_grammar_model as gm
from components.compiler_construction import cc_arc3_derivation_model as dm
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc3_grammar_workbench"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "first_production": _render_first_production,
        "terminal_vs_nonterminal": _render_terminal_vs_nonterminal,
        "production_anatomy": _render_production_anatomy,
        "alternatives": _render_alternatives,
        "start_symbol": _render_start_symbol,
        "lists_and_recursion": _render_lists_and_recursion,
        "ebnf_repetition": _render_ebnf_repetition,
        "expression_layers": _render_expression_layers,
        "grammar_test_bench": _render_grammar_test_bench,
        "freeze_draft": _render_freeze_draft,
        "grammar_studio": _render_grammar_studio,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc3_grammar_workbench mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


_G = gm.FORGELANG_GRAMMAR


# --- 3.2.1: The First Production --------------------------------------------------


def _render_first_production(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌱 The First Production")
    st.markdown("`statement → printStatement`")
    st.caption("This alone says: one way to be a statement is to be a print statement. Now reveal its full token pattern:")
    if st.button("Reveal the full expansion", key=f"{instance_id}_reveal"):
        st.session_state[f"{instance_id}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if st.session_state.get(f"{instance_id}_revealed"):
        st.code("printStatement → PRINT LPAREN expression RPAREN SEMICOLON", language=None)
    if is_complete(instance_id):
        st.caption("✓ Saw a production expand into a real token pattern.")


# --- 3.2.2: Terminal vs Nonterminal -------------------------------------------------


def _render_terminal_vs_nonterminal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_tvn_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🔍 Terminal vs Nonterminal")
    items = ["PRINT", "IDENTIFIER", "INTEGER", "expression", "term", "statement"]
    for item in items:
        choice = st.radio(f"`{item}`?", ["terminal", "nonterminal"], key=f"{instance_id}_{item}", index=None, horizontal=True)
        if choice is not None:
            state[item] = choice
            real = gm.classify_symbol(_G, item)
            st.success("Correct.") if choice == real else st.warning(f"'{item}' is actually a {real}.")
    if len(state) == len(items):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Reasoned through terminal vs nonterminal classification.")


# --- 3.2.3: Production Anatomy --------------------------------------------------------


def _render_production_anatomy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🩻 Production Anatomy")
    prod = _G.productions_for("declaration")[0]
    st.markdown(f"**Left-hand side:** `{prod.lhs}`")
    st.markdown(f"**Right-hand side:** `{prod.rhs_display()}`")
    cols = st.columns(len(prod.rhs))
    for col, sym in zip(cols, prod.rhs):
        with col:
            st.markdown(f"`{sym}`")
            st.caption("terminal" if _G.is_terminal(sym) else "nonterminal")
    if st.button("I can label every part of this production", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Labeled left-hand side, right-hand side, terminals, and nonterminals.")


# --- 3.2.4: Alternatives ------------------------------------------------------------


def _render_alternatives(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔀 Alternatives")
    st.markdown("`statement → declaration | assignment | printStatement`")
    st.caption("Each `|` alternative is a separate, independent production with the same left-hand side.")
    remove = st.multiselect("If you REMOVED these alternatives, which token sequences would statement no longer represent?",
                             ["declaration (INT ...)", "assignment (IDENTIFIER = ...)", "printStatement (PRINT(...))"],
                             key=f"{instance_id}_remove")
    if remove:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info(f"Removing {', '.join(remove)} means `statement` could no longer directly represent those token shapes.")
    if is_complete(instance_id):
        st.caption("✓ Connected alternatives to which structures the grammar can and can't represent.")


# --- 3.2.5: The Start Symbol ---------------------------------------------------------


def _render_start_symbol(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏁 The Start Symbol")
    st.markdown(f"ForgeLang's start symbol is **`{_G.start_symbol}`**.")
    st.caption("The start symbol is where a complete derivation begins - it is the structural root of every valid ForgeLang program.")
    choice = st.radio("Can a derivation validly begin from `factor` instead?",
                       ["Yes, any nonterminal works", "No - only the declared start symbol begins a full derivation"],
                       key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct.") if choice.startswith("No") else st.warning("A derivation of a COMPLETE program must begin at the declared start symbol.")
    if is_complete(instance_id):
        st.caption("✓ Identified the start symbol as the structural root.")


# --- 3.2.6: Lists and Recursion -------------------------------------------------------


def _render_lists_and_recursion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔁 Lists and Recursion")
    st.code("program → statement_list\n\nstatement_list\n    → statement statement_list\n    | ε", language=None)
    st.caption("The epsilon alternative is what lets the list END. Without it, `statement_list` could never finish expanding.")
    choice = st.radio("What happens if the ε alternative is removed?",
                       ["Nothing changes", "No program could ever have a FINITE number of statements"],
                       key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Exactly - every derivation of statement_list would recurse forever.") if choice.endswith("finite number of statements") else \
            st.warning("Think about what stops the recursion: without ε, statement_list always re-expands into another statement_list.")
    if is_complete(instance_id):
        st.caption("✓ Understood why epsilon is required to terminate a recursive list production.")


# --- 3.2.7: EBNF Repetition -----------------------------------------------------------


def _render_ebnf_repetition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✳️ EBNF Repetition")
    st.markdown("Compact form: `statement*`")
    st.markdown("Normalizes to: `statement_list → statement statement_list | ε`")
    st.warning("**Misconception check:** grammar `*` is NOT regex `*`. Regex `*` repeats CHARACTERS inside an NFA loop (Arc 2). Grammar `*` repeats a STRUCTURAL SYMBOL, expanded into a recursive helper production with an epsilon base case.")
    choice = st.radio(
        "Does `statement*` build an NFA loop the way `[0-9]*` did in Arc 2?",
        ["Yes, it's the same mechanism", "No - it expands into a recursive production, not an automaton loop"],
        key=f"{instance_id}_q", index=None,
    )
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct - same symbol, completely different underlying mechanism.") if choice.startswith("No") else \
            st.warning("Regex `*` and grammar `*` share a symbol but not a mechanism - review the normalization above.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished EBNF grammar repetition from regex repetition.")


# --- 3.2.8: Build the Expression Layers -----------------------------------------------


def _render_expression_layers(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Build the Expression Layers")
    st.code("expression → term (PLUS term | MINUS term)*\nterm       → factor (STAR factor | SLASH factor)*\nfactor     → INTEGER | IDENTIFIER | LPAREN expression RPAREN", language=None)
    st.caption("Three layers exist so the grammar itself - not an algorithm - encodes which operators bind tighter. Arc 3.5 makes this necessity concrete.")
    if st.button("I see why there are three separate layers", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected the layered expression/term/factor structure.")


# --- 3.2.9: Grammar Test Bench --------------------------------------------------------


_TEST_BENCH_TOKENS: tuple[tuple[str, tuple[str, ...], bool], ...] = (
    ("INT IDENTIFIER ASSIGN INTEGER SEMICOLON", ("INT", "IDENTIFIER", "ASSIGN", "INTEGER", "SEMICOLON"), True),
    ("PRINT LPAREN IDENTIFIER RPAREN SEMICOLON", ("PRINT", "LPAREN", "IDENTIFIER", "RPAREN", "SEMICOLON"), True),
    ("PRINT IDENTIFIER SEMICOLON", ("PRINT", "IDENTIFIER", "SEMICOLON"), False),
    ("INT ASSIGN INTEGER SEMICOLON", ("INT", "ASSIGN", "INTEGER", "SEMICOLON"), False),
)


def _render_grammar_test_bench(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_bench_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🧪 Grammar Test Bench")
    st.caption("Predict whether ForgeLang's real grammar can derive each token sequence, THEN check.")
    for label, tokens, expected in _TEST_BENCH_TOKENS:
        st.code(label, language=None)
        guess = st.radio("Derivable?", ["Yes", "No"], key=f"{instance_id}_{label}", index=None, horizontal=True)
        if guess is not None:
            state[label] = guess
            actual = dm.check_derivability(_G, tokens).derivable
            correct = (guess == "Yes") == actual
            st.success(f"Correct - {'derivable' if actual else 'not derivable'}.") if correct else \
                st.warning(f"Actually {'derivable' if actual else 'not derivable'} - inspect which production would (or wouldn't) apply.")
    if len(state) == len(_TEST_BENCH_TOKENS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Investigated bounded derivability for valid and invalid token sequences.")


# --- 3.2.10: Freeze a Draft -----------------------------------------------------------


def _render_freeze_draft(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 💾 Freeze a Draft")
    st.caption("Save ForgeLang Syntax V1's grammar blueprint to the Compiler Forge Project - status: draft (not yet final).")
    if st.button("Save syntax blueprint as a draft", key=f"{instance_id}_save"):
        productions = [{"lhs": lhs, "alternatives": list(alts)} for lhs, alts in gm.FORGELANG_SYNTAX_V1_EBNF]
        forge.set_syntax_grammar("ForgeLang Syntax V1", sorted(gm.FORGELANG_TERMINALS), sorted(gm.FORGELANG_NONTERMINALS_LEARNER_FACING),
                                  _G.start_symbol, productions)
        forge.set_syntax_contract_status("draft")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Draft saved to your Compiler Forge Project.")
    project = forge.ensure_project()
    if project["syntax_contract"]["status"] != "not started":
        st.json(project["syntax_contract"])
    if is_complete(instance_id):
        st.caption("✓ Saved the first syntax blueprint draft.")


# --- Sandbox: Grammar Studio -----------------------------------------------------------


def _render_grammar_studio(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧰 Grammar Studio")
    st.caption("Inspect ForgeLang's real grammar, test any token sequence for derivability, and explore possible structures. Nothing here touches your frozen mission progress.")
    nt = st.selectbox("Inspect productions for", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    for p in _G.productions_for(nt):
        st.code(f"{p.lhs} → {p.rhs_display()}", language=None)
    st.divider()
    seq = st.text_input("Token sequence to test (space-separated terminals)", value="INT IDENTIFIER ASSIGN INTEGER SEMICOLON", key=f"{instance_id}_seq")
    start = st.selectbox("Start symbol for this test", sorted(_G.nonterminals), index=sorted(_G.nonterminals).index("program"), key=f"{instance_id}_start")
    if st.button("Check derivability", key=f"{instance_id}_check"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        tokens = tuple(seq.split())
        trace = dm.bounded_derive(_G, tokens, start_symbol=start)
        if trace is None:
            st.error(f"Not derivable from '{start}' within the bounded search.")
        else:
            st.success(f"Derivable in {len(trace.steps)} steps.")
            for step in trace.steps:
                st.caption(f"{dm.sentential_form_display(step.form_before)}  ⇒  {dm.sentential_form_display(step.form_after)}   [{step.production.lhs} → {step.production.rhs_display()}]")
    if is_complete(instance_id):
        st.caption("✓ Explored the Grammar Studio.")
