"""Mission 5.2 "Read the Stack": deep stack mechanics - anatomy, the three
kinds of top symbols (terminal / nonterminal / EOF sentinel), reverse-push
order, empty productions, and Stack Surgery (validated against the real
engine, never a "Correct!" banner on a button click).

Modes via config["mode"]:
    "stack_anatomy"      - 5.2.1
    "read_the_top"       - 5.2.2
    "three_kinds"        - 5.2.3
    "terminal_at_top"    - 5.2.4
    "nonterminal_at_top" - 5.2.5
    "reverse_push_puzzle"- 5.2.6
    "empty_production"   - 5.2.7
    "watch_stack_depth"  - 5.2.8
    "stack_surgery"      - 5.2.9
    "catch_wrong_stack"  - 5.2.10
    "stack_invariant"    - 5.2.11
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

_NAMESPACE = "cc_arc5_stack_reading"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "stack_anatomy": _render_stack_anatomy,
        "read_the_top": _render_read_the_top,
        "three_kinds": _render_three_kinds,
        "terminal_at_top": _render_terminal_at_top,
        "nonterminal_at_top": _render_nonterminal_at_top,
        "reverse_push_puzzle": _render_reverse_push_puzzle,
        "empty_production": _render_empty_production,
        "watch_stack_depth": _render_watch_stack_depth,
        "stack_surgery": _render_stack_surgery,
        "catch_wrong_stack": _render_catch_wrong_stack,
        "stack_invariant": _render_stack_invariant,
        "stack_surgery_sandbox": _render_stack_surgery_sandbox,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc5_stack_reading mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 5.2.1: Stack Anatomy ------------------------------------------------------


def _render_stack_anatomy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🩻 Stack Anatomy")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = trace.steps[5]
    viz.render_stack(step.stack_before)
    picked = st.multiselect("Which of these are currently ON the stack?",
                             ["EOF", "statement_list", "expression", "IDENTIFIER", "ASSIGN", "SEMICOLON"],
                             key=f"{instance_id}_guess")
    if picked:
        real = set(step.stack_before)
        if set(picked) == (real & set(["EOF", "statement_list", "expression", "IDENTIFIER", "ASSIGN", "SEMICOLON"])):
            st.success(f"Correct - the real stack is {step.stack_before}.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real stack: {step.stack_before}.")
    if is_complete(instance_id):
        st.caption("✓ Correctly read the composition of a real parser stack.")


# --- 5.2.2: Read the Top --------------------------------------------------------


def _render_read_the_top(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔝 Read the Top")
    trace, tokens, terms = rt.cached_run(instance_id, "print(2);")
    step = trace.steps[2]
    st.code(" ".join(step.stack_before), language=None)
    guess = st.selectbox("Which symbol is currently on top of this stack?", sorted(set(step.stack_before)), key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if guess == step.stack_before[-1]:
            st.success(f"Correct - `{step.stack_before[-1]}` is the LAST element, the top.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"The top is `{step.stack_before[-1]}` (the rightmost/last symbol).")
    if is_complete(instance_id):
        st.caption("✓ Correctly identified the stack top as the last (rightmost) element.")


# --- 5.2.3: Three Kinds of Top Symbols ------------------------------------------


def _render_three_kinds(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔀 Three Kinds of Top Symbols")
    st.caption("A stack top is always exactly one of: a NONTERMINAL, a TERMINAL, or the EOF sentinel.")
    examples = {"declaration": "nonterminal", "SEMICOLON": "terminal", EOF: "EOF sentinel"}
    all_correct = True
    for sym, correct in examples.items():
        pick = st.selectbox(f"`{sym}` is a:", ["nonterminal", "terminal", "EOF sentinel"], key=f"{instance_id}_{sym}")
        if pick != correct:
            all_correct = False
    if st.button("Check classification", key=f"{instance_id}_check"):
        if all_correct:
            st.success("Correct on all three.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("At least one classification is wrong.")
    if is_complete(instance_id):
        st.caption("✓ Correctly classified all three kinds of stack-top symbols.")


# --- 5.2.4: Terminal at the Top --------------------------------------------------


def _render_terminal_at_top(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔤 Terminal at the Top")
    trace, tokens, terms = rt.cached_run(instance_id, "print(2);")
    step = next(s for s in trace.steps if s.action == pmod.ACTION_MATCH)
    st.markdown(f"Top: `{step.top_symbol}` (a terminal). Lookahead: `{step.lookahead_before}`.")
    picked = st.radio("What determines whether this succeeds?", ["A table lookup M[top, lookahead]", "Whether top equals the lookahead exactly"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("Whether"):
            st.success("Correct - terminal matching NEVER consults the table. It's a direct equality check.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("No table lookup happens for a terminal at the top - only nonterminals consult the table.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed terminal matching needs no table lookup - only equality.")


# --- 5.2.5: Nonterminal at the Top -----------------------------------------------


def _render_nonterminal_at_top(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔺 Nonterminal at the Top")
    trace, tokens, terms = rt.cached_run(instance_id, "print(2);")
    step = trace.steps[0]
    st.markdown(f"Top: `{step.top_symbol}` (a nonterminal). Lookahead: `{step.lookahead_before}`.")
    cell = sx.TABLE.cell(step.top_symbol, step.lookahead_before)
    picked = st.radio("What must happen before the stack can change?", ["A table lookup M[top, lookahead] authorizes a production", "The parser just guesses the most likely production"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("A table"):
            st.success(f"Correct - M[{step.top_symbol}, {step.lookahead_before}] = {cell.productions[0].rhs_display()} authorizes this expansion. No hidden fallback decision exists.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("There is no guessing - every expansion is authorized by an actual table cell.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed every expansion is table-authorized, never guessed.")


# --- 5.2.6: The Reverse-Push Puzzle ---------------------------------------------


def _render_reverse_push_puzzle(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧩 The Reverse-Push Puzzle")
    st.caption("declaration → INT IDENTIFIER ASSIGN expression SEMICOLON. If we push left-to-right, which symbol ends up on top?")
    prod = next(p for p in _G.productions_for("declaration"))
    st.code(f"declaration → {prod.rhs_display()}", language=None)
    picked = st.selectbox("If the engine pushed symbols in the SAME order as the RHS (left to right), the top would be:", list(prod.rhs), key=f"{instance_id}_wrong_pick")
    st.caption(f"...but pushing left-to-right would put `{prod.rhs[-1]}` on top - and that's WRONG, since `{prod.rhs[0]}` must be processed FIRST.")
    correct_pick = st.selectbox("So which symbol must actually end up on top?", list(prod.rhs), key=f"{instance_id}_right_pick")
    if st.button("Check", key=f"{instance_id}_check"):
        if correct_pick == prod.rhs[0]:
            st.success(f"Correct - `{prod.rhs[0]}` must be pushed LAST (reverse RHS order) to end up on top.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"The RHS's FIRST symbol, `{prod.rhs[0]}`, must be processed next, so it must be on top.")
    if is_complete(instance_id):
        st.caption("✓ Solved the reverse-push puzzle: RHS symbols are pushed in reverse order.")


# --- 5.2.7: The Empty Production -------------------------------------------------


def _render_empty_production(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🕳️ The Empty Production")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    step = next(s for s in trace.steps if s.action == pmod.ACTION_EPSILON)
    st.markdown(f"`{step.top_symbol} → ε` fires. Before: `{' '.join(step.stack_before)}`")
    options = list(step.stack_after) + [step.top_symbol]
    picked = st.multiselect("Select the stack AFTER this step, IN ORDER, bottom to top:", options, key=f"{instance_id}_guess")
    if picked:
        if tuple(picked) == step.stack_after:
            st.success(f"Correct - `{step.top_symbol}` is simply removed. Nothing is pushed in its place.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real stack after: {step.stack_after}.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed an ε-production only removes the nonterminal - it pushes nothing.")


# --- 5.2.8: Watch Stack Depth ----------------------------------------------------


def _render_watch_stack_depth(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📈 Watch Stack Depth")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3 + 4 * 2;")
    depths = [len(s.stack_after) for s in trace.steps]
    st.line_chart(depths)
    st.caption(f"Maximum stack depth reached: {max(depths)}")
    if st.button("I watched the stack depth rise and fall across a real run", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Observed real stack-depth dynamics across an entire parse.")


# --- 5.2.9: Stack Surgery (key interaction) --------------------------------------


def _render_stack_surgery(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔧 Stack Surgery")
    st.caption("Given a stack and a determined action, construct the resulting stack yourself.")
    trace, tokens, terms = rt.cached_run(instance_id, "print(x + 4);")
    task_step = next(s for s in trace.steps if s.action == pmod.ACTION_EXPAND and s.top_symbol == "expression_tail")
    st.markdown(f"Before: `{' '.join(task_step.stack_before)}`")
    st.markdown(f"Action: expand `{task_step.top_symbol}` using M[{task_step.top_symbol}, {task_step.lookahead_before}]")
    cell = sx.TABLE.cell(task_step.top_symbol, task_step.lookahead_before)
    st.markdown(f"Selected production: `{cell.productions[0].rhs_display()}`")
    options = list(task_step.stack_after) + ["term_tail"]
    picked = st.multiselect("Build the resulting stack, IN ORDER, bottom to top:", options, key=f"{instance_id}_guess")
    if picked:
        if tuple(picked) == task_step.stack_after:
            st.success(f"Correct surgery! Real result: {task_step.stack_after}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Not quite. Real engine result: {task_step.stack_after}. Remember: push the RHS in REVERSE order.")
    if is_complete(instance_id):
        st.caption("✓ Performed real stack surgery, validated against the actual engine.")


# --- 5.2.10: Catch the Wrong Stack (fault injection) -----------------------------


def _render_catch_wrong_stack(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🐛 Catch the Wrong Stack")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    real_step = next(s for s in trace.steps if s.selected_production is not None and s.selected_production.lhs == "declaration")
    fake_after = tuple(reversed(real_step.stack_after))  # deliberately wrong push order
    st.markdown(f"Before: `{' '.join(real_step.stack_before)}`  |  `declaration → {real_step.selected_production.rhs_display()}`")
    st.markdown(f"**A student claims the stack after is:** `{' '.join(fake_after)}`")
    picked = st.radio("Is this correct?", ["Yes, that's right", "No - the RHS was pushed in the wrong order"], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.startswith("No"):
            st.success(f"Correct - the REAL result pushes the RHS in reverse order: {real_step.stack_after}.")
            from components.compiler_construction import cc_forge_state as forge
            forge.record_incident(
                "026", "The Reversed Push",
                initial_assumption="A production's RHS can be pushed onto the stack in the same left-to-right order it's written.",
                observed_evidence=f"declaration -> {real_step.selected_production.rhs_display()} really produces stack {real_step.stack_after}, not the naive left-to-right push {fake_after}.",
                diagnosis="The stack's top-of-stack convention requires the RHS's FIRST symbol to end up on top, so the RHS must be pushed in REVERSE order.",
                learning_takeaway="Always push a production's RHS in reverse order - the first symbol to be processed must be pushed last.",
            )
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"That claim is wrong. The real engine's result is {real_step.stack_after}, not {fake_after}.")
    if is_complete(instance_id):
        st.caption("✓ Caught a deliberately injected wrong-push-order fault using real engine evidence.")


# --- 5.2.11: Stack Invariant -----------------------------------------------------


def _render_stack_invariant(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛡️ Stack Invariant")
    st.caption("Every transition must be one of: EXPAND, MATCH, EPSILON, ACCEPT, ERROR. No arbitrary mutation exists.")
    trace, tokens, terms = rt.cached_run(instance_id, "int x = 3;")
    all_valid = all(s.action in pmod.PARSER_ACTIONS for s in trace.steps)
    st.markdown(f"Actions observed across this real run: {sorted(set(s.action for s in trace.steps))}")
    if st.button("Verify every action in this real run is a recognized parser action", key=f"{instance_id}_verify"):
        if all_valid:
            st.success("Verified - every single transition in this real trace is one of the five recognized actions.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("Found an unrecognized action - this would be an engine bug.")
    if is_complete(instance_id):
        st.caption("✓ Verified the stack-transition invariant against a real trace.")


# --- Sandbox 2: Stack Surgery Lab ------------------------------------------------


_SURGERY_PROGRAMS = ["int x = 3;", "print(2);", "int x = 3 + 4 * 2;", "print(x + 4);"]


def _render_stack_surgery_sandbox(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔧 Stack Surgery Lab")
    st.caption("Pick any real step from any real program. Predict the action, then build the resulting stack yourself - validated against the real engine.")
    src = st.selectbox("Program", _SURGERY_PROGRAMS, key=f"{instance_id}_src")
    trace, tokens, terms = rt.cached_run(instance_id, src)
    step_labels = [f"Step {s.step_index}: {s.action} {s.top_symbol}" for s in trace.steps if s.action != pmod.ACTION_ACCEPT]
    if not step_labels:
        st.info("No steps available.")
        return
    choice = st.selectbox("Choose a real step to operate on", step_labels, key=f"{instance_id}_step_choice")
    step_idx = step_labels.index(choice)
    step = trace.steps[step_idx]
    st.markdown(f"Before: `{' '.join(step.stack_before)}`  |  top=`{step.top_symbol}`  lookahead=`{step.lookahead_before}`")
    action_guess = st.radio("Predicted action:", ["EXPAND", "MATCH", "EPSILON"], key=f"{instance_id}_action_guess", index=None)
    stack_guess = st.text_input("Predicted resulting stack (space-separated, bottom to top)", key=f"{instance_id}_stack_guess")
    if action_guess and stack_guess.strip():
        action_ok = action_guess == step.action
        stack_ok = tuple(stack_guess.split()) == step.stack_after
        if action_ok and stack_ok:
            st.success(f"Correct surgery! Real action={step.action}, real result={step.stack_after}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Real action: {step.action}. Real resulting stack: {step.stack_after}.")
