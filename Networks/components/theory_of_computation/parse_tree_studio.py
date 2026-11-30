"""Arc 10, Mission 10.4 ("One String, One Structure") - dispatched by
config["mode"].

Parse trees as the structural representation of a derivation. Every
tree here is built via `toc_cfg_engine.build_parse_tree` and rendered
via `parse_tree_graph.render_parse_tree_figure` - the actual semantic
object, never an independently hand-drawn diagram. The centerpiece
stage (`same_choices_different_order`) is the direct, hands-on
demonstration of this arc's core guardrail: the SAME underlying
production choices, applied in a DIFFERENT temporal order, build the
identical tree.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import parse_tree_graph as ptg
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m

_NAMESPACE = "parse_tree_studio"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_G = m.GRAMMAR_ANBN
_S_GROW = next(p for p in _G.productions_for("S") if p.rhs == ("0", "S", "1"))
_S_STOP = next(p for p in _G.productions_for("S") if p.is_epsilon())
_BP = m.GRAMMAR_BALANCED_PARENS
_BP_GROW = next(p for p in _BP.productions_for("S") if p.rhs == ("(", "S", ")", "S"))
_BP_STOP = next(p for p in _BP.productions_for("S") if p.is_epsilon())


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {"choices": []})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "from_derivation_to_tree")
    dispatch = {
        "from_derivation_to_tree": _render_from_derivation_to_tree,
        "tree_anatomy": _render_tree_anatomy,
        "yield_definition": _render_yield_definition,
        "identify_leaf_and_production": _render_identify_leaf_and_production,
        "build_your_own_tree": _render_build_your_own_tree,
        "same_choices_different_order": _render_same_choices_different_order,
        "tree_vs_derivation_distinction": _render_tree_vs_derivation_distinction,
        "epsilon_leaf": _render_epsilon_leaf,
        "multi_nonterminal_branch": _render_multi_nonterminal_branch,
        "read_productions_from_tree": _render_read_productions_from_tree,
        "yield_independent_check": _render_yield_independent_check,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown parse_tree_studio mode: '{mode}'")
        return
    renderer(config)


def _reference_tree():
    trace = e.derive_leftmost(_G, [_S_GROW, _S_GROW, _S_STOP])
    return e.build_parse_tree(_G, trace), trace


def _render_from_derivation_to_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "fromderiv")
    st.markdown("#### 🌳 From Derivation to Tree")
    tree, trace = _reference_tree()
    st.markdown(f"Completed derivation: `S ⇒* {m.display_string(trace.final_form())}`")
    st.markdown("The SAME derivation, shown as a tree:")
    fig = ptg.render_parse_tree_figure(tree)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
    if st.button("I see how the tree represents the derivation", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Connected a real derivation to its real parse tree.")


def _render_tree_anatomy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "anatomy")
    st.markdown("#### 🔬 Tree Anatomy")
    tree, _ = _reference_tree()
    fig = ptg.render_parse_tree_figure(tree)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
    st.caption("Circles = nonterminals; rectangles = terminals.")
    choice = st.radio("What shape marks a TERMINAL node?", ["Circle", "Rectangle"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "Rectangle":
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("Terminals are rectangles; nonterminals are circles.")
    if is_complete(instance_id):
        st.caption("✓ Identified terminal vs nonterminal nodes by shape.")


def _render_yield_definition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "yielddef")
    st.markdown("#### 📤 The Yield")
    tree, _ = _reference_tree()
    fig = ptg.render_parse_tree_figure(tree)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
    st.markdown("The **yield** is the left-to-right sequence of terminal leaves.")
    guess = st.text_input("What is this tree's yield?", key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        actual = e.parse_tree_yield(tree)
        if guess.strip() == actual:
            _mark(instance_id)
            st.success(f"Correct - the yield is `{actual}`.")
        else:
            st.warning("Read the terminal leaves left to right, skipping epsilon leaves.")
    if is_complete(instance_id):
        st.caption("✓ Computed a tree's yield.")


def _render_identify_leaf_and_production(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "identifyleaf")
    st.markdown("#### 🔗 Terminal, Leaf, Production")
    tree, _ = _reference_tree()
    leaves = ptg.leaves_left_to_right(tree)
    non_eps_leaves = [l for l in leaves if not l.is_epsilon_leaf]
    fig = ptg.render_parse_tree_figure(tree, highlight_node_ids=frozenset({non_eps_leaves[0].node_id}))
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
    st.markdown(f"The highlighted leaf is the FIRST terminal in the yield: `{non_eps_leaves[0].symbol}`.")
    choice = st.radio("Which production created this leaf's parent?",
                       [p.text() for p in _G.productions], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == _S_GROW.text():
            _mark(instance_id)
            st.success("Correct - S → 0 S 1 is what placed this leaf.")
        else:
            st.warning("Trace back from the highlighted leaf to its immediate parent's production.")
    if is_complete(instance_id):
        st.caption("✓ Connected a specific leaf to the production that placed it, via a stable node id.")


def _render_build_your_own_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "buildtree")
    st.markdown("#### 🏗️ Build Your Own Tree")
    state = _state(instance_id)
    trace = e.derive_leftmost(_G, state["choices"])
    form = trace.final_form()
    idx = e.leftmost_index(_G, form)
    if trace.steps:
        partial_tree_ok = all(m.display_string(s.new_form) for s in trace.steps)
    if idx is not None:
        options = _G.productions_for(form[idx])
        choice = st.radio("Apply a production:", options, format_func=lambda p: p.text(), key=f"{instance_id}_choice")
        if st.button("Apply", key=f"{instance_id}_apply"):
            state["choices"].append(choice)
            st.rerun()
        st.markdown(f"Current form: `{m.display_string(form)}`")
    else:
        tree = e.build_parse_tree(_G, trace)
        fig = ptg.render_parse_tree_figure(tree)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
        st.success(f"Your tree is complete - yield `{e.parse_tree_yield(tree)}`.")
        if st.button("Mark complete", key=f"{instance_id}_done"):
            _mark(instance_id)
    if st.button("Restart", key=f"{instance_id}_restart"):
        state["choices"] = []
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Built your own tree, one real derivation step at a time.")


def _render_same_choices_different_order(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "sameorder")
    st.markdown("#### 🔄 Same Choices, Different Order")
    st.markdown("Using `S → (S)S | ε`: the SAME two choices (both inner S's expand to ε) applied in two different orders.")
    order1 = e.derive_at_positions(_BP, [(0, _BP_GROW), (1, _BP_STOP), (2, _BP_STOP)])
    order2 = e.derive_at_positions(_BP, [(0, _BP_GROW), (3, _BP_STOP), (1, _BP_STOP)])
    tree1 = e.build_parse_tree(_BP, order1)
    tree2 = e.build_parse_tree(_BP, order2)
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Order 1** (left nonterminal expanded first):")
        st.plotly_chart(ptg.render_parse_tree_figure(tree1, height=320), use_container_width=True,
                         config={"displayModeBar": False}, key=f"{instance_id}_t1")
    with col2:
        st.markdown("**Order 2** (right nonterminal expanded first):")
        st.plotly_chart(ptg.render_parse_tree_figure(tree2, height=320), use_container_width=True,
                         config={"displayModeBar": False}, key=f"{instance_id}_t2")
    choice = st.radio("Are these two trees the SAME structure, or DIFFERENT structures?",
                       ["Same structure", "Different structures"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        actually_same = e.trees_structurally_equal(tree1, tree2)
        guessed_same = choice == "Same structure"
        if guessed_same == actually_same:
            _mark(instance_id)
            st.success("Correct - different derivation ORDER, but the identical tree STRUCTURE. This is not ambiguity.")
        else:
            st.warning("Compare the actual shapes, not the order the choices were applied in.")
    if is_complete(instance_id):
        st.caption("✓ Directly verified: different derivation order, same tree.")


def _render_tree_vs_derivation_distinction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "treevsderiv")
    st.markdown("#### 🆚 Tree vs Derivation")
    choice = st.radio(
        "Which statement is correct?",
        ["A derivation is a STEP-BY-STEP SEQUENCE; a tree is a STRUCTURE - two different derivation sequences can produce the same tree.",
         "A derivation and a tree are exactly the same object with two names."],
        key=f"{instance_id}_choice", index=None,
    )
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("A derivation is a STEP-BY-STEP"):
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning("A derivation records an ORDER of steps; a tree records only the resulting STRUCTURE.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished a derivation (sequence) from a parse tree (structure).")


def _render_epsilon_leaf(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "epsleaf")
    st.markdown("#### ε Explicit Leaf")
    tree, _ = _reference_tree()
    fig = ptg.render_parse_tree_figure(tree)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
    st.markdown("Find the leaf labeled `ε` - it marks a branch that produced NOTHING, but it is still a real, visible node.")
    if st.button("I found the ε leaf", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Located the explicit ε leaf in a real tree.")


def _render_multi_nonterminal_branch(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "multibranch")
    st.markdown("#### 🌿 Genuine Branching")
    trace = e.derive_leftmost(_BP, [_BP_GROW, _BP_STOP, _BP_STOP])
    tree = e.build_parse_tree(_BP, trace)
    fig = ptg.render_parse_tree_figure(tree)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
    st.markdown("This tree's root has children from `S → ( S ) S` - unlike Arc 5's derivation trees "
                "(at most 2 children ever), a general CFG's productions can branch into any number of children.")
    choice = st.number_input("How many children does the root have?", min_value=0, max_value=10, step=1, key=f"{instance_id}_n")
    if st.button("Check", key=f"{instance_id}_check"):
        if choice == len(tree.root.children):
            _mark(instance_id)
            st.success(f"Correct - {len(tree.root.children)} children.")
        else:
            st.warning("Count the direct children of the root node in the figure above.")
    if is_complete(instance_id):
        st.caption("✓ Inspected genuine multi-way branching from a multi-symbol RHS.")


def _render_read_productions_from_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "readprods")
    st.markdown("#### 📖 Reading Productions Back Out")
    tree, _ = _reference_tree()
    fig = ptg.render_parse_tree_figure(tree, highlight_node_ids=frozenset({tree.root.node_id}))
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
    choice = st.radio("Which production was used to expand the (highlighted) ROOT node?",
                       [p.text() for p in _G.productions], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        actual = tree.root.production_used.text() if tree.root.production_used else None
        if choice == actual:
            _mark(instance_id)
            st.success(f"Correct - `{actual}`, recorded directly on the node's `production_used` field.")
        else:
            st.warning("Look at the root's own children to infer which production was applied.")
    if is_complete(instance_id):
        st.caption("✓ Read a production choice directly from the tree's own recorded structure.")


def _render_yield_independent_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "yieldcheck")
    st.markdown("#### ✅ Independent Yield Check")
    trace = e.derive_leftmost(_BP, [_BP_GROW, _BP_GROW, _BP_STOP, _BP_STOP, _BP_STOP])
    tree = e.build_parse_tree(_BP, trace)
    fig = ptg.render_parse_tree_figure(tree)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
    guess = st.text_input("What string does this tree's yield spell out?", key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        actual = e.parse_tree_yield(tree)
        if guess.strip() == actual:
            _mark(instance_id)
            st.success(f"Correct - `{actual}`.")
        else:
            st.warning("Trace the terminal leaves left to right in the figure.")
    if is_complete(instance_id):
        st.caption("✓ Independently verified yield(tree) against a fresh tree structure.")
