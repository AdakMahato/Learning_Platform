"""Mission 3.1 "The Token Pile": feeling the limitation of lexical
analysis before any grammar vocabulary is introduced (Part 11).

Modes via config["mode"]:
    "token_stream"          - 3.1.1
    "find_groups"           - 3.1.2
    "different_structure"   - 3.1.3
    "nesting_problem"       - 3.1.4
    "why_lexer_stops"       - 3.1.5
    "flat_to_nested"        - 3.1.6
    "syntax_rule_intro"     - 3.1.7
    "terminal_or_structure" - 3.1.8
    "formalize_layer"       - 3.1.9
    "investigation_summary" - 3.1.10
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc3_syntax_model as sm
from components.compiler_construction import cc_arc3_grammar_model as gm
from components.compiler_construction import cc_forge_state as forge

_NAMESPACE = "cc_arc3_token_pile"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "token_stream": _render_token_stream,
        "find_groups": _render_find_groups,
        "different_structure": _render_different_structure,
        "nesting_problem": _render_nesting_problem,
        "why_lexer_stops": _render_why_lexer_stops,
        "flat_to_nested": _render_flat_to_nested,
        "syntax_rule_intro": _render_syntax_rule_intro,
        "terminal_or_structure": _render_terminal_or_structure,
        "formalize_layer": _render_formalize_layer,
        "investigation_summary": _render_investigation_summary,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc3_token_pile mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _token_rows(tokens) -> None:
    for t in tokens:
        st.markdown(f"`{t.category}(\"{t.lexeme}\")` — span [{t.start.index},{t.end.index})")


# --- 3.1.1: The Token Stream --------------------------------------------------


def _render_token_stream(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧾 The Token Stream")
    src = "print(x + 2 * 3);"
    st.code(src, language=None)
    tokens = sm.tokenize_syntax(src)
    st.caption("You already built the lexer. It correctly tells you what each piece is. But can you tell which pieces belong together?")
    _token_rows(tokens)
    if st.button("I see the raw token stream", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected the real Arc 2 token stream for a genuine ForgeLang statement.")


# --- 3.1.2: Find the Groups ----------------------------------------------------


def _render_find_groups(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_groups_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🧩 Find the Groups")
    src = "print(x + 2 * 3);"
    st.code(src, language=None)
    st.caption("Without using any technical terms yet - which tokens feel like they belong together?")
    for label, question in (
        ("g1", "Do `2` and `3` (around the `*`) feel like one unit?"),
        ("g2", "Does `x` combine with the result of `2 * 3` (around the `+`)?"),
        ("g3", "Does the whole `(...)` combine with `print` as one unit?"),
    ):
        choice = st.radio(question, ["Yes", "No"], key=f"{instance_id}_{label}", index=None, horizontal=True)
        if choice is not None:
            state[label] = choice
    if len(state) == 3:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Right - `2 * 3` groups first, then combines with `x`, then the whole expression combines with `print(...)`. That nested grouping is exactly what's missing from a flat token list.")
    if is_complete(instance_id):
        st.caption("✓ Identified real structural regions by feel, before any formal vocabulary.")


# --- 3.1.3: Same Tokens, Different Structure -----------------------------------


def _render_different_structure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔀 Same Tokens, Different Structure")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**x + y * z**")
        st.caption("Which two tokens do you think group first?")
        a = st.radio("Grouping for `x + y * z`", ["x and +", "y and z (around *)"], key=f"{instance_id}_a", index=None)
    with col2:
        st.markdown("**(x + y) * z**")
        st.caption("The parentheses make the grouping explicit.")
        b = st.radio("Grouping for `(x + y) * z`", ["x and y (around +)", "y and z"], key=f"{instance_id}_b", index=None)
    if a is not None and b is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        correct = a == "y and z (around *)" and b == "x and y (around +)"
        st.success("Correct - the same operators, in the same order, group completely differently depending on structure.") if correct else \
            st.warning("Compare again: in `x + y * z`, multiplication groups tighter without parentheses; in `(x + y) * z`, parentheses force addition to group first.")
    if is_complete(instance_id):
        st.caption("✓ Saw that identical tokens can require different hierarchical groupings.")


# --- 3.1.4: The Nesting Problem -------------------------------------------------


def _render_nesting_problem(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🪆 The Nesting Problem")
    src = "print((x + 2) * 3);"
    st.code(src, language=None)
    st.markdown("outer group: `print( ... )`")
    st.markdown("&nbsp;&nbsp;&nbsp;&nbsp;↓ inner group: `(x + 2)`", unsafe_allow_html=True)
    st.markdown("&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;↓ expression inside: `x + 2`", unsafe_allow_html=True)
    st.caption("This is not yet called a 'parse tree' - just notice that groups can nest inside other groups, arbitrarily deep.")
    if st.button("I see the nested groups", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Observed arbitrary-depth nesting in a real ForgeLang statement.")


# --- 3.1.5: Why the Lexer Stops Here --------------------------------------------


def _render_why_lexer_stops(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛑 Why the Lexer Stops Here")
    st.markdown(
        "The lexer can identify `PRINT`, `LPAREN`, `IDENTIFIER`, `PLUS`, `INTEGER`, `STAR`, `RPAREN`, `SEMICOLON` - "
        "**correctly, every time.** But it does not establish which tokens form a group with which other tokens."
    )
    st.caption("The lexer is not broken - it is doing a different job entirely: recognizing individual pieces, not their relationships.")
    choice = st.radio(
        "Does this mean the lexer made a mistake?",
        ["Yes, it should have grouped them", "No, grouping was never its job"],
        key=f"{instance_id}_q", index=None,
    )
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct - the lexer's job ends at recognizing tokens.") if choice.startswith("No") else \
            st.warning("The lexer is working exactly as designed. Recognizing individual tokens and grouping them into structure are two different jobs.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished the lexer's real job from the job it was never meant to do.")


# --- 3.1.6: From Flat to Nested --------------------------------------------------


def _render_flat_to_nested(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_flat_instances", {}).setdefault(instance_id, {"selected": []})
    st.markdown("#### 📐 From Flat to Nested")
    src_tokens = ["x", "+", "2", "*", "3"]
    st.code(" ".join(src_tokens), language=None)
    st.caption("Select the region you think should become ONE nested group first.")
    choice = st.selectbox("Choose the first region to group", ["(select)", "x + 2", "2 * 3", "+ 2 *"], key=f"{instance_id}_pick")
    if choice == "2 * 3":
        st.success("Right - `2 * 3` becomes one nested unit first; THEN it combines with `x` under `+`.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    elif choice != "(select)":
        st.warning("Try again - which two tokens, read together, form a tighter unit before anything else combines with them?")
    if is_complete(instance_id):
        st.caption("✓ Chose which flat region becomes a nested structural unit first.")


# --- 3.1.7: What Does the Compiler Need? ----------------------------------------


def _render_syntax_rule_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📏 What Does the Compiler Need?")
    st.info("**Syntax rule:** a rule describing how smaller structural pieces can form a larger structural piece.")
    st.info("**Grammar:** a complete, precise collection of syntax rules for a language.")
    st.caption("These two ideas are exactly what's missing from a flat token stream - and exactly what the rest of this arc builds.")
    if st.button("I understand what a syntax rule and a grammar are for", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Introduced syntax rule and grammar as the missing layer.")


# --- 3.1.8: Terminal or Structure? ----------------------------------------------


def _render_terminal_or_structure(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_classify_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🏷️ Terminal or Structure?")
    st.caption("Classify each real ForgeLang item by its compiler role.")
    items = ["PRINT", "INTEGER", "IDENTIFIER", "expression", "term", "factor", "statement"]
    g = gm.FORGELANG_GRAMMAR
    for item in items:
        choice = st.radio(f"`{item}` is a...", ["terminal (an actual token)", "nonterminal (a structural category)"], key=f"{instance_id}_{item}", index=None)
        if choice is not None:
            state[item] = choice
            real = gm.classify_symbol(g, item)
            correct = (real == "terminal") == choice.startswith("terminal")
            st.success("Correct.") if correct else st.warning(f"Actually, `{item}` is a {real} in ForgeLang's real grammar.")
    if len(state) == len(items):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Classified real ForgeLang symbols as terminal or nonterminal using the actual grammar.")


# --- 3.1.9: Formalize the Layer --------------------------------------------------


def _render_formalize_layer(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧭 Formalize the Layer")
    st.markdown("characters\n\n&nbsp;&nbsp;↓ *(lexical analysis)*\n\ntokens\n\n&nbsp;&nbsp;↓ **(syntax analysis)**\n\nsyntax structure", unsafe_allow_html=True)
    st.caption("Syntax analysis is the process of discovering this structure. A grammar is the precise specification it checks against.")
    if st.button("I see where syntax analysis fits", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Placed syntax analysis correctly between tokens and structure.")


# --- 3.1.10: Investigation Summary ------------------------------------------------


def _render_investigation_summary(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_summary_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 📝 Investigation Summary")
    st.caption("Construct your own explanation - this is not a multiple-choice recap.")
    q1 = st.text_area("Why is tokenization alone insufficient to know a program's structure?", key=f"{instance_id}_q1")
    q2 = st.text_area("What does a grammar add that a token stream does not have?", key=f"{instance_id}_q2")
    q3 = st.text_input("In one line: what is the difference between a terminal and a nonterminal?", key=f"{instance_id}_q3")
    if q1.strip() and q2.strip() and q3.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        forge.record_incident(
            "010", "The Token Pile",
            initial_assumption="A correct token stream should be enough to understand a program's structure.",
            observed_evidence="`print(x + 2 * 3);` tokenizes perfectly, but nothing in the flat token list says which tokens group together.",
            diagnosis="Lexical analysis recognizes individual tokens; it has no mechanism for hierarchical grouping. That is syntax analysis's job.",
            learning_takeaway="A validated token stream is not yet a program structure - grammar and syntax analysis are a genuinely separate layer.",
        )
        st.success("Recorded. Next: build ForgeLang's real grammar blueprint.")
    if is_complete(instance_id):
        st.caption("✓ Summarized the token-pile investigation in your own words.")
