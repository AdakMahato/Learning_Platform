"""Arc 5 TOC-5.1 ("A Language in Symbols") + TOC-5.2 ("Read the Pattern")
+ Sandbox Regex Workshop - one shared component, many modes, exactly the
economical "one component, several modes" pattern Arc 3/4 established
(synchronized_machine_view.py, nfa_synchronized_view.py) rather than a
pile of one-off widgets (CLAUDE.md's non-negotiable).

Every mode below shares the same underlying model (toc_regex_model) and
the same tree renderer (regex_tree_graph) - the model is the source of
truth, the UI only ever displays it (spec S88).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import regex_tree_graph as rtg
from components.theory_of_computation import toc_regex_model as r

_NAMESPACE = "toc_regex_workbench"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "literal")
    dispatch = {
        "literal": _render_literal, "alternation": _render_alternation, "concatenation": _render_concatenation,
        "star": _render_star, "epsilon_zero_reps": _render_epsilon_zero_reps,
        "language_description": _render_language_description,
        "precedence": _render_precedence, "syntax_tree": _render_syntax_tree,
        "tester": _render_tester, "sampling": _render_sampling, "construction": _render_construction,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown regex_workbench mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _tree_and_hover(expr: str, key: str, selected_path: tuple[int, ...] | None = None):
    node = r.parse(expr)
    tree = rtg.ast_to_tree(node)
    fig = rtg.render_regex_tree_figure(tree, selected_path=selected_path)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=key)
    return node, tree


def _test_box(node: "r.Node", instance_id: str, key_suffix: str, options: list[str]) -> None:
    choice = st.selectbox("Test a string:", options, key=f"{instance_id}_{key_suffix}_input", format_func=lambda w: w or "ε")
    if st.button("Check", key=f"{instance_id}_{key_suffix}_check"):
        if r.matches(node, choice):
            st.success(f"`{choice or 'ε'}` → **MATCH**")
        else:
            st.error(f"`{choice or 'ε'}` → **NO MATCH**")
            st.caption(r.explain_mismatch(node, choice))
        _mark(instance_id)


# --- TOC-5.1 stages ----------------------------------------------------


def _render_literal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    symbol = config.get("symbol", "a")
    st.markdown("#### 🔤 A Single Symbol as a Rule")
    st.markdown(f"The regular expression `{symbol}` denotes the language **{{{symbol}}}** - exactly one string, of length one.")
    node = r.parse(symbol)
    _test_box(node, instance_id, "literal", [symbol, "", symbol * 2, "b" if symbol != "b" else "a"])
    if is_complete(instance_id):
        st.caption("✓ Tested a literal-symbol expression.")


def _render_alternation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    expr = config.get("expr", "a|b")
    st.markdown("#### 🔀 Alternation — \"this OR that\"")
    st.markdown(f"`{expr}` means: a string matches if it is EITHER the left side OR the right side.")
    node, _ = _tree_and_hover(expr, f"{instance_id}_tree")
    _test_box(node, instance_id, "alt", ["a", "b", "ab", ""])
    if is_complete(instance_id):
        st.caption("✓ Explored alternation.")


def _render_concatenation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    expr = config.get("expr", "ab")
    st.markdown("#### ➕ Concatenation — one thing right after another")
    st.markdown(f"`{expr}` means: match the left part, then immediately the right part, with nothing in between.")
    node, _ = _tree_and_hover(expr, f"{instance_id}_tree")
    _test_box(node, instance_id, "concat", ["ab", "a", "ba", "abab"])
    if is_complete(instance_id):
        st.caption("✓ Explored concatenation.")


def _render_star(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    expr = config.get("expr", "a*")
    st.markdown("#### 🔁 Kleene Star — zero or more repetitions")
    st.markdown(f"`{expr}` means: ZERO or more repetitions of what `*` is attached to - not \"one or more.\"")
    node, _ = _tree_and_hover(expr, f"{instance_id}_tree")
    _test_box(node, instance_id, "star", ["", "a", "aa", "aaaa", "b"])
    st.info("Try testing the empty string `ε` above - zero repetitions is still a valid repetition count.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed star means zero-or-more.")


def _render_epsilon_zero_reps(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    expr = config.get("expr", "a*")
    st.markdown("#### ε — What Zero Repetitions Actually Produces")
    st.markdown(
        f"Since `{expr}` allows zero repetitions, and zero copies of anything concatenated together is the empty "
        f"string, **ε must belong to L({expr})**. This is not a special exception - it falls directly out of what "
        "\"zero or more\" means."
    )
    node = r.parse(expr)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**ε ∈ L({expr})?**")
        if st.button("Check", key=f"{instance_id}_eps_check"):
            result = r.matches(node, "")
            st.success("Yes - ε matches.") if result else st.error("No.")
            _mark(instance_id)
    with col2:
        st.markdown(f"**ε ∈ L({r.EMPTY_SET})?**")
        empty_node = r.parse(r.EMPTY_SET)
        st.caption("The empty LANGUAGE ∅ contains no strings at all - not even ε.")
        st.write("ε ∈ ∅ is", "**True**" if r.matches(empty_node, "") else "**False**")
    if is_complete(instance_id):
        st.caption("✓ Distinguished ε (a string) from ∅ (a language with no strings).")


def _render_language_description(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    expr = config.get("expr", "(0|1)*1")
    alphabet = config.get("alphabet", ["0", "1"])
    st.markdown("#### 📖 Regex as a Language Description")
    st.markdown(f"Expression: `{expr}`")
    node, _ = _tree_and_hover(expr, f"{instance_id}_tree")
    samples = r.bounded_samples(node, alphabet, max_length=5, max_count=8)
    st.markdown(f"**Bounded samples (not the whole language):** {', '.join(f'`{s or chr(0x3b5)}`' for s in samples)}")
    st.caption("These are evidence of what the expression matches, not a complete list - Arc 1's evidence-vs-proof distinction still applies here.")
    guess = st.text_input("In your own words, what language does this expression denote?", key=f"{instance_id}_guess")
    if st.button("Reveal the intended description", key=f"{instance_id}_reveal") :
        st.info(r.LANGUAGE_DESCRIPTIONS.get(expr, r.describe(node)))
        if guess.strip():
            _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Connected a regex to a plain-language description.")


# --- TOC-5.2 stages ------------------------------------------------------


_PRECEDENCE_PAIRS = [
    ("ab|c", "a(b|c)", ["ab", "c", "ac", "bc"]),
    ("ab*", "(ab)*", ["a", "abb", "ab", "abab"]),
]


def _render_precedence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    pair_index = config.get("pair_index", 0)
    left_expr, right_expr, tests = _PRECEDENCE_PAIRS[pair_index]
    st.markdown("#### ⚖️ Precedence — Why These Two Expressions Differ")
    st.markdown("Star binds tightest, then concatenation, then alternation (loosest). Compare these two side by side:")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**`{left_expr}`** (no grouping)")
        node_l, _ = _tree_and_hover(left_expr, f"{instance_id}_treeL")
    with col2:
        st.markdown(f"**`{right_expr}`** (explicit grouping)")
        node_r, _ = _tree_and_hover(right_expr, f"{instance_id}_treeR")
    st.markdown("**Predict, then check:** for each test string, does it match the LEFT expression, the RIGHT, both, or neither?")
    rows = []
    for w in tests:
        rows.append((w, r.matches(node_l, w), r.matches(node_r, w)))
    if st.button("Reveal actual results", key=f"{instance_id}_reveal"):
        for w, ml, mr in rows:
            st.markdown(f"`{w}` → left: {'✅' if ml else '❌'} · right: {'✅' if mr else '❌'}")
        st.caption(f"`{left_expr}` parses as `({r.to_text(node_l)})` under this course's precedence rules - it is NOT the same tree as `{right_expr}`.")
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Confirmed precedence changes which strings match.")


def _render_syntax_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    expr = config.get("expr", "(a|b)*c")
    st.markdown("#### 🌳 Syntax Tree — Structure Made Visible")
    st.markdown(f"Expression: `{expr}`")
    node = r.parse(expr)
    tree = rtg.ast_to_tree(node)
    all_paths = [n["path"] for n in rtg.flatten_tree(tree)]
    labels = [rtg.node_at_path(tree, p)["label"] for p in all_paths]
    path_choice = st.selectbox(
        "Select a syntax-tree node to inspect:", list(range(len(all_paths))),
        format_func=lambda i: labels[i], key=f"{instance_id}_node_select",
    )
    selected_path = all_paths[path_choice]
    fig = rtg.render_regex_tree_figure(tree, selected_path=selected_path)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
    selected = rtg.node_at_path(tree, selected_path)
    with st.container(border=True):
        st.markdown(f"**Operator/operand:** {selected['label']}")
        st.markdown(f"**Plain-language meaning:** {r.describe(selected['node'])}")
        sub_samples = r.bounded_samples(selected["node"], config.get("alphabet", ["a", "b", "c"]), max_length=4, max_count=6)
        st.caption(f"Bounded example strings at this subexpression: {', '.join(f'`{s or chr(0x3b5)}`' for s in sub_samples)}")
    _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected the syntax tree node by node.")


def _render_tester(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    expr = config.get("expr", "a(b|c)*")
    options = config.get("input_options", ["abcb", "abb", "a", "abbc", "ac", "b"])
    st.markdown("#### 🧪 Regex Tester")
    st.markdown(f"Expression: `{expr}`")
    node, _ = _tree_and_hover(expr, f"{instance_id}_tree")
    _test_box(node, instance_id, "tester", options)
    if is_complete(instance_id):
        st.caption("✓ Used the tester with a structural explanation, not a bare pass/fail.")


def _render_sampling(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    expr = config.get("expr", "a*")
    alphabet = config.get("alphabet", ["a", "b"])
    st.markdown("#### 🎲 Bounded Language Sampling")
    st.markdown(f"Expression: `{expr}`")
    node = r.parse(expr)
    max_len = st.slider("Sample up to length:", 1, 8, 4, key=f"{instance_id}_maxlen")
    if st.button("Generate bounded samples", key=f"{instance_id}_gen"):
        samples = r.bounded_samples(node, alphabet, max_length=max_len, max_count=15)
        st.code("\n".join(s or "ε" for s in samples) or "(no matches at this bound)", language=None)
        st.warning("These are bounded samples, not a complete enumeration of the language - a longer string could still match even if not shown here.")
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Generated bounded samples and saw the explicit boundedness caveat.")


def _construction_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_construction", {}).setdefault(instance_id, {"text": ""})


def _render_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    alphabet = config.get("alphabet", ["a", "b"])
    state = _construction_state(instance_id)
    st.markdown("#### 🏗️ Regex Construction Workbench")
    st.markdown(f"Build an expression over Σ = {{{', '.join(alphabet)}}} using the palette below, or type directly.")
    cols = st.columns(len(alphabet) + 4)
    for i, sym in enumerate(alphabet):
        if cols[i].button(sym, key=f"{instance_id}_ins_{sym}"):
            state["text"] += sym
    if cols[len(alphabet)].button("|", key=f"{instance_id}_ins_union"):
        state["text"] += "|"
    if cols[len(alphabet) + 1].button("*", key=f"{instance_id}_ins_star"):
        state["text"] += "*"
    if cols[len(alphabet) + 2].button("(", key=f"{instance_id}_ins_open"):
        state["text"] += "("
    if cols[len(alphabet) + 3].button(")", key=f"{instance_id}_ins_close"):
        state["text"] += ")"

    text = st.text_input("Expression:", value=state["text"], key=f"{instance_id}_text")
    state["text"] = text
    col_a, col_b = st.columns(2)
    if col_a.button("Clear", key=f"{instance_id}_clear"):
        state["text"] = ""
        st.rerun()

    node, err = r.try_parse(text) if text.strip() else (None, None)
    if err is not None:
        st.error(f"Position {err.position}: {err.message}")
    elif node is not None:
        tree = rtg.ast_to_tree(node)
        fig = rtg.render_regex_tree_figure(tree)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
        test_input = st.text_input("Test a string against your expression:", key=f"{instance_id}_test")
        if st.button("Check", key=f"{instance_id}_check") and test_input is not None:
            if r.matches(node, test_input):
                st.success(f"`{test_input or 'ε'}` → MATCH")
            else:
                st.error(f"`{test_input or 'ε'}` → NO MATCH")
                st.caption(r.explain_mismatch(node, test_input))
            _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Built and tested your own regular expression.")
