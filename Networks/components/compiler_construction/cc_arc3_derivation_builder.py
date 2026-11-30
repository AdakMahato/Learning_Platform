"""Mission 3.3 "The Sentence Factory": derivations as a sequence of valid
structural expansions (Part 13). Also backs the Sandbox "Derivation &
Parse Tree Workshop" (Part 36).

The learner always chooses the production; `cc_arc3_derivation_model.apply_production`
is the only thing that accepts or rejects a step - this component never
invents its own notion of "correct" separate from that real engine.

Modes via config["mode"]:
    "start_from_program"          - 3.3.1
    "first_expansion"             - 3.3.2
    "expand_statement"            - 3.3.3
    "build_print_skeleton"        - 3.3.4
    "expand_expression"           - 3.3.5
    "sentential_forms"            - 3.3.6
    "leftmost_derivation"         - 3.3.7
    "rightmost_derivation"        - 3.3.8
    "invalid_expansion"           - 3.3.9
    "sentence_factory_challenge"  - 3.3.10
    "derivation_workshop"         - Sandbox mode
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_arc3_grammar_model as gm
from components.compiler_construction import cc_arc3_derivation_model as dm
from components.compiler_construction import cc_arc3_syntax_model as sm

_NAMESPACE = "cc_arc3_derivation_builder"
_G = gm.FORGELANG_GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "start_from_program": _render_start_from_program,
        "first_expansion": _render_first_expansion,
        "expand_statement": _render_expand_statement,
        "build_print_skeleton": _render_build_print_skeleton,
        "expand_expression": _render_expand_expression,
        "sentential_forms": _render_sentential_forms,
        "leftmost_derivation": _render_leftmost_derivation,
        "rightmost_derivation": _render_rightmost_derivation,
        "invalid_expansion": _render_invalid_expansion,
        "sentence_factory_challenge": _render_sentence_factory_challenge,
        "derivation_workshop": _render_derivation_workshop,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_arc3_derivation_builder mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _choose_and_apply(instance_id: str, key_suffix: str, form: tuple[str, ...], position: int, choices: list[gm.Production], correct_index: int) -> bool:
    """One guided single-step expansion: learner picks among `choices`
    (one correct, others real-but-wrong-here productions), engine
    validates. Returns True once the correct choice has been applied."""
    labels = [f"{p.lhs} → {p.rhs_display()}" for p in choices]
    picked = st.radio("Which production applies?", labels, key=f"{instance_id}_{key_suffix}", index=None)
    if picked is None:
        return False
    prod = choices[labels.index(picked)]
    result = dm.apply_production(_G, form, position, prod)
    if result.ok and labels.index(picked) == correct_index:
        st.success(f"Applied. New sentential form: `{dm.sentential_form_display(result.new_form)}`")
        return True
    if not result.ok:
        st.error(result.error)
    else:
        st.warning("That production is valid grammar-wide, but it doesn't build toward this specific target yet.")
    return False


# --- 3.3.1: Start from Program --------------------------------------------------------


def _render_start_from_program(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎬 Start from Program")
    st.markdown("Current sentential form: `program`")
    choices = [gm.Production("program", ("statement_list",))]
    if _choose_and_apply(instance_id, "step", ("program",), 0, choices, 0):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Began a derivation at the real start symbol.")


# --- 3.3.2: First Expansion -----------------------------------------------------------


def _render_first_expansion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➡️ First Expansion")
    st.markdown("`program ⇒ statement_list`")
    st.caption("Now expand statement_list. We want exactly one statement in this example, so we'll choose the base case eventually - but first, expand into a statement.")
    choices = [gm.Production("statement_list", ("statement", "statement_list")), gm.Production("statement_list", ())]
    if _choose_and_apply(instance_id, "step", ("statement_list",), 0, choices, 0):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Chose to expand the list into one statement rather than ending it immediately.")


# --- 3.3.3: Expand the Statement ------------------------------------------------------


def _render_expand_statement(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧱 Expand the Statement")
    st.markdown("Current: `statement statement_list`  (target: build a print statement)")
    choices = [gm.Production("statement", (a,)) for a in ("declaration", "assignment", "printStatement")]
    if _choose_and_apply(instance_id, "step", ("statement", "statement_list"), 0, choices, 2):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Selected the correct alternative among three real choices for `statement`.")


# --- 3.3.4: Build the Print Skeleton --------------------------------------------------


def _render_build_print_skeleton(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🦴 Build the Print Skeleton")
    st.markdown("Current: `printStatement statement_list`")
    choices = [gm.Production("printStatement", ("PRINT", "LPAREN", "expression", "RPAREN", "SEMICOLON"))]
    if _choose_and_apply(instance_id, "step", ("printStatement", "statement_list"), 0, choices, 0):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Expanded printStatement into its full token skeleton.")


# --- 3.3.5: Expand the Expression -----------------------------------------------------


def _render_expand_expression(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_expand_expr_instances", {}).setdefault(instance_id, {"step": 0})
    st.markdown("#### 🔽 Expand the Expression")
    st.caption("Continue expanding `expression` all the way down to a single identifier: expression → term → factor → IDENTIFIER.")
    steps = [
        ("expression", gm.Production("expression", ("term", "expression_tail"))),
        ("term", gm.Production("term", ("factor", "term_tail"))),
        ("factor", gm.Production("factor", ("IDENTIFIER",))),
    ]
    i = state["step"]
    if i < len(steps):
        symbol, correct_prod = steps[i]
        st.markdown(f"Current symbol to expand: `{symbol}`")
        options = list(_G.productions_for(symbol))
        labels = [f"{p.lhs} → {p.rhs_display()}" for p in options]
        picked = st.radio("Which production?", labels, key=f"{instance_id}_s{i}", index=None)
        if picked is not None:
            prod = options[labels.index(picked)]
            result = dm.apply_production(_G, (symbol,), 0, prod)
            if result.ok and prod == correct_prod:
                st.success(f"⇒ `{dm.sentential_form_display(result.new_form)}`")
                state["step"] += 1
                st.rerun()
            elif not result.ok:
                st.error(result.error)
            else:
                st.warning("Valid in general, but not what takes us to a single IDENTIFIER here.")
    else:
        st.success("Fully expanded: `expression ⇒* IDENTIFIER`")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Drove a multi-step expansion of `expression` down to a terminal.")


# --- 3.3.6: Sentential Forms -----------------------------------------------------------


def _render_sentential_forms(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📜 Sentential Forms")
    st.code("PRINT LPAREN expression RPAREN SEMICOLON", language=None)
    st.caption("A **sentential form** is any form reachable from the start symbol by zero or more derivation steps - it may still contain nonterminals.")
    choice = st.radio("Is the form above fully expanded (all terminals)?", ["Yes", "No - it still contains a nonterminal"], key=f"{instance_id}_q", index=None)
    if choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Correct - `expression` is still a nonterminal.") if choice.startswith("No") else st.warning("Look again - `expression` has not been expanded yet.")
    if is_complete(instance_id):
        st.caption("✓ Recognized a partially-expanded sentential form.")


# --- Shared stepper for 3.3.7 / 3.3.8 / 3.3.10 -----------------------------------------


def _run_stepper(instance_id: str, target_source: str, start_symbol: str, position_mode: str) -> None:
    state = st.session_state.setdefault(f"{_NAMESPACE}_stepper_instances", {}).setdefault(
        instance_id, {"form": (start_symbol,), "trace": []},
    )
    target_tokens = sm.terminals_of(sm.tokenize_syntax(target_source))
    st.code(target_source, language=None)
    st.markdown(f"**Current sentential form:** `{dm.sentential_form_display(state['form'])}`")

    if dm.is_terminal_string(_G, state["form"]):
        if state["form"] == target_tokens:
            st.success(f"Derivation complete in {len(state['trace'])} steps - matches the target exactly.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Fully expanded but does NOT match the target. Got `{dm.sentential_form_display(state['form'])}`.")
        if st.button("Reset", key=f"{instance_id}_reset"):
            state["form"], state["trace"] = (start_symbol,), []
            st.rerun()
        return

    if position_mode == "leftmost":
        pos = dm.leftmost_nonterminal(_G, state["form"])
        st.caption(f"Leftmost nonterminal: `{state['form'][pos]}` at position {pos} (auto-selected).")
    elif position_mode == "rightmost":
        pos = dm.rightmost_nonterminal(_G, state["form"])
        st.caption(f"Rightmost nonterminal: `{state['form'][pos]}` at position {pos} (auto-selected).")
    else:
        nt_positions = [i for i, s in enumerate(state["form"]) if _G.is_nonterminal(s)]
        pos = st.selectbox("Choose which nonterminal to expand", nt_positions,
                            format_func=lambda i: f"position {i}: {state['form'][i]}", key=f"{instance_id}_pos")

    symbol = state["form"][pos]
    options = list(_G.productions_for(symbol))
    labels = [f"{p.lhs} → {p.rhs_display()}" for p in options]
    picked = st.selectbox("Production to apply", ["(choose)"] + labels, key=f"{instance_id}_prod")
    if picked != "(choose)" and st.button("Apply", key=f"{instance_id}_apply"):
        prod = options[labels.index(picked)]
        result = dm.apply_production(_G, state["form"], pos, prod)
        if result.ok:
            state["trace"].append((state["form"], pos, prod, result.new_form))
            state["form"] = result.new_form
            st.rerun()
        else:
            st.error(result.error)
    if state["trace"] and st.button("Reset", key=f"{instance_id}_reset2"):
        state["form"], state["trace"] = (start_symbol,), []
        st.rerun()

    if state["trace"]:
        st.markdown("**Derivation so far:**")
        for f_before, p, prod, f_after in state["trace"]:
            st.caption(f"`{dm.sentential_form_display(f_before)}` ⇒ `{dm.sentential_form_display(f_after)}`   [{prod.lhs} → {prod.rhs_display()}]")


# --- 3.3.7: Leftmost Derivation --------------------------------------------------------


def _render_leftmost_derivation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⬅️ Leftmost Derivation")
    st.caption("At every step, expand the LEFTMOST remaining nonterminal.")
    _run_stepper(instance_id, "print(x);", "printStatement", "leftmost")
    if is_complete(instance_id):
        st.caption("✓ Completed a real leftmost derivation, step by step.")


# --- 3.3.8: Rightmost Derivation -------------------------------------------------------


def _render_rightmost_derivation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➡️ Rightmost Derivation")
    st.caption("Same target, but expand the RIGHTMOST remaining nonterminal at every step. The step ORDER will differ from the leftmost derivation - the order of derivation steps can differ from the final structural tree.")
    _run_stepper(instance_id, "print(x);", "printStatement", "rightmost")
    if is_complete(instance_id):
        st.caption("✓ Completed a real rightmost derivation and compared its step order to leftmost.")


# --- 3.3.9: Invalid Expansion ----------------------------------------------------------


def _render_invalid_expansion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚫 Invalid Expansion")
    st.markdown("Current sentential form: `term`")
    st.caption("Try applying a production whose left-hand side does NOT match the selected symbol.")
    bad_prod = gm.Production("factor", ("IDENTIFIER",))
    if st.button(f"Apply `{bad_prod.lhs} → {bad_prod.rhs_display()}` to `term`", key=f"{instance_id}_try"):
        result = dm.apply_production(_G, ("term",), 0, bad_prod)
        if not result.ok:
            st.error(result.error)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.warning("That unexpectedly succeeded - try a different mismatched production.")
    if is_complete(instance_id):
        st.caption("✓ Saw the engine reject a production whose left-hand side doesn't match, with a precise explanation.")


# --- 3.3.10: Sentence Factory Challenge -------------------------------------------------


def _render_sentence_factory_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏭 Sentence Factory Challenge")
    st.caption("Derive `int x = 3 + 4;` completely, starting from `program`. Choose both the position AND the production at every step.")
    _run_stepper(instance_id, "int x = 3 + 4;", "program", "free")
    if is_complete(instance_id):
        st.caption("✓ Produced a complete, independently-validated derivation from the true start symbol.")


# --- Sandbox: Derivation & Parse Tree Workshop ------------------------------------------


def _render_derivation_workshop(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏗️ Derivation & Parse Tree Workshop")
    st.caption("Pick a target ForgeLang statement and drive its derivation by hand, choosing position and production freely.")
    target = st.selectbox("Target statement", ["print(x);", "int x = 4;", "y = 1 + 2;"], key=f"{instance_id}_target")
    start_symbol = st.selectbox("Start symbol", ["program", "statement", "printStatement", "declaration", "assignment"], key=f"{instance_id}_start")
    _run_stepper(f"{instance_id}_{target}_{start_symbol}", target, start_symbol, "free")
    if is_complete(f"{instance_id}_{target}_{start_symbol}"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explored the Derivation & Parse Tree Workshop.")
