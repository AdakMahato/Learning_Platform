"""Mission 5.4 "Expand, Match, and Vanish": mastering the parser action
vocabulary (EXPAND/MATCH/EPSILON/ACCEPT) through real stack mutations,
real cursor movement, and a real accept gate.

Modes via config["mode"]:
    "meet_vocabulary"    - 5.4.1
    "expand_nonterminal" - 5.4.2
    "watch_stack_mutate" - 5.4.3
    "match_terminal"     - 5.4.4
    "watch_cursor_move"  - 5.4.5
    "epsilon_appears"    - 5.4.6
    "why_token_stayed"   - 5.4.7
    "chain_three"        - 5.4.8
    "parse_declaration"  - 5.4.9
    "parse_expression"   - 5.4.10
    "accept_gate"        - 5.4.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction.cc_arc4_grammar_model import EOF
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc5_parser_visuals as viz
from components.compiler_construction import cc_arc5_runtime as rt

_NAMESPACE = "cc_arc5_action_vocabulary"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "meet_vocabulary": _render_meet_vocabulary,
        "expand_nonterminal": _render_expand_nonterminal,
        "watch_stack_mutate": _render_watch_stack_mutate,
        "match_terminal": _render_match_terminal,
        "watch_cursor_move": _render_watch_cursor_move,
        "epsilon_appears": _render_epsilon_appears,
        "why_token_stayed": _render_why_token_stayed,
        "chain_three": _render_chain_three,
        "parse_declaration": _render_parse_declaration,
        "parse_expression": _render_parse_expression,
        "accept_gate": _render_accept_gate,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc5_action_vocabulary mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 5.4.1: Meet the Action Vocabulary -------------------------------------------


def _render_meet_vocabulary(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📗 Meet the Action Vocabulary")
    st.markdown("- **EXPAND** — a nonterminal is replaced by a production's RHS (table-authorized).")
    st.markdown("- **MATCH** — a terminal on top equals the lookahead; both are consumed.")
    st.markdown("- **EPSILON** — a nonterminal's ε-production removes it; input is untouched.")
    st.markdown("- **ACCEPT** — stack top and lookahead are both EOF.")
    matches = {"EXPAND": "authorized by a table lookup", "MATCH": "consumes one input token", "EPSILON": "input unchanged", "ACCEPT": "stack top and lookahead both EOF"}
    all_correct = True
    for action, correct in matches.items():
        pick = st.selectbox(f"{action}:", list(matches.values()), key=f"{instance_id}_{action}")
        if pick != correct:
            all_correct = False
    if st.button("Check matches", key=f"{instance_id}_check"):
        if all_correct:
            st.success("Correct on all four.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("At least one match is wrong.")
    if is_complete(instance_id):
        st.caption("✓ Matched every action to its real meaning.")


# --- 5.4.2: Expand a Nonterminal --------------------------------------------------


def _render_expand_nonterminal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔷 Expand a Nonterminal")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = trace.steps[0]
    viz.render_action_footer(step)
    viz.render_table_lens(sx.TABLE, step.top_symbol, step.lookahead_before)
    if st.button("I watched a real table-authorized expansion", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched a real EXPAND, authorized by the actual table.")


# --- 5.4.3: Watch the Stack Mutate ------------------------------------------------


def _render_watch_stack_mutate(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔄 Watch the Stack Mutate")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = next(s for s in trace.steps if s.action == pmod.ACTION_EXPAND and s.top_symbol == "declaration")
    viz.render_stack_mutation(step)
    if st.button("I traced the before/after stack mutation", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Traced a complete real stack mutation from a single EXPAND.")


# --- 5.4.4: Match a Terminal -------------------------------------------------------


def _render_match_terminal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ Match a Terminal")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = next(s for s in trace.steps if s.action == pmod.ACTION_MATCH)
    viz.render_action_footer(step)
    viz.render_stack_mutation(step)
    if st.button("I watched a real terminal match", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched a real MATCH consume exactly one terminal.")


# --- 5.4.5: Watch the Cursor Move --------------------------------------------------


def _render_watch_cursor_move(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏃 Watch the Cursor Move")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = next(s for s in trace.steps if s.action == pmod.ACTION_MATCH)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("_Before_")
        viz.render_token_runway(terms, step.input_index_before, tokens)
    with col2:
        st.markdown("_After_")
        viz.render_token_runway(terms, step.input_index_after, tokens)
    if st.button("I watched the lookahead marker actually move", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched the input cursor advance by exactly one token on a real MATCH.")


# --- 5.4.6: Epsilon Appears --------------------------------------------------------


def _render_epsilon_appears(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌀 Epsilon Appears")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = next(s for s in trace.steps if s.action == pmod.ACTION_EPSILON)
    viz.render_action_footer(step)
    viz.epsilon_marker()
    viz.render_stack_mutation(step)
    if st.button("I watched a real epsilon event", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched a real ε-production remove a symbol without touching input.")


# --- 5.4.7: Why the Token Stayed Still ---------------------------------------------


def _render_why_token_stayed(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ❔ Why the Token Stayed Still")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = next(s for s in trace.steps if s.action == pmod.ACTION_EPSILON)
    st.markdown(f"input_index before: {step.input_index_before}, after: {step.input_index_after}")
    picked = st.text_area("In your own words: why didn't the input cursor move during this EPSILON step?", key=f"{instance_id}_explain")
    if len(picked.strip()) >= 15:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Recorded.")
    if is_complete(instance_id):
        st.caption("✓ Explained why ε-productions never advance the input cursor.")


# --- 5.4.8: Chain Three Actions -----------------------------------------------------


def _render_chain_three(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⛓️ Chain Three Actions")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    chain = trace.steps[4:7]
    order_guess = st.multiselect("Select these three actions IN THE ORDER they really occur:",
                                  [f"{s.action} {s.top_symbol}" for s in chain], key=f"{instance_id}_guess")
    real_order = [f"{s.action} {s.top_symbol}" for s in chain]
    if len(order_guess) == 3:
        if order_guess == real_order:
            st.success(f"Correct order: {real_order}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real order: {real_order}")
    if is_complete(instance_id):
        st.caption("✓ Correctly sequenced three real, consecutive parser actions.")


# --- 5.4.9: Parse One Declaration ---------------------------------------------------


def _render_parse_declaration(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📜 Parse One Declaration: `int x = 3;`")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    pos_key = f"{instance_id}_pos"
    pos = st.session_state.get(pos_key, 0)
    step = trace.steps[pos]
    viz.render_action_footer(step)
    col1, col2 = st.columns(2)
    with col1:
        viz.render_stack(step.stack_after)
    with col2:
        viz.render_token_runway(terms, step.input_index_after, tokens)
    if st.button("Next", key=f"{instance_id}_step_next", disabled=pos >= len(trace.steps) - 1):
        st.session_state[pos_key] = pos + 1
        st.rerun()
    if step.action == pmod.ACTION_ACCEPT:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Operated a complete real parse of a declaration, action by action.")


# --- 5.4.10: Parse an Expression ----------------------------------------------------


def _render_parse_expression(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➗ Parse an Expression: `int x = 3 + 4 * 2;`")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3 + 4 * 2;")
    pos_key = f"{instance_id}_pos"
    pos = st.session_state.get(pos_key, 0)
    step = trace.steps[pos]
    viz.render_action_footer(step)
    col1, col2 = st.columns(2)
    with col1:
        viz.render_stack(step.stack_after)
    with col2:
        viz.render_token_runway(terms, step.input_index_after, tokens)
    if st.button("Next", key=f"{instance_id}_step_next", disabled=pos >= len(trace.steps) - 1):
        st.session_state[pos_key] = pos + 1
        st.rerun()
    if step.action == pmod.ACTION_ACCEPT:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Operated a complete real parse through operator precedence structure.")


# --- 5.4.11: The Accept Gate ---------------------------------------------------------


def _render_accept_gate(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚪 The Accept Gate")
    trace, tokens, terms = rt.cached_run(instance_id, "print(2);")
    near_end = trace.steps[-2]
    st.markdown(f"Step before ACCEPT: stack `{' '.join(near_end.stack_after)}`, input index {near_end.input_index_after}/{len(terms)}")
    picked = st.radio("Is the parser allowed to ACCEPT right now?",
                       ["Yes - the last token was consumed", "No - stack top must ALSO be EOF, not just the last token consumed"],
                       key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success(f"Correct - stack top is `{near_end.stack_after[-1]}` here, and only becomes EOF after the final ε-reduction of statement_list.")
            from components.compiler_construction import cc_forge_state as forge
            forge.record_incident(
                "028", "Premature Acceptance",
                initial_assumption="The parser can accept as soon as the last real source token has been consumed.",
                observed_evidence=f"After the last token, stack top was still `{near_end.stack_after[-1]}`, not EOF - the stack was not yet reduced down to EOF.",
                diagnosis="Acceptance requires BOTH stack top AND lookahead to be EOF - a stack that isn't fully reduced means real syntactic obligations are still pending.",
                learning_takeaway="Never accept merely because input is exhausted - always check the stack has also reduced down to EOF.",
            )
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Stack top is still `{near_end.stack_after[-1]}`, not EOF - acceptance needs BOTH to be EOF.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed acceptance requires BOTH stack top and lookahead to be EOF - never just 'input exhausted'.")
