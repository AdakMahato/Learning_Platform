"""Arc 9, Mission 9.5 ("The Machine That Must Guess") - dispatched
by config["mode"].

The Computation Tree signature experience, built on the real
toc_pda_model.ALL_REFERENCE_PDAS["palindrome_wwr"] NPDA - L = { u u^R },
the classic language whose midpoint is NOT marked by any symbol, so a
genuine nondeterministic epsilon guess is required (unlike Arc 7's
separator-marked mirror language, explicitly contrasted here).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import pda_computation_tree_graph as tg
from components.theory_of_computation import pda_stack_view as sv
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "npda_guessing"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_MIRROR
_PDA = pm.ALL_REFERENCE_PDAS["palindrome_wwr"]
_MODE = pm.ACCEPT_EMPTY_STACK


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "midpoint_problem_and_guess")
    dispatch = {
        "midpoint_problem_and_guess": _render_midpoint_problem_and_guess,
        "multiple_branches": _render_multiple_branches,
        "successful_branch": _render_successful_branch,
        "failed_branches": _render_failed_branches,
        "stack_role": _render_stack_role,
        "symbol_matching": _render_symbol_matching,
        "existential_acceptance": _render_existential_acceptance,
        "computation_tree": _render_computation_tree,
        "branch_debugger": _render_branch_debugger,
        "build_npda": _render_build_npda,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown npda_guessing mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 9")
    renderer(config)


# --- 9.5.1+9.5.2 (merged): the midpoint problem, and the guess --------------


def _render_midpoint_problem_and_guess(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "midpoint")
    st.markdown("#### ❓ Where Does the First Half End?")
    st.markdown("**L = { u uᴿ : u ∈ {0,1}\\* }** - even-length palindromes, e.g. `0110`, `0011000110`.")
    st.markdown("Unlike Arc 7's `u#uᴿ` (a separator marks the midpoint explicitly), NOTHING in `0110` "
                "signals where the first half ends.")
    choice = st.radio("How can a PDA handle not knowing the midpoint in advance?",
                       ["It cannot - this language has no PDA.",
                        "It NONDETERMINISTICALLY GUESSES the midpoint via an epsilon transition, "
                        "trying every possible split; the machine accepts if ANY guess leads to acceptance."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("It NONDETERMINISTICALLY GUESSES"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc9_nondeterminism_role(_CASE.id, "guesses the midpoint between push-phase and pop-phase")
            st.success("Correct.")
        else:
            st.warning("Reconsider - this language IS a CFL with a real PDA; the trick is exactly nondeterministic guessing.")

    if is_complete(instance_id):
        st.caption("✓ Understood why a genuine guess is needed here.")


# --- 9.5.3: multiple branches -------------------------------------------------


def _render_multiple_branches(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "multibranch")
    st.markdown("#### 🌳 Several Possible Guesses")
    tree_result = pm.build_computation_tree(_PDA, "0110", _MODE, max_nodes=150, max_depth=20)
    fig = tg.render_tree_figure(tree_result.root, _PDA, _MODE)
    st.plotly_chart(fig, use_container_width=True, key=f"{instance_id}_tree")
    st.caption(f"{tree_result.nodes_explored} configurations explored (bounded search).")
    if st.button("I see multiple branches from the guess point", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Observed real branching in the computation tree.")


# --- 9.5.4: successful branch -------------------------------------------------


def _render_successful_branch(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "success")
    st.markdown("#### ✅ A Successful Branch")
    res = pm.check_acceptance_bounded(_PDA, "0110", _MODE, max_nodes=200, max_depth=20)
    if res.found_accepting_path:
        st.markdown("The correct midpoint guess leads to this path:")
        for i, c in enumerate(res.witness_path):
            st.markdown(f"C{i}: state=`{c.state}`, input=`{c.remaining_input or 'ε'}`, stack=`{''.join(c.stack.display_top_to_bottom())}`")
        if st.button("I see the successful branch", key=f"{instance_id}_ack"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc9_successful_branch(_CASE.id, "correct midpoint guess after 2 symbols for '0110'")
    else:
        st.error("Unexpected: no accepting path found - please report this.")

    if is_complete(instance_id):
        st.caption("✓ Traced a genuine successful branch.")


# --- 9.5.5: failed branches ---------------------------------------------------


def _render_failed_branches(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "failed")
    st.markdown("#### ❌ Failed Branches")
    tree_result = pm.build_computation_tree(_PDA, "0110", _MODE, max_nodes=150, max_depth=20)
    verdicts = pm.tree_leaf_verdicts(_PDA, tree_result.root, _MODE)
    counts = {}
    for v in verdicts:
        counts[v.verdict] = counts.get(v.verdict, 0) + 1
    st.markdown(f"Leaf verdicts across every guess: {counts}")
    choice = st.radio("What causes most wrong-guess branches to fail?",
                       ["A stack-top mismatch during the pop phase (the symbol being matched doesn't equal the top), "
                        "or leftover input/stack when the string ends.",
                        "The machine runs out of states."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("A stack-top mismatch"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider - a PDA has no notion of 'running out of states' the way this describes.")

    if is_complete(instance_id):
        st.caption("✓ Diagnosed why wrong guesses fail.")


# --- 9.5.6: stack role during each phase --------------------------------------


def _render_stack_role(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "stackrole")
    st.markdown("#### 🥞 The Stack's Two Jobs")
    q1 = st.selectbox("During the FIRST half (before the guess):", ["push each symbol read", "pop and compare"], key=f"{instance_id}_q1", index=None)
    q2 = st.selectbox("During the SECOND half (after the guess):", ["push each symbol read", "pop and compare"], key=f"{instance_id}_q2", index=None)
    if st.button("Check", key=f"{instance_id}_check") and q1 and q2:
        if q1 == "push each symbol read" and q2 == "pop and compare":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider - the stack stores the first half, then verifies the second half against it.")

    if is_complete(instance_id):
        st.caption("✓ Identified the stack's two-phase role.")


# --- 9.5.7: symbol matching ----------------------------------------------------


def _render_symbol_matching(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "matching")
    st.markdown("#### 🔗 Matching Input to Stack Top")
    st.markdown("During the pop phase: input symbol must equal the stack top for the branch to continue.")
    choice = st.radio("If the input symbol is '0' and the stack top is '1', what happens to this branch?",
                       ["It continues anyway.", "This branch has no applicable transition here - it is a dead end."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("This branch has no applicable"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider - the pop-phase transitions require input symbol == stack top exactly.")

    if is_complete(instance_id):
        st.caption("✓ Understood symbol matching during the pop phase.")


# --- 9.5.8: existential acceptance ---------------------------------------------


def _render_existential_acceptance(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "existential")
    st.markdown("#### ∃ Existential Acceptance")
    choice = st.radio("An NPDA accepts a string if:",
                       ["Every possible computation branch succeeds.",
                        "AT LEAST ONE computation branch succeeds - this is not randomness, it is the formal machine "
                        "permitting multiple possible computations, one of which is enough."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("AT LEAST ONE"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider - this is the same existential-acceptance idea from Arc 4's NFA branching.")

    if is_complete(instance_id):
        st.caption("✓ Understood existential acceptance.")


# --- 9.5.9: computation tree (full explore) ------------------------------------


def _render_computation_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "tree")
    st.markdown("#### 🌲 Explore the Full Computation Tree")
    w = st.selectbox("Choose a string:", ["0110", "1001", "0101", "010"], key=f"{instance_id}_w", index=None)
    if w is not None:
        tree_result = pm.build_computation_tree(_PDA, w, _MODE, max_nodes=200, max_depth=25)
        fig = tg.render_tree_figure(tree_result.root, _PDA, _MODE)
        st.plotly_chart(fig, use_container_width=True, key=f"{instance_id}_tree")
        res = pm.check_acceptance_bounded(_PDA, w, _MODE, max_nodes=200, max_depth=25)
        st.markdown(f"Accepted: **{res.found_accepting_path}** "
                    f"(real palindrome check: {pm.is_even_length_palindrome(w)})")
        if st.button("Confirm", key=f"{instance_id}_confirm"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.record_arc9_computation_branch_summary(_CASE.id, tree_result.nodes_explored, f"explored '{w}'")

    if is_complete(instance_id):
        st.caption("✓ Explored a full bounded computation tree.")


# --- 9.5.10: branch debugger ----------------------------------------------------


def _render_branch_debugger(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "branchdebug")
    st.markdown("#### 🐞 Branch Debugger")
    tree_result = pm.build_computation_tree(_PDA, "0101", _MODE, max_nodes=150, max_depth=20)
    verdicts = pm.tree_leaf_verdicts(_PDA, tree_result.root, _MODE)
    st.markdown(f"`0101` is NOT a palindrome. Leaf verdicts: {[v.verdict for v in verdicts]}")
    choice = st.radio("Since every branch fails, what is the correct conclusion?",
                       ["The machine is broken.", "The string is correctly rejected - no guess could have worked."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("The string is correctly rejected"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - all branches failing IS the correct behavior for a non-member string.")
        else:
            st.warning("Reconsider - a real non-member SHOULD cause every branch to fail.")

    if is_complete(instance_id):
        st.caption("✓ Correctly interpreted an all-branches-fail result.")


# --- 9.5.11: build an NPDA (transfer) --------------------------------------------


def _render_build_npda(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "buildnpda")
    st.markdown("#### 🏗️ Identify the Three Phases")
    st.markdown("For L = { u uᴿ }, identify each phase of the construction:")
    p1 = st.text_input("Storage phase (what happens):", key=f"{instance_id}_p1")
    p2 = st.text_input("Guess (what triggers it):", key=f"{instance_id}_p2")
    p3 = st.text_input("Match phase (what happens):", key=f"{instance_id}_p3")
    if st.button("Save", key=f"{instance_id}_save") and p1.strip() and p2.strip() and p3.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc9_construction_case(_CASE.id, "u u^R (even-length palindrome) via midpoint guess")
        st.success("Saved. Next: how does a PDA actually ACCEPT?")

    if is_complete(instance_id):
        st.caption("✓ Identified the three phases of the NPDA construction.")
    case_file.render_summary(_CASE.id)
