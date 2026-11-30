"""Mission 4.4 "FOLLOW the Breadcrumbs": what can legally appear immediately
after a nonterminal. Also hosts the "FOLLOW Explorer" Sandbox tool (mode
"follow_explorer") and the signature FOLLOW Breadcrumb Map (4.4.8/4.4.9).

Modes via config["mode"]:
    "vanishing_expression_tail" - 4.4.1
    "discovering_context"       - 4.4.2
    "introduce_follow"          - 4.4.3
    "first_of_following"        - 4.4.4
    "follow_propagation"        - 4.4.5
    "start_symbol_eof"          - 4.4.6
    "first_vs_follow"           - 4.4.7
    "breadcrumb_map"            - 4.4.8
    "forgelang_follow_observatory" - 4.4.9
    "missing_eof_incident"      - 4.4.10
    "follow_challenge"          - 4.4.11
    "follow_explorer"           - Sandbox
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction.cc_arc3_grammar_model import Grammar, Production
from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc4_first_nullable_model as fn

_NAMESPACE = "cc_arc4_follow_breadcrumbs"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "vanishing_expression_tail": _render_vanishing_expression_tail,
        "discovering_context": _render_discovering_context,
        "introduce_follow": _render_introduce_follow,
        "first_of_following": _render_first_of_following,
        "follow_propagation": _render_follow_propagation,
        "start_symbol_eof": _render_start_symbol_eof,
        "first_vs_follow": _render_first_vs_follow,
        "breadcrumb_map": _render_breadcrumb_map,
        "forgelang_follow_observatory": _render_forgelang_follow_observatory,
        "missing_eof_incident": _render_missing_eof_incident,
        "follow_challenge": _render_follow_challenge,
        "follow_explorer": _render_follow_explorer_sandbox,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc4_follow_breadcrumbs mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 4.4.1: The Vanishing Expression Tail -------------------------------------


def _render_vanishing_expression_tail(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 👻 The Vanishing Expression Tail")
    st.code("expression_tail → ε", language=None)
    st.markdown("**Lookahead:** `RPAREN`")
    st.caption("Why might the EMPTY production be exactly the right choice here? (No formal answer yet - just sit with the question.)")
    if st.button("I'm ready to find out why", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Re-opened the RPAREN/ε question this mission will resolve.")


# --- 4.4.2: Discovering the Context -------------------------------------------


def _render_discovering_context(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔦 Discovering the Context")
    p = _G.productions_for("printStatement")[0]
    st.code(f"printStatement → {p.rhs_display()}", language=None)
    idx = p.rhs.index("expression")
    picked = st.selectbox("What can appear IMMEDIATELY after `expression` here?", sorted(_G.terminals), key=f"{instance_id}_pick")
    if picked:
        correct = p.rhs[idx + 1]
        if picked == correct:
            st.success(f"Correct - {correct} sits right after expression in this production.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Look at the production again - what token literally comes right after `expression`?")
    if is_complete(instance_id):
        st.caption("✓ Identified the token that immediately follows a real occurrence of expression.")


# --- 4.4.3: Introduce FOLLOW --------------------------------------------------


def _render_introduce_follow(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📖 Introduce FOLLOW")
    st.info("**FOLLOW(A)** = the set of tokens that can legally appear immediately after A, in SOME valid sentential context. "
            "Unlike FIRST, FOLLOW is not a property of A alone - it depends on everywhere A is USED.")
    if st.button("I understand FOLLOW is contextual", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ FOLLOW defined: what can legally come after, in context.")


# --- 4.4.4: FIRST of the Following Region -------------------------------------


def _render_first_of_following(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➡️ FIRST of the Following Region")
    AG = Grammar(terminals=frozenset({"c", "d"}), nonterminals=frozenset({"A", "B", "C"}),
                 productions=(Production("A", ("B", "C")), Production("C", ("c",)), Production("C", ("d",)), Production("C", ())),
                 start_symbol="A")
    nullable, first, _, _, _ = sx.full_pipeline(AG)
    seq = fn.first_of_sequence(("C",), AG, first.first_sets, nullable)
    st.code("A → B C\nC → c | d | ε", language=None)
    st.markdown(f"**Step 1:** FIRST(C) = {{ {', '.join(sorted(seq.first))} }}")
    st.markdown(f"**Step 2:** Add FIRST(C) - {{ε}} = {{ {', '.join(sorted(seq.first - {'ε'}))} }} to FOLLOW(B).")
    st.markdown("**Step 3:** C is nullable, so FOLLOW(A) must ALSO propagate into FOLLOW(B) (more on this next).")
    if st.button("I see FIRST of the following region contributes to FOLLOW", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Traced FIRST(following region) as the primary source of FOLLOW contributions.")


# --- 4.4.5: FOLLOW Propagation ------------------------------------------------


def _render_follow_propagation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔀 FOLLOW Propagation")
    st.code("A → B C   (C is nullable)", language=None)
    st.markdown("If C can vanish, then whatever legally follows A can end up sitting right after B too. So **FOLLOW(A) flows into FOLLOW(B)**.")
    picked = st.radio("If C were NOT nullable, would FOLLOW(A) still need to flow into FOLLOW(B)?",
                       ["Yes, always", "No - only nullable C forces that propagation"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success("Correct - propagation from FOLLOW(A) into FOLLOW(B) only happens because C can disappear.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("If C could never vanish, C's own FIRST would always separate B from whatever follows A.")
    if is_complete(instance_id):
        st.caption("✓ FOLLOW propagation from LHS to a trailing nullable occurrence, understood.")


# --- 4.4.6: Start Symbol and EOF ----------------------------------------------


def _render_start_symbol_eof(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏁 Start Symbol and EOF")
    st.info(f"FOLLOW({_G.start_symbol}) always contains **EOF** - the entire program can be followed by 'nothing more is coming'.")
    st.warning("EOF is a PARSER-LEVEL sentinel, not a real ForgeLang source token - it will never come out of the lexer.")
    picked = st.radio("Is EOF a real ForgeLang token the lexer can produce?", ["Yes", "No"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked == "No":
            st.success(f"Correct. FOLLOW(program) = {{ {', '.join(sorted(sx.FOLLOW.follow_sets['program']))} }} - EOF only, and it's a sentinel we add for the prediction machinery.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("EOF never comes from the real lexer - Arc 2's token categories don't include it.")
    if is_complete(instance_id):
        st.caption("✓ EOF understood as a parser-level sentinel, not a real source token.")


# --- 4.4.7: FIRST vs FOLLOW ---------------------------------------------------


def _render_first_vs_follow(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ FIRST vs FOLLOW")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**FIRST(expression)**")
        st.caption("'What can BEGIN expression?'")
        st.success(f"{{ {', '.join(sorted(sx.FIRST.first_sets['expression']))} }}")
    with col2:
        st.markdown("**FOLLOW(expression)**")
        st.caption("'What can appear immediately AFTER expression?'")
        st.success(f"{{ {', '.join(sorted(sx.FOLLOW.follow_sets['expression']))} }}")
    st.markdown("Notice these sets don't even overlap here - they answer completely different questions.")
    if st.button("I see FIRST and FOLLOW answer different questions", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Directly contrasted FIRST and FOLLOW for the same real nonterminal.")


# --- 4.4.8/4.4.9: FOLLOW Breadcrumb Map + ForgeLang FOLLOW Observatory --------


def _render_breadcrumb(nonterminal: str, token: str | None = None) -> None:
    provenance = sx.FOLLOW.occurrences.get(nonterminal, ())
    if not provenance:
        st.caption("(no recorded occurrences)")
        return
    for c in provenance:
        if token is not None and token not in c.contributed_tokens and not (
            c.kind == "start_symbol_eof" and token == gm.EOF
        ) and not (c.propagates_lhs_follow and token in sx.FOLLOW.follow_sets.get(c.production.lhs, frozenset())):
            continue
        if c.kind == "start_symbol_eof":
            st.markdown(f"- **Start symbol rule:** {nonterminal} is the start symbol, so EOF ∈ FOLLOW({nonterminal}) directly.")
            continue
        st.markdown(f"- **Production:** `{c.production.lhs} → {c.production.rhs_display()}`")
        st.markdown(f"  **Occurrence position:** {c.position} (the `{nonterminal}` right there)")
        st.markdown(f"  **Following region:** `{' '.join(c.following_region) or '(nothing - end of production)'}`")
        st.markdown(f"  **FIRST(following region):** {{ {', '.join(sorted(c.first_of_following))} }}")
        if c.contributed_tokens:
            st.markdown(f"  → contributes directly: {{ {', '.join(sorted(c.contributed_tokens))} }}")
        if c.propagates_lhs_follow:
            st.markdown(f"  → following region is nullable/empty, so FOLLOW({c.production.lhs}) also propagates in: "
                        f"{{ {', '.join(sorted(sx.FOLLOW.follow_sets.get(c.production.lhs, frozenset())))} }}")


def _render_breadcrumb_map(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🍞 FOLLOW Breadcrumb Map")
    st.caption("Every contribution to a FOLLOW set has a real source. Inspect one:")
    nt = st.selectbox("Nonterminal", ["expression"], key=f"{instance_id}_nt")
    st.success(f"FOLLOW({nt}) = {{ {', '.join(sorted(sx.FOLLOW.follow_sets[nt]))} }}")
    _render_breadcrumb(nt)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Traced FOLLOW(expression) all the way back to its real production sources.")


def _render_forgelang_follow_observatory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔭 ForgeLang FOLLOW Observatory")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    st.success(f"FOLLOW({nt}) = {{ {', '.join(sorted(sx.FOLLOW.follow_sets[nt])) or '(empty)'} }}")
    token = st.selectbox("Click a token to see WHY it's there", sorted(sx.FOLLOW.follow_sets[nt]) or ["(none)"], key=f"{instance_id}_tok")
    if token and token != "(none)":
        st.markdown(f"**Provenance for {token} ∈ FOLLOW({nt}):**")
        _render_breadcrumb(nt, token)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected real FOLLOW sets, with per-token provenance, for ForgeLang's actual grammar.")


def _render_follow_explorer_sandbox(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔭 FOLLOW Explorer")
    st.caption("Select a nonterminal, then a token in its FOLLOW set, to see exactly why that token belongs there.")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    st.success(f"FOLLOW({nt}) = {{ {', '.join(sorted(sx.FOLLOW.follow_sets[nt])) or '(empty)'} }}")
    options = sorted(sx.FOLLOW.follow_sets[nt]) or ["(none)"]
    token = st.selectbox("Inspect provenance for", options, key=f"{instance_id}_tok")
    if token and token != "(none)":
        _render_breadcrumb(nt, token)


# --- 4.4.10: Missing EOF Incident ---------------------------------------------


def _render_missing_eof_incident(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚨 Missing EOF Incident")
    st.error(f"Submitted (incorrect): FOLLOW({_G.start_symbol}) = {{ }}")
    picked = st.text_input("What is missing, and why?", key=f"{instance_id}_reason")
    if picked.strip():
        has_eof_word = "eof" in picked.lower()
        has_reason = any(w in picked.lower() for w in ["start", "end", "program", "input"])
        if has_eof_word and has_reason:
            st.success(f"Correct - FOLLOW({_G.start_symbol}) must contain EOF, because {_G.start_symbol} is the start symbol and the whole program can legally be followed by 'nothing more'.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.info("Mention EOF explicitly, and explain WHY the start symbol's FOLLOW set always contains it.")
    if is_complete(instance_id):
        st.caption("✓ Repaired a FOLLOW set missing its mandatory EOF entry, with real justification.")


# --- 4.4.11: FOLLOW Construction Challenge ------------------------------------

_FOLLOW_CHALLENGE_GRAMMAR = Grammar(
    terminals=frozenset({"m", "n", "p"}),
    nonterminals=frozenset({"S", "X", "Y"}),
    productions=(
        Production("S", ("X", "m")),
        Production("X", ("Y", "n")),
        Production("X", ()),
        Production("Y", ("p",)),
    ),
    start_symbol="S",
)


def _render_follow_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏆 FOLLOW Construction Challenge")
    st.caption("A fresh grammar you haven't seen before:")
    st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in _FOLLOW_CHALLENGE_GRAMMAR.productions), language=None)
    _, _, follow, _, _ = sx.full_pipeline(_FOLLOW_CHALLENGE_GRAMMAR)
    target = st.selectbox("Compute FOLLOW for:", ["Y", "X"], key=f"{instance_id}_target")
    picked = st.multiselect(f"FOLLOW({target}) =", sorted(_FOLLOW_CHALLENGE_GRAMMAR.terminals | {gm.EOF}), key=f"{instance_id}_picked_{target}")
    if picked:
        if set(picked) == set(follow.follow_sets[target]):
            st.success("Correct.")
            done = st.session_state.setdefault(f"{instance_id}_done", set())
            done.add(target)
            if {"X", "Y"} <= done:
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Not quite. Expected: {{ {', '.join(sorted(follow.follow_sets[target]))} }}")
    if is_complete(instance_id):
        st.caption("✓ Correctly computed FOLLOW for an unfamiliar grammar, validated against the real derivation chain.")
