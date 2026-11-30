"""Mission 5.1 "The Waiting Machine": moving from "we have an LL(1) table"
to "someone must execute its decisions" - parser configuration, stack,
lookahead, and the C_i -> C_(i+1) formalism, using the REAL Arc 5 engine
throughout (never a decorative diagram standing in for parser state).

Modes via config["mode"]:
    "frozen_table"          - 5.1.1
    "meet_operator"         - 5.1.2
    "unfinished_work"       - 5.1.3
    "find_lookahead"        - 5.1.4
    "build_configuration"   - 5.1.5
    "freeze_machine"        - 5.1.6
    "predict_next_action"   - 5.1.7
    "execute_one_move"      - 5.1.8
    "why_no_move"           - 5.1.9
    "mini_parser"           - 5.1.10
    "formalize_machine"     - 5.1.11
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc4_grammar_model as gm4
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc5_parser_visuals as viz
from components.compiler_construction import cc_arc5_runtime as rt

_NAMESPACE = "cc_arc5_waiting_machine"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "frozen_table": _render_frozen_table,
        "meet_operator": _render_meet_operator,
        "unfinished_work": _render_unfinished_work,
        "find_lookahead": _render_find_lookahead,
        "build_configuration": _render_build_configuration,
        "freeze_machine": _render_freeze_machine,
        "predict_next_action": _render_predict_next_action,
        "execute_one_move": _render_execute_one_move,
        "why_no_move": _render_why_no_move,
        "mini_parser": _render_mini_parser,
        "formalize_machine": _render_formalize_machine,
        "control_room_sandbox": _render_control_room_sandbox,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc5_waiting_machine mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 5.1.1: The Frozen Table --------------------------------------------------


def _render_frozen_table(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧊 The Frozen Table")
    st.caption("ForgeLang's real LL(1) predictive table (Arc 4) sits beside a real token stream. Nothing moves by itself.")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    st.markdown("**Token stream:** " + " ".join(terms) + " EOF")
    st.markdown(f"**M[declaration, INT]** = {sx.TABLE.cell('declaration', 'INT').productions[0].rhs_display()}")
    picked = st.radio(
        "Does the table, by itself, consume any of these tokens?",
        ["Yes, looking up a cell advances the input", "No - the table only answers 'which production', something else must consume tokens"],
        key=f"{instance_id}_pick", index=None,
    )
    if picked:
        if picked.startswith("No"):
            st.success("Correct. A table is a lookup structure - it has no notion of 'current position' or 'next token' on its own.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Look again: M[declaration, INT] is just a fact about the grammar. Consulting it doesn't move a cursor anywhere.")
    if is_complete(instance_id):
        st.caption("✓ Recognized that a prediction table alone cannot execute anything.")


# --- 5.1.2: Meet the Parser Operator ------------------------------------------


def _render_meet_operator(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎛️ Meet the Parser Operator")
    st.caption("This is the Parser Control Room. Every pane reflects the SAME real parser state.")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = trace.steps[3]  # the declaration EXPAND step - a meaningfully non-trivial snapshot
    col1, col2, col3 = st.columns(3)
    with col1:
        viz.render_stack(step.stack_before)
    with col2:
        viz.render_token_runway(terms, step.input_index_before, tokens)
    with col3:
        viz.render_table_lens(sx.TABLE, step.top_symbol, step.lookahead_before)
    viz.render_action_footer(step)
    if st.button("I toured every pane of the control room", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explored the Parser Control Room's synchronized panes.")


# --- 5.1.3: Where Is the Unfinished Work? -------------------------------------


def _render_unfinished_work(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📋 Where Is the Unfinished Work?")
    st.caption("The stack represents PENDING syntactic obligations - work not yet done.")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3 + 4 * 2;")
    early = trace.steps[1].stack_before
    late = trace.steps[-3].stack_before
    st.markdown(f"**Stack A** (early): `{' '.join(early)}`")
    st.markdown(f"**Stack B** (late): `{' '.join(late)}`")
    picked = st.radio("Which stack represents MORE unfinished work?", ["Stack A", "Stack B", "They are equal"], key=f"{instance_id}_pick", index=None)
    if picked:
        correct = "Stack A" if len(early) > len(late) else ("Stack B" if len(late) > len(early) else "They are equal")
        if picked == correct:
            st.success(f"Correct - {correct} has {max(len(early), len(late))} pending symbols vs {min(len(early), len(late))}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Count the symbols: Stack A has {len(early)}, Stack B has {len(late)}.")
    if is_complete(instance_id):
        st.caption("✓ Read stack depth as a genuine measure of unfinished syntactic work.")


# --- 5.1.4: Find the Lookahead -------------------------------------------------


def _render_find_lookahead(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 👀 Find the Lookahead")
    st.caption("Move the input cursor. Watch: the STACK never changes just because you inspect a different lookahead.")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3 + 4 * 2;")
    idx = st.slider("Input cursor position", 0, len(terms), 0, key=f"{instance_id}_cursor")
    fixed_stack = trace.steps[0].stack_before
    col1, col2 = st.columns(2)
    with col1:
        viz.render_stack(fixed_stack, caption="STACK (held fixed for this exercise)")
    with col2:
        viz.render_token_runway(terms, idx, tokens)
    if st.button("I moved the cursor and confirmed the stack never changed", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed lookahead position and stack contents are independent axes of parser state.")


# --- 5.1.5: Build a Configuration ---------------------------------------------


def _render_build_configuration(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Build a Configuration")
    st.caption("Scenario: the parser has matched `INT IDENTIFIER ASSIGN`, and is about to work on the expression `3 + 4`.")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3 + 4;")
    real_step = next(s for s in trace.steps if s.action == pmod.ACTION_EXPAND and s.top_symbol == "expression")
    options = list(real_step.stack_before) + ["expression_tail", "factor", "term"]
    picked = st.multiselect(
        "Select the stack contents (bottom to top, in order) at this exact moment:",
        options, key=f"{instance_id}_stack_guess",
    )
    if picked:
        real_bottom_to_top = list(real_step.stack_before)
        if picked == real_bottom_to_top:
            st.success(f"Correct - the real stack at this step is exactly {real_bottom_to_top}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Not quite. Real stack (bottom to top): {real_bottom_to_top}. Your answer: {picked}.")
    if is_complete(instance_id):
        st.caption("✓ Constructed a real parser configuration matching the actual engine state.")


# --- 5.1.6: Freeze the Machine -------------------------------------------------


def _render_freeze_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⏸️ Freeze the Machine")
    st.caption("Parsing is a SEQUENCE of configurations, C_0, C_1, C_2, .... Here is exactly one, frozen.")
    trace, tokens, terms = rt.cached_run(instance_id, "print(x);")
    step = trace.steps[4]
    viz.render_action_footer(step)
    viz.render_stack(step.stack_after)
    st.markdown(f"Input index after this step: **{step.input_index_after}** / {len(terms)}")
    if st.button("I inspected this single frozen configuration", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Recognized a parser configuration as one frozen instant in a longer sequence.")


# --- 5.1.7: Predict the Next Action --------------------------------------------


def _render_predict_next_action(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Predict the Next Action")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = trace.steps[7]  # expression -> term expression_tail, a genuine EXPAND
    st.markdown(f"Stack top: `{step.top_symbol}`  |  Lookahead: `{step.lookahead_before}`")
    picked = st.radio("What action will the parser take next?", ["EXPAND", "MATCH", "EPSILON", "ACCEPT"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked == step.action:
            st.success(f"Correct - the real action here is {step.action}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"The real action is {step.action}. `{step.top_symbol}` is a "
                     + ("terminal - only MATCH/ERROR apply." if _G.is_terminal(step.top_symbol) else "nonterminal - a table lookup decides EXPAND/EPSILON/ERROR."))
    if is_complete(instance_id):
        st.caption("✓ Correctly predicted the parser's next real action from stack top + lookahead.")


# --- 5.1.8: Execute One Move ---------------------------------------------------


def _render_execute_one_move(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ▶️ Execute One Move")
    trace, tokens, terms = rt.cached_run(instance_id, "print(2);")
    pos_key = f"{instance_id}_pos"
    pos = st.session_state.get(pos_key, 0)
    step = trace.steps[pos]
    st.markdown("**Before:**")
    viz.render_stack(step.stack_before)
    if st.button("Execute this determined step", key=f"{instance_id}_exec"):
        st.session_state[pos_key] = min(pos + 1, len(trace.steps) - 1)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()
    if is_complete(instance_id):
        st.markdown("**After:**")
        viz.render_stack(step.stack_after)
        st.caption(f"✓ Executed a real, already-determined parser step ({step.action}).")


# --- 5.1.9: Why Didn't the Token Move? -----------------------------------------


def _render_why_no_move(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ❓ Why Didn't the Token Move?")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    expand_step = next(s for s in trace.steps if s.action == pmod.ACTION_EXPAND)
    match_step = next(s for s in trace.steps if s.action == pmod.ACTION_MATCH)
    st.markdown(f"**EXPAND step:** input_index {expand_step.input_index_before} → {expand_step.input_index_after}")
    st.markdown(f"**MATCH step:** input_index {match_step.input_index_before} → {match_step.input_index_after}")
    picked = st.radio("Which action actually advances the input cursor?", ["EXPAND", "MATCH", "Both", "Neither"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked == "MATCH":
            st.success("Correct - only a successful MATCH consumes a token. EXPAND only rewrites the stack.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Compare the numbers above: EXPAND's input_index stayed at {expand_step.input_index_before}; MATCH's moved from {match_step.input_index_before} to {match_step.input_index_after}.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished stack rewriting (EXPAND) from input consumption (MATCH) using real step data.")


# --- 5.1.10: Mini Parser: print(2); --------------------------------------------


def _render_mini_parser(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🖨️ Mini Parser: `print(2);`")
    trace, tokens, terms = rt.cached_run(instance_id, "print(2);")
    pos_key = f"{instance_id}_pos"
    pos = st.session_state.get(pos_key, 0)
    step = trace.steps[pos]
    col1, col2 = st.columns(2)
    with col1:
        viz.render_stack(step.stack_before)
    with col2:
        viz.render_token_runway(terms, step.input_index_before, tokens)
    viz.render_action_footer(step)
    if st.button("Next step", key=f"{instance_id}_next_step", disabled=(pos >= len(trace.steps) - 1)):
        st.session_state[pos_key] = pos + 1
        st.rerun()
    if step.action == pmod.ACTION_ACCEPT:
        st.success("ACCEPTED - the whole program is recognized.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Operated a complete, bounded, real parser run to acceptance.")


# --- 5.1.11: Formalize the Machine ---------------------------------------------


def _render_formalize_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📐 Formalize the Machine")
    st.caption("Every observed transition is C_i → C_(i+1): one configuration to the next, driven by exactly one action.")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = trace.steps[4]
    st.markdown(f"**C_{step.step_index - 1}** = < {' '.join(step.stack_before)} , input position {step.input_index_before} >")
    st.markdown(f"**action:** {step.action}")
    options = list(step.stack_after) + ["expression_tail", "term_tail"]
    picked = st.multiselect("Select C_(i+1)'s stack, IN ORDER, bottom to top:", options, key=f"{instance_id}_guess")
    if picked:
        guess = tuple(picked)
        if guess == step.stack_after:
            st.success(f"Correct - C_{step.step_index} = < {' '.join(step.stack_after)} , input position {step.input_index_after} >")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real C_{step.step_index} stack is {step.stack_after}.")
    if is_complete(instance_id):
        st.caption("✓ Connected observed transitions to the formal C_i → C_(i+1) notation.")


# --- Sandbox 1: Parser Control Room ---------------------------------------------


_SANDBOX_PROGRAMS = [
    "print(2);", "int x = 3;", "int x = 3 + 4 * 2;", "print(x + 4);",
    "int x = 3; x = x + 4; print(x);", "print((x + 2) * 3);",
]


def _render_control_room_sandbox(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎛️ Parser Control Room")
    st.caption("Pick any real ForgeLang program and step the actual parser through it. Every pane reflects real, synchronized state.")
    src = st.selectbox("ForgeLang program", _SANDBOX_PROGRAMS, key=f"{instance_id}_src")
    trace, tokens, terms = rt.cached_run(instance_id, src)
    pos_key = f"{instance_id}_pos_{src}"
    pos = st.session_state.get(pos_key, 0)
    pos = max(0, min(pos, len(trace.steps) - 1))
    # Signature visualization #2 (Configuration Timeline): a clickable
    # checkpoint selector with STABLE, integer-derived option labels (never
    # a regenerated ID) - selecting a checkpoint jumps `pos` directly.
    timeline_pos = viz.render_configuration_timeline(trace, pos, key_prefix=f"{instance_id}_{src}")
    if timeline_pos != pos:
        pos = timeline_pos
        st.session_state[pos_key] = pos
    step = trace.steps[pos]
    col1, col2, col3 = st.columns(3)
    with col1:
        viz.render_stack(step.stack_before)
    with col2:
        viz.render_token_runway(terms, step.input_index_before, tokens)
    with col3:
        if _G.is_nonterminal(step.top_symbol):
            viz.render_table_lens(sx.TABLE, step.top_symbol, step.lookahead_before)
        else:
            st.caption("(terminal top - no table lookup)")
    viz.render_action_footer(step)
    viz.render_invariant_monitor(step)
    c1, c2, c3, c4 = st.columns(4)
    if c1.button("⏮ First", key=f"{instance_id}_first"):
        st.session_state[pos_key] = 0
        st.rerun()
    if c2.button("◀ Prev", key=f"{instance_id}_prev", disabled=pos <= 0):
        st.session_state[pos_key] = pos - 1
        st.rerun()
    if c3.button("Next ▶", key=f"{instance_id}_next_step", disabled=pos >= len(trace.steps) - 1):
        st.session_state[pos_key] = pos + 1
        st.rerun()
    if c4.button("Last ⏭", key=f"{instance_id}_last"):
        st.session_state[pos_key] = len(trace.steps) - 1
        st.rerun()
    from components.compiler_construction import cc_arc5_runtime as _rt
    tree_result = _rt.cached_tree(instance_id, src)
    viz.render_tree_pane(tree_result.root if pos == len(trace.steps) - 1 and trace.accepted else None)
