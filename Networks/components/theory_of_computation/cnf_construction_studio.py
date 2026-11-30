"""Arc 11, Mission 11.4 ("Build the Normal Form") - dispatched by
config["mode"].

Chomsky Normal Form, taught through actual conversion: the 5 required
cases (terminal+nonterminal, long RHS, long RHS with terminals, epsilon,
unit/useless-first), the CNF Construction Studio workbench, a real
`is_cnf` checker, and the required tree-shape misconception repair
("CNF preserves the language, NOT necessarily the original parse-tree
shape"). Every claim here is backed by a real `toc_cfg_transform` call.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import parse_tree_graph as ptg
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_transform as t
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "cnf_construction_studio"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_BALANCED_PARENS


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "cnf_motivation")
    dispatch = {
        "cnf_motivation": _render_cnf_motivation,
        "cnf_definition": _render_cnf_definition,
        "cnf_case1_terminal_nonterminal": _render_case1,
        "cnf_case2_long_rhs": _render_case2,
        "cnf_case3_long_with_terminals": _render_case3,
        "cnf_case4_epsilon": _render_case4,
        "cnf_case5_unit_useless": _render_case5,
        "cnf_workbench_build": _render_workbench_build,
        "cnf_workbench_verify": _render_workbench_verify,
        "cnf_checker_practice": _render_checker_practice,
        "cnf_tree_comparison_intro": _render_tree_comparison_intro,
        "cnf_tree_comparison_misconception": _render_tree_comparison_misconception,
        "cnf_full_pipeline_walkthrough": _render_full_pipeline_walkthrough,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown cnf_construction_studio mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 11")
    renderer(config)


def _render_cnf_motivation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "motivation")
    st.markdown("#### 🎯 Why a Normal Form?")
    st.markdown("A grammar can be reshaped so that EVERY production has one of exactly two shapes: "
                "`A → BC` (two nonterminals) or `A → a` (one terminal). This restricted, predictable shape "
                "is what a systematic algorithm (coming in Mission 11.6) can rely on.")
    if st.button("I understand the motivation", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Motivated the need for a normal form.")


def _render_cnf_definition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "definition")
    st.markdown("#### 📖 The Exact CNF Convention Used in This Course")
    st.markdown("- `A → B C` (exactly two nonterminals)")
    st.markdown("- `A → a` (exactly one terminal)")
    st.markdown("- `S → ε` (ONLY the start symbol, ONLY if ε is in the language, and ONLY if S never appears on any right-hand side)")
    choice = st.radio("Is `A → a B` allowed in this course's CNF?", ["Yes", "No"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "No":
            _mark(instance_id)
            st.success("Correct - mixing a terminal and a nonterminal in a two-symbol RHS is not CNF.")
        else:
            st.warning("Re-read the definition: a two-symbol RHS must be TWO NONTERMINALS.")
    if is_complete(instance_id):
        st.caption("✓ Learned this course's exact CNF convention.")


def _render_case1(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "case1")
    st.markdown("#### 1️⃣ Case: Terminal + Nonterminal")
    st.markdown("`A → aB` mixes a terminal and a nonterminal. Fix it by isolating the terminal:")
    helper_name = st.text_input("Name a helper nonterminal for 'a' (any name is fine):", value="X", key=f"{instance_id}_name")
    if st.button("Apply transformation", key=f"{instance_id}_apply"):
        g = m.build_grammar(["A", "B"], ["a"], [("A", ["a", "B"])], "A")[0]
        new_g, origins = t.isolate_terminals(g)
        ok, viol = t.is_cnf(new_g)
        st.markdown("Result: " + " · ".join(f"`{p.text()}`" for p in new_g.productions))
        if ok:
            _mark(instance_id)
            st.success(f"Correct shape (your name '{helper_name}' would work just as well as the engine's own helper name - CNF doesn't require exact naming).")
        else:
            st.warning(f"Not yet CNF: {viol}")
    if is_complete(instance_id):
        st.caption("✓ Isolated a terminal from a mixed right-hand side.")


def _render_case2(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "case2")
    st.markdown("#### 2️⃣ Case: Long RHS (All Nonterminals)")
    st.markdown("`A → BCD` has three nonterminals - too long for CNF. Binarize it:")
    if st.button("Apply binarization", key=f"{instance_id}_apply"):
        g = m.build_grammar(["A", "B", "C", "D"], [], [("A", ["B", "C", "D"])], "A")[0]
        new_g, origins = t.binarize(g)
        ok, viol = t.is_cnf(new_g)
        st.markdown("Result: " + " · ".join(f"`{p.text()}`" for p in new_g.productions))
        if ok:
            _mark(instance_id)
            st.success("Correct - every production now has at most two symbols.")
        else:
            st.warning(f"Not yet CNF: {viol}")
    if is_complete(instance_id):
        st.caption("✓ Binarized a long right-hand side.")


def _render_case3(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "case3")
    st.markdown("#### 3️⃣ Case: Long RHS With Terminals")
    st.markdown("`A → aBcD` mixes terminals into a long right-hand side. Isolate, THEN binarize:")
    if st.button("Apply full conversion", key=f"{instance_id}_apply"):
        g = m.build_grammar(["A", "B", "D"], ["a", "c"], [("A", ["a", "B", "c", "D"])], "A")[0]
        g2, _ = t.isolate_terminals(g)
        g3, _ = t.binarize(g2)
        ok, viol = t.is_cnf(g3)
        st.markdown("Result: " + " · ".join(f"`{p.text()}`" for p in g3.productions))
        if ok:
            _mark(instance_id)
            st.success("Correct - terminal isolation ran first, then binarization.")
        else:
            st.warning(f"Not yet CNF: {viol}")
    if is_complete(instance_id):
        st.caption("✓ Combined terminal isolation and binarization for a mixed long RHS.")


def _render_case4(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "case4")
    st.markdown("#### 4️⃣ Case: Epsilon")
    st.markdown("If ε is in the language, the ORIGINAL start symbol can't simply keep its own epsilon production "
                "if it might also appear on some right-hand side later. This course's fix: always introduce a "
                "FRESH start symbol `S0 → S` first, so the original S can safely appear anywhere.")
    choice = st.radio("Why introduce a new start symbol before epsilon-elimination?",
                       ["To make the grammar longer for no reason.",
                        "So the CNF epsilon exception (only S, and S never on any RHS) can be satisfied safely, "
                        "even if the original start symbol appears elsewhere."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("So the CNF epsilon exception"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Think about what CNF's epsilon exception actually requires.")
    if is_complete(instance_id):
        st.caption("✓ Understood why epsilon requires special start-symbol treatment.")


def _render_case5(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "case5")
    st.markdown("#### 5️⃣ Case: Why Simplify First?")
    g = m.build_grammar(["S", "A", "U"], ["a"], [("S", ["A"]), ("A", ["a"]), ("U", ["a"])], "S")[0]
    st.markdown("Grammar: " + " · ".join(f"`{p.text()}`" for p in g.productions))
    choice = st.radio(
        "If we binarized/isolated terminals WITHOUT first removing S → A (a unit production) and U (useless), what would happen?",
        ["Nothing bad - CNF conversion works fine either way.",
         "The unit production S → A would survive unresolved (CNF forbids single-nonterminal RHSs), "
         "and the useless symbol U would be converted for no reason."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("The unit production"):
            _mark(instance_id)
            st.success("Correct - this is exactly why the CNF pipeline simplifies BEFORE binarizing.")
        else:
            st.warning("Recall CNF's own definition: is a lone nonterminal RHS ever valid?")
    if is_complete(instance_id):
        st.caption("✓ Understood why simplification must precede binary normalization.")


def _cnf_workbench_state(instance_id: str) -> dict[str, Any]:
    state = _state(instance_id)
    if "grammar" not in state:
        state["grammar"] = m.build_grammar(["A", "B", "C"], ["a"], [("A", ["a", "B", "C"])], "A")[0]
    return state


def _render_workbench_build(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "wbbuild")
    st.markdown("#### 🏗️ CNF Construction Studio")
    state = _cnf_workbench_state(instance_id)
    g = state["grammar"]
    st.markdown("Current grammar: " + " · ".join(f"`{p.text()}`" for p in g.productions))
    ok, viol = t.is_cnf(g)
    if not ok:
        st.warning("Not yet CNF: " + "; ".join(viol))
        col1, col2 = st.columns(2)
        if col1.button("Isolate terminals", key=f"{instance_id}_isolate"):
            state["grammar"], _ = t.isolate_terminals(g)
            st.rerun()
        if col2.button("Binarize", key=f"{instance_id}_binarize"):
            state["grammar"], _ = t.binarize(g)
            st.rerun()
    else:
        st.success("This grammar is now in CNF.")
        _mark(instance_id)
    if st.button("Restart", key=f"{instance_id}_restart"):
        state["grammar"] = m.build_grammar(["A", "B", "C"], ["a"], [("A", ["a", "B", "C"])], "A")[0]
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Built a CNF grammar yourself using structured transformation controls.")


def _render_workbench_verify(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "wbverify")
    st.markdown("#### ✅ Verify Your CNF Construction")
    state = _cnf_workbench_state(instance_id)
    g = state["grammar"]
    st.markdown("Your current grammar: " + " · ".join(f"`{p.text()}`" for p in g.productions))
    if st.button("Run is_cnf() check", key=f"{instance_id}_check"):
        ok, viol = t.is_cnf(g)
        if ok:
            _mark(instance_id)
            case_file.set_arc11_cnf_grammar(_CASE.id, len(g.productions), len(g.nonterminals))
            st.success("Confirmed - is_cnf() reports this grammar is valid CNF.")
        else:
            st.warning("Not CNF yet: " + "; ".join(viol) + " - go back to the previous stage and keep transforming.")
    if is_complete(instance_id):
        st.caption("✓ Verified a constructed grammar against the real is_cnf() checker.")


def _render_checker_practice(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "checkerpractice")
    st.markdown("#### 🔬 Classify These Productions")
    items = [("A → BC", True), ("A → a", True), ("A → aB", False), ("A → ABC", False), ("A → B", False)]
    answers = {}
    for i, (text, _) in enumerate(items):
        answers[text] = st.radio(f"`{text}`:", ["Valid CNF", "Not valid CNF"], key=f"{instance_id}_{i}", index=None)
    if st.button("Check", key=f"{instance_id}_check") and all(answers.values()):
        correct = all((answers[text] == "Valid CNF") == expected for text, expected in items)
        if correct:
            _mark(instance_id)
            st.success("All correct.")
        else:
            st.warning("Re-check each production against the exact CNF shape rules.")
    if is_complete(instance_id):
        st.caption("✓ Classified productions as valid/invalid CNF.")


def _reference_original_and_cnf_trees():
    g = m.GRAMMAR_ANBN
    grow = next(p for p in g.productions_for("S") if p.rhs == ("0", "S", "1"))
    stop = next(p for p in g.productions_for("S") if p.is_epsilon())
    trace = e.derive_leftmost(g, [grow, stop])
    original_tree = e.build_parse_tree(g, trace)

    hist = t.convert_to_cnf(g)
    cnf_grammar = hist.final().grammar
    # derive the SAME string ("01") in the CNF grammar via a leftmost derivation
    result = e.derive_to_target_bounded(cnf_grammar, ("0", "1"), max_depth=10, max_states=500)
    cnf_tree = e.build_parse_tree(cnf_grammar, result.trace) if result.trace else None
    return original_tree, cnf_tree


def _render_tree_comparison_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "treeintro")
    st.markdown("#### 🌳 Same String, Different Tree Shape")
    original_tree, cnf_tree = _reference_original_and_cnf_trees()
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Original grammar's tree for `01`:**")
        if original_tree:
            st.plotly_chart(ptg.render_parse_tree_figure(original_tree, height=300), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_orig")
    with col2:
        st.markdown("**CNF grammar's tree for `01`:**")
        if cnf_tree:
            st.plotly_chart(ptg.render_parse_tree_figure(cnf_tree, height=300), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_cnf")
    if st.button("I see both trees", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Compared the original and CNF-structured trees for the same string.")


def _render_tree_comparison_misconception(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "treemisconception")
    st.markdown("#### ⚠️ Does CNF Preserve the Parse Tree's Shape?")
    choice = st.radio("CNF conversion preserves the exact shape of the original parse tree:", ["True", "False"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "False":
            _mark(instance_id)
            st.success("Correct - CNF preserves the LANGUAGE, never the exact tree shape. Helper variables add real structural scaffolding.")
        else:
            st.warning("Look back at the two trees from the previous stage - are they the same shape?")
    if is_complete(instance_id):
        st.caption("✓ Refuted 'CNF preserves the exact parse tree.'")


def _render_full_pipeline_walkthrough(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "pipelinewalk")
    st.markdown("#### 🔄 The Full CNF Pipeline, Step by Step")
    hist = t.convert_to_cnf(m.GRAMMAR_BALANCED_PARENS)
    for i, state in enumerate(hist.states):
        st.markdown(f"**Step {i}: {state.transformation_type.value}**")
        st.caption(state.explanation)
        st.code("\n".join(p.text() for p in state.grammar.productions), language=None)
    final_ok, _ = t.is_cnf(hist.final().grammar)
    if st.button("I've walked through the full pipeline", key=f"{instance_id}_ack") and final_ok:
        _mark(instance_id)
        case_file.record_arc11_transformation_step(_CASE.id, "convert_to_cnf", "Walked through the full CNF pipeline on balanced parentheses.")
    if is_complete(instance_id):
        st.caption("✓ Walked through every step of a real CNF conversion pipeline.")
