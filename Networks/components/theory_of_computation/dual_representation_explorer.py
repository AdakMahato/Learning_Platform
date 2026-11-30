"""Arc 12, Mission 12.1 ("Two Ways to Describe Structure") - dispatched
by config["mode"].

L = 0^n1^n via S -> 0S1 | eps (GRAMMAR_ANBN) alongside Arc 9's OWN real
zero_n_one_n_empty_stack PDA - the same language, investigated via two
genuinely different formal models, both real and executable. Never
reveals the equivalence theorem; ends only with the open question that
motivates Mission 12.2.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import pda_graph
from components.theory_of_computation import pda_stack_view as sv
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "dual_representation_explorer"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N
_GRAMMAR = m.GRAMMAR_ANBN
_PDA = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]
_MODE = pm.ACCEPT_EMPTY_STACK


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "intro_dual_representation")
    dispatch = {
        "intro_dual_representation": _render_intro,
        "generate_from_grammar": _render_generate_from_grammar,
        "run_the_pda": _render_run_the_pda,
        "compare_obligations": _render_compare_obligations,
        "structural_parallel": _render_structural_parallel,
        "test_multiple_strings": _render_test_multiple_strings,
        "mismatch_or_agreement_check": _render_agreement_check,
        "could_this_be_systematic": _render_could_this_be_systematic,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown dual_representation_explorer mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 12")
    renderer(config)


def _render_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intro")
    st.markdown("#### 🧭 Two Ways to Describe the Same Structure")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Grammar G:**")
        for p in _GRAMMAR.productions:
            st.code(p.text(), language=None)
    with col2:
        st.markdown("**Stack machine M:**")
        st.plotly_chart(pda_graph.render_figure(_PDA, current_state=_PDA.start), use_container_width=True, key=f"{instance_id}_g")
    st.markdown("Both describe **L = {0ⁿ1ⁿ : n ≥ 0}**. Look closely at both before continuing.")
    if st.button("I've inspected both descriptions", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected both a grammar and a stack machine for the same language.")


def _render_generate_from_grammar(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "generate")
    st.markdown("#### 🌱 Generate a String From the Grammar")
    grow = next(p for p in _GRAMMAR.productions_for("S") if p.rhs == ("0", "S", "1"))
    stop = next(p for p in _GRAMMAR.productions_for("S") if p.is_epsilon())
    n = st.slider("How many times should the grammar apply S -> 0S1 before stopping?", 0, 4, 2, key=f"{instance_id}_n")
    choices = [grow] * n + [stop]
    trace = e.derive_leftmost(_GRAMMAR, choices)
    tree = e.build_parse_tree(_GRAMMAR, trace)
    result = e.parse_tree_yield(tree)
    st.markdown(f"Generated string: `{result or 'ε'}`")
    if st.button("Save this generated string", key=f"{instance_id}_save"):
        _mark(instance_id)
        _state(instance_id)["w"] = result
    if is_complete(instance_id):
        st.caption(f"✓ Generated a real string from the grammar: `{_state(instance_id).get('w', result)}`.")


def _render_run_the_pda(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "runpda")
    st.markdown("#### ⚙️ Run the SAME String Through the Machine")
    w = st.text_input("String to run (try one you generated above):", value="0011", key=f"{instance_id}_w")
    if st.button("Run", key=f"{instance_id}_run") and w is not None:
        run = pm.run_deterministic(_PDA, w, _MODE, max_steps=40)
        for i, c in enumerate(run.configurations):
            st.markdown(f"C{i}: state=`{c.state}`, input=`{c.remaining_input or 'ε'}`, stack=`{''.join(c.stack.display_top_to_bottom())}`")
        st.markdown(f"Result: **{run.status}**")
        _mark(instance_id)
        _state(instance_id)["last_w"] = w
    if is_complete(instance_id):
        st.caption("✓ Ran a real string through the machine and watched every configuration.")


def _render_compare_obligations(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "compare")
    st.markdown("#### 🔍 Compare What Each Side Is Tracking")
    st.markdown("While generating `0011`, the grammar's sentential form goes: `S` → `0S1` → `00S11` → `0011`.")
    st.markdown("While running `0011`, the machine's stack goes: `Z0` → `Z0,A` → `Z0,A,A` → `Z0,A` → `Z0`.")
    choice = st.radio("At the point where the grammar has sentential form `00S11`, what does the machine's stack look like?",
                       ["Z0,A,A (two pending obligations, matching the two un-closed S-expansions)",
                        "Z0 (nothing pending yet)"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Z0,A,A"):
            _mark(instance_id)
            st.success("Correct - each un-closed S corresponds to exactly one pending obligation on the stack.")
        else:
            st.warning("Reconsider - how many 0s have been read (and not yet matched by a 1) at that point?")
    if is_complete(instance_id):
        st.caption("✓ Compared the grammar's sentential form against the machine's stack at a matching point.")


def _render_structural_parallel(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "parallel")
    st.markdown("#### 🔗 The Structural Parallel")
    pairs = {
        "Applying S -> 0S1": "Pushing one A (creating an obligation)",
        "Applying S -> ε": "Reaching a state where no more 0s remain to push",
        "A 1 appearing in the string": "Popping one A (discharging an obligation)",
    }
    answers = {}
    for left, _ in pairs.items():
        answers[left] = st.selectbox(f"'{left}' corresponds to:", [""] + list(pairs.values()), key=f"{instance_id}_{left}")
    if st.button("Check matches", key=f"{instance_id}_check") and all(answers.values()):
        correct = all(answers[left] == right for left, right in pairs.items())
        if correct:
            _mark(instance_id)
            st.success("Correct - every grammar step has a real machine counterpart here.")
        else:
            st.warning("Some matches are wrong - reconsider each pair.")
    if is_complete(instance_id):
        st.caption("✓ Matched every grammar step to its real machine counterpart.")


def _render_test_multiple_strings(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "teststrings")
    st.markdown("#### 🧪 Test Several Strings on Both Sides")
    tests = ["", "01", "0011", "010", "0110", "000111"]
    if st.button("Run all tests", key=f"{instance_id}_run"):
        for w in tests:
            grammar_says = e.generates_string(_GRAMMAR, tuple(w), max_depth=14, max_states=4000).status == e.SearchStatus.FOUND
            pda_says = pm.run_deterministic(_PDA, w, _MODE, max_steps=40).status == "accepted"
            agree = "✓ agree" if grammar_says == pda_says else "✗ DISAGREE"
            st.markdown(f"`{w or 'ε'}`: grammar={grammar_says}, PDA={pda_says} - {agree}")
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Tested multiple strings on both the grammar and the machine.")


def _render_agreement_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "agreement")
    st.markdown("#### ✅ Do They Ever Disagree?")
    choice = st.radio("Based on your tests above, do the grammar and the machine ever disagree on any string you tried?",
                       ["Yes, at least once.", "No - every string I tried agreed."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - and this is EVIDENCE toward a deeper connection, not yet a proof of one.")
        else:
            st.warning("Re-run your tests above - for this grammar/machine pair, they should always agree.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed empirical agreement between the two representations.")


def _render_could_this_be_systematic(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "systematic")
    st.markdown("#### 🤔 Could This Be Systematic?")
    st.markdown(
        "You just watched a grammar and a stack machine track the SAME structure for the SAME language, "
        "step for step. This one example was hand-built to match. **Could the machine's behavior be derived "
        "SYSTEMATICALLY from the grammar - for ANY grammar, not just this one?**"
    )
    answer = st.text_area("Write your prediction (this is not graded for correctness - it sets up the next mission):",
                           key=f"{instance_id}_answer")
    if st.button("Save my prediction", key=f"{instance_id}_save") and answer.strip():
        _mark(instance_id)
        case_file.set_arc12_structural_hypothesis(_CASE.id, answer.strip())
    if is_complete(instance_id):
        st.caption("✓ Recorded a prediction. Mission 12.2 finds out.")
