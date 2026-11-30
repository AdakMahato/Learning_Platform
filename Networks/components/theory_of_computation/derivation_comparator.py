"""Arc 10, Mission 10.5 ("Left, Right, or Same Tree?") - dispatched by
config["mode"].

Leftmost vs rightmost derivation, synchronized to ONE parse tree. Both
sequences are ENGINE-GENERATED via `toc_cfg_engine.derive_to_target_bounded`
/`derive_to_target_bounded_rightmost` against S -> AB, A -> aA|a, B -> bB|b
targeting "aaabbb" - never hardcoded. Directly repairs misconception #10
("leftmost/rightmost produce different structures").
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import parse_tree_graph as ptg
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m

_NAMESPACE = "derivation_comparator"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_TARGET = tuple("aaabbb")


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _grammar():
    g, _ = m.build_grammar(
        nonterminals=["S", "A", "B"], terminals=["a", "b"],
        raw_productions=[("S", ["A", "B"]), ("A", ["a", "A"]), ("A", ["a"]), ("B", ["b", "B"]), ("B", ["b"])],
        start="S",
    )
    return g


_G = _grammar()


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "intro_two_conventions")
    dispatch = {
        "intro_two_conventions": _render_intro_two_conventions,
        "leftmost_definition": _render_leftmost_definition,
        "rightmost_definition": _render_rightmost_definition,
        "engine_leftmost_trace": _render_engine_leftmost_trace,
        "engine_rightmost_trace": _render_engine_rightmost_trace,
        "compare_intermediate_forms": _render_compare_intermediate_forms,
        "confirm_same_final_tree": _render_confirm_same_final_tree,
        "synchronized_tree_scrub": _render_synchronized_tree_scrub,
        "why_same_tree": _render_why_same_tree,
        "predict_next_expansion": _render_predict_next_expansion,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown derivation_comparator mode: '{mode}'")
        return
    renderer(config)


def _render_intro_two_conventions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intro")
    st.markdown("#### 🔀 Two Conventions for Choosing WHICH Nonterminal")
    st.markdown("When a sentential form has MULTIPLE nonterminals, which one do we expand next? "
                "Two standard conventions: always the LEFTMOST one, or always the RIGHTMOST one.")
    st.markdown(f"Grammar: {', '.join(p.text() for p in _G.productions)}. Target: `{''.join(_TARGET)}`.")
    if st.button("I understand there are two conventions", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Introduced to leftmost/rightmost as two conventions.")


def _render_leftmost_definition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "leftdef")
    st.markdown("#### ⬅️ Leftmost Derivation")
    form = ("A", "B")
    idx = e.leftmost_index(_G, form)
    guess = st.number_input(f"In the form `{m.display_string(form)}`, which position (0-indexed) is leftmost?",
                             min_value=0, max_value=len(form) - 1, step=1, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if guess == idx:
            _mark(instance_id)
            st.success(f"Correct - position {idx}.")
        else:
            st.warning("Leftmost means the FIRST nonterminal occurrence, scanning left to right.")
    if is_complete(instance_id):
        st.caption("✓ Defined leftmost via the engine's own leftmost_index.")


def _render_rightmost_definition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "rightdef")
    st.markdown("#### ➡️ Rightmost Derivation")
    form = ("A", "B")
    idx = e.rightmost_index(_G, form)
    guess = st.number_input(f"In the form `{m.display_string(form)}`, which position (0-indexed) is rightmost?",
                             min_value=0, max_value=len(form) - 1, step=1, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        if guess == idx:
            _mark(instance_id)
            st.success(f"Correct - position {idx}.")
        else:
            st.warning("Rightmost means the LAST nonterminal occurrence, scanning left to right.")
    if is_complete(instance_id):
        st.caption("✓ Defined rightmost via the engine's own rightmost_index.")


def _render_engine_leftmost_trace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "lmtrace")
    st.markdown("#### 🤖 Engine-Generated Leftmost Derivation")
    result = e.derive_to_target_bounded(_G, _TARGET, max_depth=12, max_states=2000)
    st.markdown(f"Search status: `{result.status.value}`")
    if result.trace:
        for i, step in enumerate(result.trace.steps):
            st.code(f"{i}: {m.display_string(step.previous_form)} ⇒ {m.display_string(step.new_form)}  "
                     f"(pos {step.expanded_index}, {step.production.text()})", language=None)
    if st.button("I see the leftmost sequence", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected a real, engine-generated leftmost derivation.")


def _render_engine_rightmost_trace(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "rmtrace")
    st.markdown("#### 🤖 Engine-Generated Rightmost Derivation")
    result = e.derive_to_target_bounded_rightmost(_G, _TARGET, max_depth=12, max_states=2000)
    st.markdown(f"Search status: `{result.status.value}`")
    if result.trace:
        for i, step in enumerate(result.trace.steps):
            st.code(f"{i}: {m.display_string(step.previous_form)} ⇒ {m.display_string(step.new_form)}  "
                     f"(pos {step.expanded_index}, {step.production.text()})", language=None)
    if st.button("I see the rightmost sequence", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected a real, engine-generated rightmost derivation.")


def _render_compare_intermediate_forms(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "compareforms")
    st.markdown("#### 🔍 Compare the Two Sequences")
    lm = e.derive_to_target_bounded(_G, _TARGET, max_depth=12, max_states=2000)
    rm = e.derive_to_target_bounded_rightmost(_G, _TARGET, max_depth=12, max_states=2000)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Leftmost:**")
        for step in lm.trace.steps:
            st.code(m.display_string(step.new_form), language=None)
    with col2:
        st.markdown("**Rightmost:**")
        for step in rm.trace.steps:
            st.code(m.display_string(step.new_form), language=None)
    choice = st.radio("Do the two sequences of INTERMEDIATE forms match, step for step?", ["Yes", "No"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        lm_forms = [s.new_form for s in lm.trace.steps]
        rm_forms = [s.new_form for s in rm.trace.steps]
        actually_same = lm_forms == rm_forms
        guessed_same = choice == "Yes"
        if guessed_same == actually_same:
            _mark(instance_id)
            st.success("Correct - the intermediate forms genuinely differ, since the two strategies expand nonterminals in a different order.")
        else:
            st.warning("Compare the two columns position by position.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed the intermediate forms differ between the two strategies.")


def _render_confirm_same_final_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "sametree")
    st.markdown("#### 🌳 But the SAME Final Tree")
    lm = e.derive_to_target_bounded(_G, _TARGET, max_depth=12, max_states=2000)
    rm = e.derive_to_target_bounded_rightmost(_G, _TARGET, max_depth=12, max_states=2000)
    tree_lm = e.build_parse_tree(_G, lm.trace)
    tree_rm = e.build_parse_tree(_G, rm.trace)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**From leftmost:**")
        st.plotly_chart(ptg.render_parse_tree_figure(tree_lm, height=320), use_container_width=True,
                         config={"displayModeBar": False}, key=f"{instance_id}_lm")
    with col2:
        st.markdown("**From rightmost:**")
        st.plotly_chart(ptg.render_parse_tree_figure(tree_rm, height=320), use_container_width=True,
                         config={"displayModeBar": False}, key=f"{instance_id}_rm")
    choice = st.radio("Are these two trees the SAME structure?", ["Same", "Different"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        actually_same = e.trees_structurally_equal(tree_lm, tree_rm)
        if (choice == "Same") == actually_same:
            _mark(instance_id)
            st.success("Correct - leftmost and rightmost derivations of the same string always build the same tree.")
        else:
            st.warning("Compare the actual shapes of the two trees above, not the derivation sequences.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed leftmost and rightmost derivations build the identical tree.")


def _render_synchronized_tree_scrub(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "scrub")
    st.markdown("#### 🎚️ Scrub the Leftmost Derivation, Watch the Tree")
    lm = e.derive_to_target_bounded(_G, _TARGET, max_depth=12, max_states=2000)
    tree = e.build_parse_tree(_G, lm.trace)
    step_idx = st.slider("Step:", 0, len(lm.trace.steps) - 1, 0, key=f"{instance_id}_step")
    step = lm.trace.steps[step_idx]
    st.markdown(f"Step {step_idx}: `{m.display_string(step.previous_form)}` → `{m.display_string(step.new_form)}` "
                f"via `{step.production.text()}`")
    st.plotly_chart(ptg.render_parse_tree_figure(tree), use_container_width=True,
                     config={"displayModeBar": False}, key=f"{instance_id}_tree")
    if st.button("Mark complete", key=f"{instance_id}_done"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Scrubbed through a derivation synchronized to one parse tree.")


def _render_why_same_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "whysame")
    st.markdown("#### 🤔 Why the Same Tree?")
    choice = st.radio(
        "Why do leftmost and rightmost derivations of the same string build the same tree?",
        ["Because leftmost/rightmost are just two different orders of applying the SAME set of production "
         "choices at the SAME structural positions - the order changes, the structure doesn't.",
         "They don't actually build the same tree - that was a coincidence for this example.",
         "Because this particular grammar is regular."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Because leftmost/rightmost are just two different orders"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Think about what leftmost/rightmost actually control: only the ORDER of expansion, never which productions are chosen.")
    if is_complete(instance_id):
        st.caption("✓ Explained WHY leftmost/rightmost never change tree structure by themselves.")


def _render_predict_next_expansion(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "predictnext")
    st.markdown("#### 🔮 Predict the Next Expansion")
    lm = e.derive_to_target_bounded(_G, _TARGET, max_depth=12, max_states=2000)
    partial_steps = lm.trace.steps[:2]
    partial_form = partial_steps[-1].new_form if partial_steps else lm.trace.start_form
    st.markdown(f"Partial leftmost derivation so far: `{m.display_string(partial_form)}`")
    idx = e.leftmost_index(_G, partial_form)
    guess = st.text_input("Under the LEFTMOST convention, which symbol gets expanded next?", key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        actual = partial_form[idx] if idx is not None else None
        if guess.strip() == actual:
            _mark(instance_id)
            st.success(f"Correct - `{actual}` is the leftmost nonterminal.")
        else:
            st.warning("Scan the form left to right for the FIRST nonterminal.")
    if is_complete(instance_id):
        st.caption("✓ Predicted the next expansion target under the leftmost convention.")
