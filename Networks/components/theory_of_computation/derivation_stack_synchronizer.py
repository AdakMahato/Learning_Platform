"""Arc 12, Mission 12.2 ("From Rules to a Stack Machine") - dispatched by
config["mode"]. The Derivation-to-Stack Synchronizer: a discrete,
step-by-step walk from "S -> 0S1 | eps produces a string" to "a stack can
track that exact same unfinished work" - ending in the formal CFG->NPDA
construction (toc_cfg_to_pda.py), never a scripted narration.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_to_pda as c2p
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_stack_model as sm
from components.theory_of_computation import pda_stack_view as sv
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "derivation_stack_synchronizer"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N
_GRAMMAR = m.GRAMMAR_ANBN


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "unfinished_grammar_work")
    dispatch = {
        "unfinished_grammar_work": _render_unfinished_grammar_work,
        "stack_as_unfinished_work": _render_stack_as_unfinished_work,
        "push_nonterminal": _render_push_nonterminal,
        "choose_and_replace_obligation": _render_choose_and_replace,
        "handle_rhs": _render_handle_rhs,
        "terminal_appears": _render_terminal_appears,
        "match_terminal_input": _render_match_terminal_input,
        "pop_symbol": _render_pop_symbol,
        "continue_derivation": _render_continue_derivation,
        "epsilon_production": _render_epsilon_production,
        "multiple_productions": _render_multiple_productions,
        "complete_trace": _render_complete_trace,
        "repeat_another_grammar": _render_repeat_another_grammar,
        "formalize_construction": _render_formalize_construction,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown derivation_stack_synchronizer mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 12")
    renderer(config)


def _render_unfinished_grammar_work(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "unfinished")
    st.markdown("#### 📋 Unfinished Grammar Work")
    st.markdown("A sentential form like `0S1` is not yet a string - the `S` is UNFINISHED WORK, "
                "a nonterminal still waiting to be expanded.")
    choice = st.radio("In the sentential form `00S11`, how many pieces of unfinished work remain?",
                       ["Zero - it looks mostly done.", "One - exactly one S remains to expand."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("One"):
            _mark(instance_id)
            st.success("Correct - a single un-expanded S is one unit of unfinished work.")
        else:
            st.warning("Look again - only terminals (0, 1) are 'done'; S is not.")
    if is_complete(instance_id):
        st.caption("✓ Identified unfinished grammar work.")


def _render_stack_as_unfinished_work(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "stackwork")
    st.markdown("#### 🗂️ A Stack Can Track Unfinished Work Too")
    st.markdown("A PDA's stack, read top-down, can represent exactly this: whatever sits on top is "
                "the NEXT thing that still needs handling.")
    choice = st.radio("If the stack (top-first) reads `S, Z0`, what does that represent?",
                       ["Nothing left to do.", "One unit of unfinished work (S) still needs handling."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("One unit"):
            _mark(instance_id)
            st.success("Correct - S on top of the stack IS the obligation, exactly like S in a sentential form.")
        else:
            st.warning("Reconsider - what's on TOP of the stack?")
    if is_complete(instance_id):
        st.caption("✓ Connected stack contents to unfinished grammar work.")


def _render_push_nonterminal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "pushnt")
    st.markdown("#### ⬆️ Starting the Machine: Push S")
    stack0 = sm.new_stack("Z0")
    sv.render_stack(stack0, label="Before")
    stack1 = stack0.push("S")
    if st.button("Push S onto the stack", key=f"{instance_id}_push"):
        _mark(instance_id)
    if is_complete(instance_id):
        sv.render_stack(stack1, label="After")
        st.caption("✓ Started the machine by pushing the grammar's start symbol.")


def _render_choose_and_replace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "chooserep")
    st.markdown("#### 🔁 Choose a Production, Replace the Obligation")
    prods = _GRAMMAR.productions_for("S")
    choice = st.selectbox("Choose a production to apply to the top-of-stack S:",
                           [""] + [p.text() for p in prods], key=f"{instance_id}_choice")
    if choice:
        prod = next(p for p in prods if p.text() == choice)
        st.markdown(f"Replacing S with: `{prod.rhs_text()}` (leftmost symbol goes ON TOP, so it's handled first).")
        if st.button("Apply this replacement", key=f"{instance_id}_apply"):
            _mark(instance_id)
            _state(instance_id)["prod"] = prod.text()
    if is_complete(instance_id):
        st.caption(f"✓ Chose a production and replaced the top obligation: {_state(instance_id).get('prod', '')}")


def _render_handle_rhs(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "handlerhs")
    st.markdown("#### 📐 The Right-Hand Side, In Order")
    st.markdown("Production `S -> 0S1` has right-hand side `0, S, 1`. `0` must be handled FIRST (leftmost).")
    choice = st.radio("Which stack arrangement puts `0` on top, ready to be handled first?",
                       ["Top to bottom: 1, S, 0 (0 is on top)", "Top to bottom: 0, S, 1 (1 is on top)"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Top to bottom: 1, S, 0"):
            _mark(instance_id)
            st.success("Correct - the leftmost RHS symbol ends up on top, so it's processed first.")
        else:
            st.warning("Reconsider - 'top of stack' is handled FIRST; which symbol must that be?")
    if is_complete(instance_id):
        st.caption("✓ Worked out the correct stack order for a right-hand side.")


def _render_terminal_appears(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "termappears")
    st.markdown("#### 🔤 A Terminal Reaches the Top")
    st.markdown("Stack (top-first): `0, S, 1, Z0`. The top is now a TERMINAL, not a nonterminal.")
    choice = st.radio("What should the machine do when a terminal is on top?",
                       ["Expand it further, like a nonterminal.", "Match it against the next input symbol, then pop it."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Match it"):
            _mark(instance_id)
            st.success("Correct - terminals are never expanded; they're matched against real input.")
        else:
            st.warning("Reconsider - terminals have no productions to expand.")
    if is_complete(instance_id):
        st.caption("✓ Recognized what to do when a terminal reaches the top.")


def _render_match_terminal_input(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "matchterm")
    st.markdown("#### ✅ Matching Terminal to Input")
    stack = sm.new_stack("Z0").push("1").push("S").push("0")
    sv.render_stack(stack, label="Current stack")
    w = st.text_input("Remaining input:", value="0011", key=f"{instance_id}_w")
    if st.button("Attempt to match top ('0') against input", key=f"{instance_id}_match") and w:
        if w[0] == "0":
            _mark(instance_id)
            st.success(f"Matched! Consume '0' from input, pop it from the stack. Remaining input: `{w[1:]}`.")
        else:
            st.warning(f"Mismatch - stack top is '0' but next input is '{w[0]}'. This branch is a dead end.")
    if is_complete(instance_id):
        st.caption("✓ Matched a terminal against real input and consumed it.")


def _render_pop_symbol(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "popsym")
    st.markdown("#### ⬇️ Popping After a Match")
    st.markdown("After matching '0', the stack top '0' is popped, exposing `S` underneath.")
    if st.button("Pop the matched terminal", key=f"{instance_id}_pop"):
        _mark(instance_id)
    if is_complete(instance_id):
        stack = sm.new_stack("Z0").push("1").push("S")
        sv.render_stack(stack, label="After popping '0'")
        st.caption("✓ Popped the matched terminal, exposing the next obligation.")


def _render_continue_derivation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "continue")
    st.markdown("#### 🔄 The Cycle Continues")
    st.markdown("Now `S` is on top again - exactly the same situation as the start. The machine loops: "
                "expand nonterminals, match terminals, pop, repeat.")
    if st.button("I see the repeating cycle", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Recognized the expand/match/pop cycle.")


def _render_epsilon_production(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "epsprod")
    st.markdown("#### ∅ Applying S -> ε")
    st.markdown("If S -> ε is chosen, S is replaced with... nothing. On the stack, this is a PURE POP - "
                "no input is consumed, nothing new is pushed.")
    choice = st.radio("What happens to the stack when S -> ε is applied?",
                       ["S is popped, and nothing is pushed in its place.", "S is popped, and a literal 'ε' symbol is pushed."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("S is popped, and nothing"):
            _mark(instance_id)
            st.success("Correct - there is never a literal 'ε' symbol on any real stack.")
        else:
            st.warning("Reconsider - epsilon means NOTHING is added.")
    if is_complete(instance_id):
        st.caption("✓ Correctly handled an epsilon production on the stack.")


def _render_multiple_productions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "multiprod")
    st.markdown("#### 🔀 When a Nonterminal Has Multiple Productions")
    st.markdown(f"S has {len(_GRAMMAR.productions_for('S'))} productions: "
                + " and ".join(p.text() for p in _GRAMMAR.productions_for("S")) + ".")
    choice = st.radio("How should the machine handle having multiple choices for S?",
                       ["Always pick the first one and ignore the rest.",
                        "Offer BOTH as separate epsilon transitions - the machine can nondeterministically choose either."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Offer BOTH"):
            _mark(instance_id)
            st.success("Correct - this is exactly where the constructed machine becomes genuinely nondeterministic.")
        else:
            st.warning("Reconsider - discarding a choice would make the machine under-generate.")
    if is_complete(instance_id):
        st.caption("✓ Understood why multiple productions create real nondeterminism.")


def _render_complete_trace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "completetrace")
    st.markdown("#### 🏁 A Complete Trace")
    construction, errors = c2p.construct_npda_from_cfg(_GRAMMAR)
    result = pm.check_acceptance_bounded(construction.pda, "0011", c2p.ACCEPTANCE_MODE, max_nodes=300, max_depth=60)
    st.markdown(f"Running the FULLY constructed machine on `0011`: accepted = **{result.found_accepting_path}**")
    if st.button("I've traced a complete run", key=f"{instance_id}_ack") and result.found_accepting_path:
        _mark(instance_id)
        case_file.set_arc12_npda_execution(_CASE.id, "0011", result.found_accepting_path)
    if is_complete(instance_id):
        st.caption("✓ Traced a complete accepting run on the real constructed machine.")


def _render_repeat_another_grammar(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "repeatgrammar")
    st.markdown("#### 🔁 Repeat With a Different Grammar")
    g2 = m.GRAMMAR_BALANCED_PARENS
    construction, errors = c2p.construct_npda_from_cfg(g2)
    w = st.selectbox("Test the SAME idea on the balanced-parentheses grammar:", ["", "()", "(())", "()()", "(("], key=f"{instance_id}_w")
    if w:
        result = pm.check_acceptance_bounded(construction.pda, w, c2p.ACCEPTANCE_MODE, max_nodes=300, max_depth=60)
        st.markdown(f"`{w}`: accepted = **{result.found_accepting_path}**")
        if st.button("I see the same idea works here too", key=f"{instance_id}_ack"):
            _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Confirmed the same construction idea generalizes to a different grammar.")


def _render_formalize_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "formalize")
    st.markdown("#### 📜 Formalizing: CFG -> NPDA")
    st.markdown(
        "**The construction, stated formally:** for a grammar G, build an NPDA with one loop state. For every "
        "production A -> X₁X₂...Xₖ, add an epsilon transition popping A and pushing X₁...Xₖ (leftmost on top). "
        "For every terminal a, add a transition reading a, requiring a on top, and popping it. Accept by empty stack."
    )
    if st.button("I understand the formal construction", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Formalized the CFG -> NPDA construction.")
    case_file.render_summary(_CASE.id)
