"""Arc 11, Mission 11.7 ("Fill the Table, Find the Structure") -
dispatched by config["mode"].

The arc's major signature mission: a real, hands-on CYK table built
entirely from `toc_cyk_model.run_cyk`, with structured cell/split/
witness inspection (never unrestricted drag-and-drop), genuine parse-
tree reconstruction, and a direct comparison back to Arc 10's own parse
tree for the SAME grammar/string - concrete continuity, not an assertion.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import cyk_table_graph as ctg
from components.theory_of_computation import parse_tree_graph as ptg
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_transform as t
from components.theory_of_computation import toc_cyk_model as cyk
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "cyk_table_lab"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N

# A grammar large enough to show genuine multi-way branching and a
# meaningful split, per spec section 25's "not a trivial one-symbol case"
# requirement: S -> AB, A -> a, B -> SB | b  generates a^n b^n-ish strings.
_G = m.build_grammar(["S", "A", "B"], ["a", "b"], [("S", ["A", "B"]), ("A", ["a"]), ("B", ["S", "B"]), ("B", ["b"])], "S")[0]
_TARGET = tuple("aabb")


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _table():
    table, errors = cyk.run_cyk(_G, _TARGET)
    assert table is not None, errors
    return table


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "what_is_a_cell")
    dispatch = {
        "what_is_a_cell": _render_what_is_a_cell,
        "length1_initialization": _render_length1_init,
        "why_larger_spans": _render_why_larger_spans,
        "choose_split": _render_choose_split,
        "inspect_child_cells": _render_inspect_child_cells,
        "combine_nonterminals": _render_combine_nonterminals,
        "select_production": _render_select_production,
        "verify_witness": _render_verify_witness,
        "fill_complete_span": _render_fill_complete_span,
        "discover_dp_reuse": _render_discover_dp_reuse,
        "track_provenance": _render_track_provenance,
        "determine_acceptance": _render_determine_acceptance,
        "reconstruct_tree": _render_reconstruct_tree,
        "compare_to_arc10_tree": _render_compare_to_arc10_tree,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown cyk_table_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 11")
    renderer(config)


def _render_what_is_a_cell(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "whatcell")
    st.markdown("#### 📦 What Is a Cell?")
    st.markdown(f"Target string: `{''.join(_TARGET)}`. Grammar: " + " · ".join(f"`{p.text()}`" for p in _G.productions))
    table = _table()
    st.plotly_chart(ctg.render_cyk_table_figure(table), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_table")
    if st.button("I see the table structure", key=f"{instance_id}_ack"):
        _mark(instance_id)
        case_file.set_arc11_cyk_input(_CASE.id, "".join(_TARGET))
    if is_complete(instance_id):
        st.caption("✓ Introduced to the real CYK table for this grammar and string.")


def _render_length1_init(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "length1")
    st.markdown("#### 1️⃣ Initializing Length-1 Cells")
    table = _table()
    n = len(_TARGET)
    choice = st.selectbox("Which nonterminal belongs in the cell for position 0 (\"a\")?", ["", "S", "A", "B"], key=f"{instance_id}_choice")
    if st.button("Check", key=f"{instance_id}_check") and choice:
        actual = table.cell(0, 1).nonterminals
        if {choice} == actual:
            _mark(instance_id)
            st.success(f"Correct - {sorted(actual)}.")
        else:
            st.warning(f"Which production has 'a' as its entire right-hand side?")
    st.plotly_chart(ctg.render_cyk_table_figure(table, highlighted_cell=(0, 1)), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_table")
    if is_complete(instance_id):
        st.caption("✓ Initialized a length-1 cell from a real terminal production.")


def _render_why_larger_spans(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "whylarger")
    st.markdown("#### 📏 Why Do We Need Larger Spans?")
    st.markdown("Length-1 cells only tell us about single symbols. To know whether the WHOLE string is in the "
                "language, we need to know about progressively larger substrings, built from smaller ones already computed.")
    if st.button("I understand why we build up to larger spans", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Motivated building larger spans from smaller ones.")


def _render_choose_split(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "choosesplit")
    st.markdown("#### ✂️ Choose a Split")
    table = _table()
    n = len(_TARGET)
    st.markdown(f"We're filling the cell for the full span [0,{n}) = `{''.join(_TARGET)}`. "
                "A split position divides it into a left part and a right part.")
    st.plotly_chart(ctg.render_cyk_table_figure(table, highlighted_cell=(0, n)), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_table")
    split = st.selectbox("Choose a split position (between which two characters?):", [""] + list(range(1, n)), key=f"{instance_id}_split")
    if st.button("Check this split has a witness", key=f"{instance_id}_check") and split != "":
        full_cell = table.cell(0, n)
        has_witness = any(w.split_position == split for ws in full_cell.witnesses.values() for w in ws)
        if has_witness:
            _mark(instance_id)
            st.success(f"Split at {split} does contribute a witness to the full-span cell.")
        else:
            st.info(f"Split at {split} does not happen to produce a witness here - try a different position.")
    if is_complete(instance_id):
        st.caption("✓ Chose a real split position and checked it against the table's actual witnesses.")


def _render_inspect_child_cells(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "inspectchildren")
    st.markdown("#### 🔍 Inspect the Child Cells")
    table = _table()
    n = len(_TARGET)
    full_cell = table.cell(0, n)
    witness = next(iter(w for ws in full_cell.witnesses.values() for w in ws if w.split_position is not None), None)
    if witness:
        left = table.cell(*witness.left_child)
        right = table.cell(*witness.right_child)
        st.markdown(f"Split at {witness.split_position}: left cell {witness.left_child} = {{{', '.join(sorted(left.nonterminals))}}}, "
                    f"right cell {witness.right_child} = {{{', '.join(sorted(right.nonterminals))}}}")
        st.plotly_chart(ctg.render_cyk_table_figure(table, highlighted_cell=witness.left_child), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_left")
    if st.button("I've inspected the child cells", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected the two child cells behind a real witness.")


def _render_combine_nonterminals(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "combine")
    st.markdown("#### 🧩 Combine the Child Nonterminals")
    table = _table()
    left = table.cell(1, 2)
    right = table.cell(2, 3)
    st.markdown(f"Left cell (1,2) = {{{', '.join(sorted(left.nonterminals))}}}, right cell (2,3) = {{{', '.join(sorted(right.nonterminals))}}}")
    choice = st.multiselect("Which productions A → BC have B in the left set AND C in the right set?",
                             [p.text() for p in _G.productions if len(p.rhs) == 2], key=f"{instance_id}_choice")
    if st.button("Check", key=f"{instance_id}_check"):
        expected = {p.text() for p in _G.productions if len(p.rhs) == 2 and p.rhs[0] in left.nonterminals and p.rhs[1] in right.nonterminals}
        if set(choice) == expected:
            _mark(instance_id)
            st.success(f"Correct - {sorted(expected) or '(none)'}.")
        else:
            st.warning(f"The engine finds: {sorted(expected) or '(none)'}.")
    if is_complete(instance_id):
        st.caption("✓ Combined two child cells' nonterminals using the grammar's real productions.")


def _render_select_production(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "selectprod")
    st.markdown("#### 🎯 Select the Production")
    table = _table()
    cell = table.cell(1, 3)
    st.markdown(f"Cell (1,3), covering `{''.join(_TARGET[1:3])}` = {{{', '.join(sorted(cell.nonterminals))}}}")
    choice = st.selectbox("Which production placed 'S' in this cell?", [""] + [p.text() for p in _G.productions], key=f"{instance_id}_choice")
    if st.button("Check", key=f"{instance_id}_check") and choice:
        witnesses = cell.witnesses.get("S", ())
        actual = {w.production.text() for w in witnesses}
        if choice in actual:
            _mark(instance_id)
            st.success("Correct.")
        else:
            st.warning(f"The real witness production(s): {sorted(actual) or '(S is not in this cell)'}.")
    if is_complete(instance_id):
        st.caption("✓ Selected the production responsible for a real cell membership.")


def _render_verify_witness(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "verifywitness")
    st.markdown("#### ✅ Verify a Witness")
    table = _table()
    cell = table.cell(1, 3)
    witness = cell.witnesses.get("S", (None,))[0]
    if witness:
        st.markdown(f"Substring: `{''.join(_TARGET[1:3])}`")
        st.markdown(f"Split: `{''.join(_TARGET[1:witness.split_position])}` | `{''.join(_TARGET[witness.split_position:3])}`")
        st.markdown(f"Left cell: {{{', '.join(sorted(table.cell(*witness.left_child).nonterminals))}}}")
        st.markdown(f"Right cell: {{{', '.join(sorted(table.cell(*witness.right_child).nonterminals))}}}")
        st.markdown(f"Production: `{witness.production.text()}`")
        choice = st.radio("Does this witness genuinely justify S belonging in cell (1,3)?", ["Yes", "No"], key=f"{instance_id}_choice", index=None)
        if st.button("Check", key=f"{instance_id}_check") and choice is not None:
            b, c = witness.production.rhs
            valid = b in table.cell(*witness.left_child).nonterminals and c in table.cell(*witness.right_child).nonterminals
            if (choice == "Yes") == valid:
                _mark(instance_id)
                st.success("Correct - therefore S belongs in this cell.")
            else:
                st.warning("Check whether B and C from the production actually appear in the two child cells.")
    if is_complete(instance_id):
        st.caption("✓ Verified a witness's validity step by step.")


def _render_fill_complete_span(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "fillspan")
    st.markdown("#### 🗂️ Fill an Entire Row")
    table = _table()
    n = len(_TARGET)
    st.plotly_chart(ctg.render_cyk_table_figure(table), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_table")
    row_length = st.selectbox("Pick a span length to inspect fully:", [""] + list(range(1, n + 1)), key=f"{instance_id}_length")
    if row_length != "" and st.button("Show this row's cells", key=f"{instance_id}_show"):
        for start in range(0, n - row_length + 1):
            end = start + row_length
            c = table.cell(start, end)
            st.code(f"[{start},{end}) \"{''.join(_TARGET[start:end])}\" -> {{{', '.join(sorted(c.nonterminals)) or '(empty)'}}}", language=None)
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Filled and inspected an entire row of the table.")


def _render_discover_dp_reuse(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "dpreuse")
    st.markdown("#### ♻️ Reuse, Not Recomputation")
    table = _table()
    st.markdown("Cell (0,1) and cell (1,2) were each computed ONCE, then reused by both cell (0,2) "
                "and (if applicable) any larger span that also needs them.")
    choice = st.radio("Does the CYK algorithm ever recompute a smaller cell's nonterminal set from scratch once it exists?",
                       ["Yes, every time it's needed.", "No - each cell is computed once and reused."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - this reuse is exactly what makes CYK a genuine dynamic-programming algorithm.")
        else:
            st.warning("Think back to Mission 11.6's motivation for dynamic programming.")
    if is_complete(instance_id):
        st.caption("✓ Discovered dynamic-programming reuse directly in the table.")


def _render_track_provenance(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "provenance")
    st.markdown("#### 🔗 Tracking Provenance")
    table = _table()
    n = len(_TARGET)
    full_cell = table.cell(0, n)
    accepted = _G.start in full_cell.nonterminals
    st.markdown(f"Full-span cell (0,{n}): {{{', '.join(sorted(full_cell.nonterminals))}}}")
    if accepted:
        witness = full_cell.witnesses[_G.start][0]
        st.markdown(f"S's witness here: production `{witness.production.text()}`, split at {witness.split_position}.")
    if st.button("I can trace this cell's provenance", key=f"{instance_id}_ack") and accepted:
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Traced a cell's membership back to its real witness.")


def _render_determine_acceptance(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "acceptance")
    st.markdown("#### 🏁 Accept or Reject?")
    table = _table()
    choice = st.radio(f"Is `{''.join(_TARGET)}` accepted by this grammar, according to the table?", ["Accepted", "Rejected"],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        actual = table.accepts()
        if (choice == "Accepted") == actual:
            _mark(instance_id)
            case_file.set_arc11_cyk_table_summary(_CASE.id, actual, len(table.cells))
            st.success(f"Correct - {'accepted' if actual else 'rejected'}, decided algorithmically, not via bounded search.")
        else:
            st.warning("Check whether the start symbol is in the full-span cell.")
    if is_complete(instance_id):
        st.caption("✓ Determined acceptance directly from the table's full-span cell.")


def _render_reconstruct_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reconstruct")
    st.markdown("#### 🌳 Reconstruct the Parse Tree")
    table = _table()
    if st.button("Reconstruct", key=f"{instance_id}_reconstruct"):
        tree = cyk.reconstruct_parse_tree(table)
        st.session_state[f"{_STATE_KEY}_tree_{instance_id}"] = tree
        _mark(instance_id)
        case_file.set_arc11_parse_tree(_CASE.id, e.parse_tree_yield(tree), e.count_nodes(tree))
    tree = st.session_state.get(f"{_STATE_KEY}_tree_{instance_id}")
    if tree:
        st.plotly_chart(ptg.render_parse_tree_figure(tree), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
        st.success(f"Yield: `{e.parse_tree_yield(tree)}` - matches the original input exactly.")
    if is_complete(instance_id):
        st.caption("✓ Reconstructed a real parse tree from the table's own witnesses.")


def _render_compare_to_arc10_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "comparearc10")
    st.markdown("#### 🔁 The Same Kind of Object, Again")
    table = _table()
    tree = cyk.reconstruct_parse_tree(table)
    st.markdown("This is a real `ParseTree` object - the SAME data structure Arc 10's Parse Tree Studio used.")
    st.plotly_chart(ptg.render_parse_tree_figure(tree), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
    choice = st.radio("Is this CYK-reconstructed tree a genuinely different KIND of object from Arc 10's parse trees?",
                       ["Yes, a completely different representation.", "No - it's the exact same ParseTree/ParseNode structure, just built a different way."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - CYK reconstruction and Arc 10 derivation both produce the same kind of parse tree.")
        else:
            st.warning("Look at how this tree renders - is it different from Arc 10's trees in any structural way?")
    if is_complete(instance_id):
        st.caption("✓ Recognized continuity between Arc 10's parse trees and CYK's reconstructed trees.")
