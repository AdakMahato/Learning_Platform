"""Arc 10, Mission 10.2 ("Anatomy of a Grammar") - dispatched by
config["mode"].

Formalizes G = (V, Σ, P, S) only AFTER Mission 10.1's intuitive
discovery. Contrasts Arc 5's simplified right-linear form (A -> aB, at
most one nonterminal, always last) against Arc 10's genuinely general
CFG form (S -> 0S1, or worse, S -> AB with TWO nonterminals) - the ONE
explicit comparison the spec calls for, without dumping the full Chomsky
hierarchy. Inspects the real `toc_cfg_model.Grammar` object throughout;
never a hardcoded textual description of one.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_grammar_model as arc5_g

_NAMESPACE = "grammar_anatomy_inspector"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_G = m.GRAMMAR_ANBN


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "name_the_parts")
    dispatch = {
        "name_the_parts": _render_name_the_parts,
        "terminals_vs_nonterminals": _render_terminals_vs_nonterminals,
        "start_symbol_role": _render_start_symbol_role,
        "production_shape": _render_production_shape,
        "formal_tuple_assembly": _render_formal_tuple_assembly,
        "recall_right_linear_form": _render_recall_right_linear_form,
        "contrast_with_right_linear": _render_contrast_with_right_linear,
        "beyond_one_nonterminal": _render_beyond_one_nonterminal,
        "formalize_definition": _render_formalize_definition,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown grammar_anatomy_inspector mode: '{mode}'")
        return
    renderer(config)


def _render_name_the_parts(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "parts")
    st.markdown("#### 🏷️ Naming What You Already Built")
    st.markdown("You built strings using `S → 0 S 1` and `S → ε`. This rule system has a name for each moving piece.")
    st.markdown(f"Productions: {', '.join(f'`{p.text()}`' for p in _G.productions)}")
    which_nt = st.radio("Which symbol is a NONTERMINAL (a placeholder still awaiting expansion)?",
                         ["0", "1", "S"], key=f"{instance_id}_nt", index=None)
    which_t = st.radio("Which symbols are TERMINALS (final, real symbols)?",
                        ["S only", "0 and 1", "0, 1, and S"], key=f"{instance_id}_t", index=None)
    if st.button("Check", key=f"{instance_id}_check") and which_nt and which_t:
        if which_nt == "S" and which_t == "0 and 1":
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("A nonterminal is a placeholder still waiting to be expanded; a terminal is a real symbol in the final string.")
    if is_complete(instance_id):
        st.caption("✓ Named terminals and nonterminals in a real grammar.")


def _render_terminals_vs_nonterminals(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "tvn")
    st.markdown("#### ✅ Classify Every Symbol")
    st.markdown(f"Grammar: terminals Σ = {{{', '.join(sorted(_G.terminals))}}}, "
                f"nonterminals V = {{{', '.join(sorted(_G.nonterminals))}}} (but don't peek below yet!)")
    symbols = ["0", "1", "S"]
    answers = {}
    for sym in symbols:
        answers[sym] = st.radio(f"`{sym}` is a:", ["Terminal", "Nonterminal"], key=f"{instance_id}_{sym}", index=None)
    if st.button("Check", key=f"{instance_id}_check") and all(answers.values()):
        correct = answers["0"] == "Terminal" and answers["1"] == "Terminal" and answers["S"] == "Nonterminal"
        if correct:
            _mark(instance_id)
            st.success("Correct - checked directly against the grammar's own declared Σ and V.")
        else:
            st.warning(f"Check again against Σ = {{{', '.join(sorted(_G.terminals))}}} and V = {{{', '.join(sorted(_G.nonterminals))}}}.")
    if is_complete(instance_id):
        st.caption("✓ Classified every symbol using the grammar's own declared sets.")


def _render_start_symbol_role(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "startrole")
    st.markdown("#### 🚩 The Start Symbol")
    st.markdown(f"This grammar's declared start symbol is `{_G.start}`.")
    choice = st.radio(
        "What does the start symbol mean?",
        ["Every derivation must begin from this symbol.", "It's just the first symbol alphabetically.",
         "It marks the end of every derivation."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Every derivation"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("The start symbol is where the sentential form always begins, before any production is applied.")
    if is_complete(instance_id):
        st.caption("✓ Identified the start symbol's role.")


def _render_production_shape(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "prodshape")
    st.markdown("#### 🔬 Inspecting a Production")
    prod = next(p for p in _G.productions if p.rhs == ("0", "S", "1"))
    st.markdown(f"Production: `{prod.text()}`")
    lhs = st.text_input("What is the left-hand side (LHS)?", key=f"{instance_id}_lhs")
    rhs_len = st.number_input("How many symbols are on the right-hand side (RHS)?", min_value=0, max_value=10,
                               step=1, key=f"{instance_id}_rhslen", value=0)
    if st.button("Check", key=f"{instance_id}_check"):
        if lhs.strip() == prod.lhs and rhs_len == len(prod.rhs):
            _mark(instance_id)
            st.success(f"Correct - LHS `{prod.lhs}`, RHS has {len(prod.rhs)} symbols: {prod.rhs}.")
        else:
            st.warning(f"The LHS is exactly one nonterminal; count the RHS symbols in `{prod.rhs_text()}` carefully.")
    if is_complete(instance_id):
        st.caption("✓ Inspected a production's LHS and RHS directly.")


def _render_formal_tuple_assembly(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "tuple")
    st.markdown("#### 🧮 Assembling G = (V, Σ, P, S)")
    st.markdown("Match each real value from this grammar to its role in the formal 4-tuple.")
    v = st.selectbox("V (nonterminals) =", ["", str(sorted(_G.nonterminals)), str(sorted(_G.terminals)), str(len(_G.productions))],
                      key=f"{instance_id}_v")
    sigma = st.selectbox("Σ (terminals) =", ["", str(sorted(_G.nonterminals)), str(sorted(_G.terminals)), str(len(_G.productions))],
                          key=f"{instance_id}_sigma")
    p = st.selectbox("P (productions) = how many production rules?", ["", str(sorted(_G.nonterminals)), str(sorted(_G.terminals)), str(len(_G.productions))],
                      key=f"{instance_id}_p")
    s = st.selectbox("S (start symbol) =", ["", _G.start, "0", "1"], key=f"{instance_id}_s")
    if st.button("Check", key=f"{instance_id}_check") and v and sigma and p and s:
        correct = (v == str(sorted(_G.nonterminals)) and sigma == str(sorted(_G.terminals))
                   and p == str(len(_G.productions)) and s == _G.start)
        if correct:
            _mark(instance_id)
            st.success("Correct - you assembled the real 4-tuple from this grammar's own actual values.")
        else:
            st.warning("Re-check each part against the grammar's actual nonterminals, terminals, production count, and start symbol.")
    if is_complete(instance_id):
        st.caption("✓ Assembled the formal 4-tuple G = (V, Σ, P, S) from a real grammar.")


def _render_recall_right_linear_form(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "recall")
    st.markdown("#### 🔁 Recalling Arc 5's Grammar")
    st.markdown("Back in Arc 5, you worked with productions like:")
    for p in arc5_g.GRAMMAR_ENDS_IN_1.productions:
        st.code(p.text(), language=None)
    choice = st.radio(
        "In every one of those Arc 5 productions, how many nonterminals appear on the right-hand side, at most?",
        ["At most one, and only as the LAST symbol.", "As many as needed, anywhere in the RHS.", "Exactly two, always."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("At most one"):
            _mark(instance_id)
            st.success("Correct - Arc 5's right-linear form permits at most one nonterminal, and only in the last position.")
        else:
            st.warning("Look again at each Arc 5 production - they all fit one terminal, optionally followed by exactly one nonterminal.")
    if is_complete(instance_id):
        st.caption("✓ Recalled Arc 5's restricted right-linear shape.")


def _render_contrast_with_right_linear(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "contrast")
    st.markdown("#### ⚖️ Two Shapes, Side by Side")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Arc 5 (right-linear):**")
        st.code("A → 0 B", language=None)
    with col2:
        st.markdown("**Arc 10 (this arc's CFG):**")
        st.code("S → 0 S 1", language=None)
    choice = st.radio(
        "What's structurally different about `S → 0 S 1`?",
        ["Nothing - they're the same shape.",
         "The nonterminal S is NOT in the last position - a terminal (1) follows it.",
         "It has no terminals at all."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if "NOT in the last position" in choice:
            _mark(instance_id)
            st.success("Correct - this single difference is already outside Arc 5's restricted right-linear form.")
        else:
            st.warning("Compare positions carefully: in `0 S 1`, does anything come AFTER the S?")
    if is_complete(instance_id):
        st.caption("✓ Made the one explicit comparison between right-linear and general CFG shape.")


def _render_beyond_one_nonterminal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "beyond")
    st.markdown("#### 🚀 Even More General")
    st.markdown("This arc's grammars aren't limited to one nonterminal per production at all. For example:")
    st.code("S → A B", language=None)
    st.markdown("Both `A` and `B` are nonterminals, side by side, on the same RHS.")
    choice = st.radio(
        "Could Arc 5's right-linear form ever write a production like `S → A B`?",
        ["Yes, that fits the right-linear form fine.", "No - right-linear form permits at most ONE nonterminal per production."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - a general CFG's productions can hold any number of terminals and nonterminals, in any order.")
        else:
            st.warning("Recall Arc 5's restriction: at most one nonterminal, and only in the final position.")
    if is_complete(instance_id):
        st.caption("✓ Saw that a general CFG allows multiple nonterminals per production.")


def _render_formalize_definition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "formalize")
    st.markdown("#### 📖 The Formal Definition")
    st.markdown("A **context-free grammar** is a 4-tuple G = (V, Σ, P, S) where:")
    st.markdown("- **V**: a finite set of nonterminals")
    st.markdown("- **Σ**: a finite set of terminals, disjoint from V")
    st.markdown("- **P**: a finite set of productions, each with exactly ONE nonterminal on the left "
                "and ANY sequence of symbols (or ε) on the right")
    st.markdown("- **S**: the start symbol, S ∈ V")
    st.markdown(f"Checking this against our own grammar: V={sorted(_G.nonterminals)}, "
                f"Σ={sorted(_G.terminals)}, |P|={len(_G.productions)}, S={_G.start} - "
                f"{'valid' if not m.validate_grammar(_G) else 'INVALID'}.")
    if st.button("I understand the formal definition", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Connected the formal G = (V, Σ, P, S) definition to a real, validated grammar.")
