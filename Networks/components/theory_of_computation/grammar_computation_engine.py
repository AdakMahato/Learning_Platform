"""Arc 11, Mission 11.6 ("The Grammar Computation Engine") - dispatched
by config["mode"].

Motivates CYK through the computational problem of deciding membership,
building directly on Arc 10's own bounded derivation search. The single
most important formal statement in this arc gets its own dedicated
stage: a CYK cell represents the SET OF NONTERMINALS that can derive
EXACTLY the corresponding substring - never merely "the substring
itself" (spec section 19/64's misconception #7).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_transform as t
from components.theory_of_computation import toc_cyk_model as cyk
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "grammar_computation_engine"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_ZERO_N_ONE_N


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "membership_question")
    dispatch = {
        "membership_question": _render_membership_question,
        "why_derivation_search_awkward": _render_why_search_awkward,
        "dynamic_programming_idea": _render_dp_idea,
        "cyk_cell_meaning_formalize": _render_cell_meaning,
        "cyk_cell_vs_substring_misconception": _render_cell_vs_substring,
        "why_cnf_required": _render_why_cnf_required,
        "complexity_intro": _render_complexity_intro,
        "cyk_algorithm_steps_overview": _render_algorithm_steps,
        "transition_to_table": _render_transition_to_table,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown grammar_computation_engine mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 11")
    renderer(config)


def _render_membership_question(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "membership")
    st.markdown("#### ❓ Can We Systematically Decide This?")
    st.markdown("Arc 10 taught us a grammar can GENERATE a string. Now: given a specific string, "
                "can we systematically determine whether it belongs to the language?")
    if st.button("This is the question this mission answers", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Framed the membership-decision question.")


def _render_why_search_awkward(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "whyawkward")
    st.markdown("#### 🌀 Why Arbitrary Derivation Search Struggles")
    st.markdown("Many choices → many sentential forms → repeated subproblems → wasted work.")
    g = m.GRAMMAR_AMBIGUOUS_ARITHMETIC
    result = e.derive_to_target_bounded(g, tuple(["id", "+", "id", "*", "id"]), max_depth=12, max_states=4000)
    st.markdown(f"Recall Arc 10: bounded search on `id+id*id` explored **{result.explored_count}** states just to find one derivation.")
    choice = st.radio("Does repeated exploration of overlapping substrings waste work?", ["Yes", "No"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "Yes":
            _mark(instance_id)
            st.success("Correct - this is exactly the motivation for a dynamic-programming approach.")
        else:
            st.warning("Consider: does the same substring ever get analyzed more than once during a naive search?")
    if is_complete(instance_id):
        st.caption("✓ Recognized the inefficiency of arbitrary derivation search.")


def _render_dp_idea(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "dpidea")
    st.markdown("#### 💡 The Dynamic Programming Idea")
    st.markdown("**Core idea: for each substring, record which nonterminals can generate it.** "
                "Once recorded, never recompute it - reuse it for every larger substring that contains it.")
    if st.button("I see the core idea", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Discovered the dynamic-programming idea behind CYK.")


def _render_cell_meaning(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "cellmeaning")
    st.markdown("#### 📐 The Most Important Sentence in This Arc")
    st.markdown("> A CYK cell for a substring represents the **SET OF NONTERMINALS** that can derive "
                "**EXACTLY** that substring.")
    choice = st.radio("A CYK cell for span [2,4) containing {A, B} means:",
                       ["The substring itself is stored as 'A, B'.",
                        "Both A and B can each independently derive exactly the substring covered by positions 2 to 4."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Both A and B"):
            _mark(instance_id)
            st.success("Correct - internalize this now; every later stage depends on it.")
        else:
            st.warning("Re-read the boxed sentence above carefully.")
    if is_complete(instance_id):
        st.caption("✓ Formalized the precise meaning of a CYK cell.")


def _render_cell_vs_substring(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "cellvssubstring")
    st.markdown("#### ⚠️ A Cell Does Not 'Store the Substring'")
    choice = st.radio("A CYK cell's job is to store the substring it covers:", ["True", "False"], key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice == "False":
            _mark(instance_id)
            st.success("Correct - the substring is only ever an index range into the input; the cell's real content is the nonterminal set.")
        else:
            st.warning("What does the previous stage's boxed definition actually say a cell represents?")
    if is_complete(instance_id):
        st.caption("✓ Refuted 'a CYK cell stores the substring.'")


def _render_why_cnf_required(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "whycnf")
    st.markdown("#### 🔒 Why CYK Needs the Restricted CNF Form")
    st.markdown("CYK combines exactly two child cells per split, using productions of the shape `A → BC`. "
                "If a production could have 3+ symbols or mix terminals into a longer RHS, the clean "
                "'split into two halves' structure would break down.")
    choice = st.radio("Can CYK, as implemented in this course, run directly on ANY context-free grammar?",
                       ["Yes, any CFG works directly.", "No - it requires the grammar already be in CNF."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - this course's CYK explicitly validates CNF first and cleanly refuses otherwise.")
        else:
            st.warning("Recall Missions 11.2-11.4: why did we spend so much effort normalizing grammars first?")
    if is_complete(instance_id):
        st.caption("✓ Understood why CYK's supported structural assumptions matter.")


def _render_complexity_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "complexity")
    st.markdown("#### ⏱️ A Brief Word on Complexity")
    st.markdown("Because each substring's answer is computed once and reused, the classical CYK algorithm "
                "runs in **O(n³)** time for an input of length n - avoiding the repeated, wasted work that "
                "made arbitrary derivation search awkward.")
    if st.button("I understand the complexity point", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Connected dynamic programming to the classical O(n³) CYK running time.")


def _render_algorithm_steps(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "algosteps")
    st.markdown("#### 🔢 Put the CYK Procedure in Order")
    correct_order = [
        "Validate the grammar is in the required CNF form",
        "Validate every input symbol is a declared terminal",
        "Initialize every length-1 cell from terminal productions",
        "Iterate increasing span lengths",
        "For each span, try every split position",
        "Combine the left and right child cells' nonterminals",
        "Apply A → BC productions to build this cell's nonterterminals",
        "Record a witness for every nonterminal placed in a cell",
        "Check whether the start symbol is in the full-span cell",
    ]
    shuffled = correct_order[::-1]
    st.markdown("Steps (currently in a scrambled order):")
    orderings = []
    for i, _ in enumerate(shuffled):
        choice = st.selectbox(f"Position {i+1}:", [""] + correct_order, key=f"{instance_id}_pos_{i}")
        orderings.append(choice)
    if st.button("Check order", key=f"{instance_id}_check"):
        if orderings == correct_order:
            _mark(instance_id)
            st.success("Correct order.")
        else:
            st.warning("Not quite the right order yet - think about what must happen before what.")
    if is_complete(instance_id):
        st.caption("✓ Placed the CYK procedure's steps in the correct order.")


def _render_transition_to_table(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "transition")
    st.markdown("#### ➡️ Time to Fill a Real Table")
    st.markdown("Next mission, you'll fill a genuine CYK table cell by cell, on a real CNF grammar, "
                "and reconstruct an actual parse tree from the witnesses you verify.")
    if st.button("I'm ready", key=f"{instance_id}_ack"):
        _mark(instance_id)
        g = m.GRAMMAR_ANBN
        hist = t.convert_to_cnf(g)
        case_file.set_arc11_cnf_grammar(_CASE.id, len(hist.final().grammar.productions), len(hist.final().grammar.nonterminals))
    if is_complete(instance_id):
        st.caption("✓ Ready to move from the conceptual engine to a real, hands-on CYK table.")
