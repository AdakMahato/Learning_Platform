"""Arc 12, Mission 12.3 ("Make the Machine Follow the Grammar") -
dispatched by config["mode"]. The CFG-to-NPDA Construction Studio:
structured transition-building controls (never raw text typing as the
only mechanism) driving the REAL toc_cfg_to_pda.construct_npda_from_cfg
construction, with explicit source-mapping metadata answering "why does
this transition exist?" (toc_cfg_to_pda.TranslationStep).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_to_pda as c2p
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import pda_graph
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "cfg_to_npda_studio"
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
    mode = config.get("mode", "construction_intro")
    dispatch = {
        "construction_intro": _render_construction_intro,
        "structured_transition_fields": _render_structured_fields,
        "build_start_transition": _render_build_start,
        "build_production_transition_single": _render_build_prod_single,
        "build_production_transition_multi": _render_build_prod_multi,
        "build_terminal_transition": _render_build_terminal,
        "source_mapping_intro": _render_source_mapping,
        "run_constructed_machine": _render_run_machine,
        "debug_incorrect_construction": _render_debug,
        "rhs_order_check": _render_rhs_order_check,
        "epsilon_production_construction": _render_epsilon_construction,
        "full_construction_walkthrough": _render_full_walkthrough,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown cfg_to_npda_studio mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 12")
    renderer(config)


def _render_construction_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intro")
    st.markdown("#### 🏗️ The CFG-to-NPDA Construction Studio")
    st.markdown("You'll build the real transitions for S -> 0S1 | ε, one structured field at a time - "
                "never free-form text typing.")
    if st.button("Let's begin", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Ready to build.")


def _render_structured_fields(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "fields")
    st.markdown("#### 🧩 The Five Structured Fields")
    st.markdown("Every transition has exactly 5 structured parts: **current state**, **input symbol (or ε)**, "
                "**required stack top**, **stack action (replacement)**, and **next state**.")
    if st.button("I understand the 5 fields", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Learned the 5 structured transition fields.")


def _render_build_start(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "buildstart")
    st.markdown("#### 🚀 Build the Start Transition")
    st.markdown("This transition fires exactly once: push the grammar's start symbol on top of the bottom marker.")
    top = st.selectbox("Required top:", ["Z0", "S"], key=f"{instance_id}_top", index=None)
    push = st.selectbox("New top after pushing:", ["S", "Z0"], key=f"{instance_id}_push", index=None)
    if st.button("Check", key=f"{instance_id}_check"):
        if top == "Z0" and push == "S":
            _mark(instance_id)
            st.success("Correct - required top Z0, new top S. This is exactly the constructed machine's q_start transition.")
        else:
            st.warning("Reconsider - what should be on the stack before ANY production is applied?")
    if is_complete(instance_id):
        st.caption("✓ Built the real start transition.")


def _render_build_prod_single(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "buildprodsingle")
    st.markdown("#### 🔧 Build a Production Transition")
    st.markdown("Production: `S -> 0S1`.")
    order = st.selectbox("New stack top-to-bottom order after expanding S:", ["", "0, S, 1", "1, S, 0", "S, 0, 1"], key=f"{instance_id}_order")
    if st.button("Check", key=f"{instance_id}_check") and order:
        if order == "0, S, 1":
            _mark(instance_id)
            construction, _ = c2p.construct_npda_from_cfg(_GRAMMAR)
            real_t = next(t for t, s in zip(construction.pda.transitions, construction.steps)
                          if s.source_type == c2p.SOURCE_GRAMMAR_PRODUCTION and s.source_reference == "S → 0S1")
            st.success(f"Correct - matches the real constructed transition: `replacement={real_t.replacement}`.")
        else:
            st.warning("Reconsider - which symbol must be handled FIRST (leftmost)?")
    if is_complete(instance_id):
        st.caption("✓ Built a real production transition, verified against the actual construction.")


def _render_build_prod_multi(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "buildprodmulti")
    st.markdown("#### 🔀 Multiple Productions, Multiple Transitions")
    st.markdown(f"S has {len(_GRAMMAR.productions_for('S'))} productions. How many EPSILON transitions "
                f"should the constructed machine have for expanding S?")
    n = st.number_input("Number of epsilon transitions for S:", min_value=0, max_value=5, step=1, key=f"{instance_id}_n", value=0)
    if st.button("Check", key=f"{instance_id}_check"):
        if n == len(_GRAMMAR.productions_for("S")):
            _mark(instance_id)
            st.success("Correct - one sibling epsilon transition per production, genuinely nondeterministic.")
        else:
            st.warning(f"Reconsider - count S's productions in the grammar again.")
    if is_complete(instance_id):
        st.caption("✓ Correctly counted the transitions needed for multiple productions.")


def _render_build_terminal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "buildterm")
    st.markdown("#### 🔤 Build a Terminal-Matching Transition")
    read = st.selectbox("Read:", ["0", "1", "ε"], key=f"{instance_id}_read", index=None)
    top = st.selectbox("Required top:", ["0", "1", "S", "Z0"], key=f"{instance_id}_top", index=None)
    push = st.selectbox("Stack action:", ["Pop only (no push)", "Push a copy back"], key=f"{instance_id}_push", index=None)
    if st.button("Check", key=f"{instance_id}_check"):
        if read == "0" and top == "0" and push == "Pop only (no push)":
            _mark(instance_id)
            st.success("Correct - reading terminal 0 requires 0 on top, and simply pops it.")
        else:
            st.warning("Reconsider - matching a terminal never expands anything; it consumes and pops.")
    if is_complete(instance_id):
        st.caption("✓ Built a real terminal-matching transition.")


def _render_source_mapping(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "sourcemap")
    st.markdown("#### 🔍 Why Does This Transition Exist?")
    construction, _ = c2p.construct_npda_from_cfg(_GRAMMAR)
    choice = st.selectbox("Inspect a transition's origin:", [""] + [t.label() for t in construction.pda.transitions], key=f"{instance_id}_choice")
    if choice:
        step = next(s for t, s in zip(construction.pda.transitions, construction.steps) if t.label() == choice)
        st.info(f"**Source type:** {step.source_type}\n\n**Reference:** {step.source_reference}\n\n{step.explanation}")
        if st.button("I see why this transition exists", key=f"{instance_id}_ack"):
            _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Traced a real transition back to its source.")


def _render_run_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "runmachine")
    st.markdown("#### ▶️ Run the Constructed Machine")
    construction, _ = c2p.construct_npda_from_cfg(_GRAMMAR)
    st.plotly_chart(pda_graph.render_figure(construction.pda), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Test string:", ["", "01", "0011", "010", "000111"], key=f"{instance_id}_w", index=None)
    if w is not None:
        result = pm.check_acceptance_bounded(construction.pda, w, c2p.ACCEPTANCE_MODE, max_nodes=500, max_depth=80)
        st.markdown(f"Accepted: **{result.found_accepting_path}**")
        if st.button("I ran the real constructed machine", key=f"{instance_id}_ack"):
            _mark(instance_id)
            case_file.set_arc12_cfg_to_npda_construction(_CASE.id, len(construction.pda.states), len(construction.pda.transitions))
            case_file.set_arc12_npda_execution(_CASE.id, w, result.found_accepting_path)
    if is_complete(instance_id):
        st.caption("✓ Ran a real, fully-constructed machine.")


def _render_debug(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "debug")
    st.markdown("#### 🐛 Debug an Incorrect Construction")
    st.markdown("A learner built this transition for `S -> 0S1`: reads ε, requires top S, "
                "**pushes `1, S, 0`** (top-to-bottom), goes to the same state.")
    choice = st.radio("What's wrong?", [
        "Nothing - this is correct.",
        "The order is reversed - it should push top-to-bottom '0, S, 1' so 0 (leftmost) is handled first.",
    ], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("The order is reversed"):
            _mark(instance_id)
            st.success("Correct - this exact bug would make the machine expect input in the WRONG order.")
        else:
            st.warning("Try tracing what string this buggy construction would actually accept.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed a real RHS-order construction bug.")


def _render_rhs_order_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "rhsordercheck")
    st.markdown("#### 🎯 RHS Order Stress Test")
    g3, _ = m.build_grammar(["S", "A", "B"], ["a", "b"], [("S", ["A", "B"]), ("A", ["a"]), ("B", ["b"])], "S")
    construction, _ = c2p.construct_npda_from_cfg(g3)
    choice = st.radio("For S -> A B (A -> a, B -> b), which string does the correctly-constructed machine accept?",
                       ["ab", "ba"], key=f"{instance_id}_choice", index=None)
    if st.button("Check against the real machine", key=f"{instance_id}_check") and choice is not None:
        accepts_ab = pm.check_acceptance_bounded(construction.pda, "ab", c2p.ACCEPTANCE_MODE, max_nodes=200, max_depth=40).found_accepting_path
        if (choice == "ab") == accepts_ab:
            _mark(instance_id)
            st.success(f"Correct - the real machine accepts 'ab': {accepts_ab}.")
        else:
            st.warning("Check the real machine's behavior again - RHS order matters.")
    if is_complete(instance_id):
        st.caption("✓ Verified RHS order against a real constructed machine.")


def _render_epsilon_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "epsconstruction")
    st.markdown("#### ∅ Constructing the Epsilon Case")
    construction, _ = c2p.construct_npda_from_cfg(_GRAMMAR)
    eps_t, eps_step = next((t, s) for t, s in zip(construction.pda.transitions, construction.steps)
                           if s.source_type == c2p.SOURCE_GRAMMAR_PRODUCTION and s.source_reference == "S → ε")
    st.markdown(f"Real transition for `S -> ε`: `{eps_t.label()}` (replacement = `{eps_t.replacement}`)")
    choice = st.radio("What does this replacement mean?", ["Pop S, push nothing.", "Pop S, push 'ε' as a symbol."], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Pop S, push nothing"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Reconsider - is there ever a literal 'ε' stack symbol?")
    if is_complete(instance_id):
        st.caption("✓ Correctly constructed and interpreted the epsilon-production transition.")


def _render_full_walkthrough(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "fullwalk")
    st.markdown("#### 📖 The Full Construction, Step by Step")
    construction, _ = c2p.construct_npda_from_cfg(_GRAMMAR)
    for t, step in zip(construction.pda.transitions, construction.steps):
        st.markdown(f"**{t.label()}** ({t.from_state} → {t.to_state}) - {step.explanation}")
    if st.button("I've walked through the full construction", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Walked through every transition of a real construction.")
    case_file.render_summary(_CASE.id)
