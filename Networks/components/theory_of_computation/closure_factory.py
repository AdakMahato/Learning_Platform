"""Arc 8, Mission 8.5 ("Build the Machine That Combines Them") - dispatched
by config["mode"].

The Closure Factory + Product DFA Visualizer: every closure operation
here produces a REAL executable machine via toc_closure_model - never a
symbolic claim. Two regular reference languages anchor every stage:

    A = ends_in_b        (toc_dfa_model.ALL_REFERENCE_DFAS["ends_in_b"])
    B = case_c            (exactly two a's - also this course's persistent
                            Case File case #003, toc_model.CASE_C)

The Product DFA Visualizer step (8.5.4) uses a STRUCTURED SELECT to
inspect a product state's constituent (A-state, B-state) pair and its
transition mapping - never a fragile plotly click handler (this codebase's
established convention: discrete controls, not graph drag/click - see
minimization_lab.py/subset_construction_board.py).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, dfa_graph
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_closure_model as cm
from components.theory_of_computation import toc_model as m

_NAMESPACE = "closure_factory"
_STATE_KEY = f"{_NAMESPACE}_local_state"

_A = dm.ALL_REFERENCE_DFAS["ends_in_b"]
_PRED_A = dm.INDEPENDENT_PREDICATES["ends_in_b"]
_B = dm.ALL_REFERENCE_DFAS["case_c"]
_PRED_B = dm.INDEPENDENT_PREDICATES["case_c"]
_CASE = m.CASE_C

_TEST_STRINGS = ["", "a", "b", "aa", "ab", "ba", "bb", "aab", "aba", "aabb", "baab"]


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "intro_closure_properties")
    dispatch = {
        "intro_closure_properties": _render_intro_closure_properties,
        "complement_completeness_check": _render_complement_completeness_check,
        "complement_construction": _render_complement_construction,
        "product_dfa_visualizer": _render_product_dfa_visualizer,
        "intersection_verify": _render_intersection_verify,
        "union_two_ways": _render_union_two_ways,
        "difference_construction": _render_difference_construction,
        "concatenation_construction": _render_concatenation_construction,
        "star_construction": _render_star_construction,
        "reversal_construction": _render_reversal_construction,
        "closure_argument_writing": _render_closure_argument_writing,
        "case_file_record": _render_case_file_record,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown closure_factory mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 8")
    renderer(config)


# --- 8.5.1: introduce closure properties -------------------------------------


_OPS = {
    "Union (A ∪ B)": "Strings that are in A, or in B, or both.",
    "Intersection (A ∩ B)": "Strings that are in BOTH A and B.",
    "Difference (A − B)": "Strings that are in A but NOT in B.",
    "Complement (A̅)": "Strings that are NOT in A (over the same alphabet).",
    "Concatenation (A·B)": "A string from A immediately followed by a string from B.",
    "Star (A*)": "Zero or more strings from A, concatenated together.",
    "Reversal (A^R)": "Every string of A, written backwards.",
}


def _render_intro_closure_properties(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "introclosure")
    st.markdown("#### 🏭 The Closure Factory")
    st.markdown("Regular languages are **closed** under every operation below: combining regular languages "
                "this way always produces ANOTHER regular language - a real machine, not just a claim.")
    ops = list(_OPS.keys())
    descs = list(_OPS.values())
    picks = [st.selectbox(f"{op}:", descs, key=f"{instance_id}_{i}", index=None) for i, op in enumerate(ops)]
    if st.button("Check", key=f"{instance_id}_check"):
        if picks == descs:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("All matched correctly - these are the seven closure operations this mission builds for real.")
        else:
            st.warning("Some matches are off - reconsider.")

    if is_complete(instance_id):
        st.caption("✓ Matched every closure operation to its meaning.")


# --- 8.5.2: completeness gate before complement ------------------------------


def _render_complement_completeness_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "completeness")
    st.markdown("#### 🚧 Completeness, Checked Explicitly")
    bare = dm.DFA(states=["s0", "s1"], alphabet=["a", "b"], transitions={("s0", "a"): "s1"}, start="s0", accept={"s1"})
    st.markdown("This machine is missing transitions - it is NOT complete:")
    st.plotly_chart(dfa_graph.render_figure(bare), use_container_width=True, key=f"{instance_id}_g")
    try:
        cm.complement_dfa(bare)
        outcome = "complemented without error"
    except ValueError as e:
        outcome = f"REJECTED: {e}"
    st.code(outcome, language=None)
    choice = st.radio("Why does complementing an incomplete machine directly need to be rejected?",
                       ["Because an undefined transition is not the same as a genuine reject - silently treating "
                        "it as reject and then flipping it would silently ACCEPT strings the machine never actually processed.",
                        "It doesn't matter - undefined transitions can just be treated as accepting."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Because an undefined transition"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - completion (adding an explicit trap state) must happen BEFORE complementing.")
        else:
            st.warning("Reconsider what 'undefined' really means for a DFA.")

    if is_complete(instance_id):
        st.caption("✓ Understood why complement requires an explicit completeness check.")


# --- 8.5.3: complement construction ------------------------------------------


def _render_complement_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "complement")
    st.markdown("#### 🔁 Complement A")
    comp_a = cm.complement_dfa(_A)
    st.plotly_chart(dfa_graph.render_figure(comp_a), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Test a string:", _TEST_STRINGS, key=f"{instance_id}_w", index=None)
    if w is not None:
        actual = dm.accepts(comp_a, w)
        expected = not _PRED_A(w)
        st.markdown(f"complement(A) on `{w}`: **{actual}** (expected: {expected})")
    if st.button("Confirm complement is correct on all test strings", key=f"{instance_id}_confirm"):
        ok = all(dm.accepts(comp_a, s) == (not _PRED_A(s)) for s in _TEST_STRINGS)
        if ok:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Confirmed on every test string.")
        else:
            st.error("Unexpected mismatch - please report this.")

    if is_complete(instance_id):
        st.caption("✓ Built and verified the complement of A.")


# --- 8.5.4: Product DFA Visualizer --------------------------------------------


def _render_product_dfa_visualizer(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "productviz")
    st.markdown("#### 🔬 Product DFA Visualizer")
    result = cm.product_dfa(_A, _B, "AND")
    st.markdown(f"Product machine (A ∩ B): **{len(result.dfa.states)}** reachable pair-states.")
    labels = list(result.pair_of_state.keys())
    chosen = st.selectbox("Inspect a product state:", labels, key=f"{instance_id}_pick", index=None)
    if chosen is not None:
        pa, pb = result.pair_of_state[chosen]
        st.markdown(f"**{chosen}** = (A is in `{pa}`, B is in `{pb}`)")
        rows = []
        for sym in result.dfa.alphabet:
            dest = result.dfa.transitions.get((chosen, sym))
            dest_pair = result.pair_of_state.get(dest, ("?", "?"))
            rows.append({"symbol": sym, "-> product state": dest, "-> (A, B)": f"({dest_pair[0]}, {dest_pair[1]})"})
        st.table(rows)
        is_accept = chosen in result.dfa.accept
        st.markdown(f"Accepting: **{is_accept}** (requires BOTH `{pa}` accepting in A AND `{pb}` accepting in B).")
    if st.button("I've inspected a product state's source pair and transitions", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    if is_complete(instance_id):
        st.caption("✓ Inspected the product construction's pair-state identity.")


# --- 8.5.5: intersection verify -----------------------------------------------


def _render_intersection_verify(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intersectverify")
    st.markdown("#### ✅ Verify Intersection")
    result = cm.product_dfa(_A, _B, "AND")
    rows = []
    all_ok = True
    for w in _TEST_STRINGS:
        actual = dm.accepts(result.dfa, w)
        expected = _PRED_A(w) and _PRED_B(w)
        rows.append({"string": w or "(empty)", "A∩B accepts": actual, "expected": expected})
        all_ok = all_ok and (actual == expected)
    st.table(rows)
    if st.button("Confirm all match", key=f"{instance_id}_confirm"):
        if all_ok:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Confirmed.")
        else:
            st.error("Mismatch found - please report this.")

    if is_complete(instance_id):
        st.caption("✓ Verified the intersection construction.")


# --- 8.5.6: union, two independent ways ---------------------------------------


def _render_union_two_ways(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "uniontwoways")
    st.markdown("#### 🔀 Union, Two Independent Ways")
    st.markdown("Build A ∪ B two completely different ways: the PRODUCT construction, and epsilon-composition + subset construction.")
    union_product = cm.union_dfa(_A, _B).dfa
    union_nfa_result = cm.nfa_to_dfa(cm.union_nfa(_A, _B))
    rows = []
    agree = True
    for w in _TEST_STRINGS:
        r1 = dm.accepts(union_product, w)
        r2 = dm.accepts(union_nfa_result, w)
        rows.append({"string": w or "(empty)", "product construction": r1, "epsilon-composition": r2})
        agree = agree and (r1 == r2)
    st.table(rows)
    if st.button("Confirm both constructions agree", key=f"{instance_id}_confirm"):
        if agree:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Confirmed - two independently built machines compute the exact same language.")
        else:
            st.error("Mismatch found between the two constructions - please report this.")

    if is_complete(instance_id):
        st.caption("✓ Cross-validated union via two independent constructions.")


# --- 8.5.7: difference ---------------------------------------------------------


def _render_difference_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "difference")
    st.markdown("#### ➖ Difference (A − B)")
    st.markdown("Built as A ∩ complement(B) - two already-verified constructions, composed.")
    diff = cm.difference_dfa(_A, _B)
    rows = []
    all_ok = True
    for w in _TEST_STRINGS:
        actual = dm.accepts(diff, w)
        expected = _PRED_A(w) and not _PRED_B(w)
        rows.append({"string": w or "(empty)", "A−B accepts": actual, "expected": expected})
        all_ok = all_ok and (actual == expected)
    st.table(rows)
    if st.button("Confirm all match", key=f"{instance_id}_confirm"):
        if all_ok:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Confirmed.")
        else:
            st.error("Mismatch found - please report this.")

    if is_complete(instance_id):
        st.caption("✓ Built and verified A − B.")


# --- 8.5.8: concatenation -------------------------------------------------------


def _render_concatenation_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "concat")
    st.markdown("#### 🔗 Concatenation (A·B)")
    st.markdown("A string of A·B is some string from A immediately followed by some string from B.")
    concat = cm.nfa_to_dfa(cm.concat_nfa(_A, _B))
    example = "b" + "aa"  # "b" in A (ends in b), "aa" in B (exactly two a's)
    accepted = dm.accepts(concat, example)
    st.markdown(f"Example: `{example}` = `b` (in A) + `aa` (in B). concat accepts it: **{accepted}**")
    choice = st.radio(
        "Is `aab` in A·B, given that the whole string happens to end in 'b' and contains exactly two a's?",
        ["Yes - any string that ends in b and has two a's is automatically in A·B.",
         "Only if SOME split point divides it into a first part ending in 'b' (in A) and a second part "
         "with exactly two a's (in B) - a global property of the whole string is not enough on its own."],
        key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Only if SOME split point"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - concatenation membership requires SOME split point, not just any global property of the whole string.")
        else:
            st.warning("Reconsider what concatenation actually requires: a real split point.")
        actual_in_lang = dm.accepts(concat, "aab")
        st.caption(f"(For reference: `aab` is {'' if actual_in_lang else 'NOT '}actually in A·B, via the machine itself.)")

    if is_complete(instance_id):
        st.caption("✓ Understood and verified the concatenation construction.")


# --- 8.5.9: star -----------------------------------------------------------------


def _render_star_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "star")
    st.markdown("#### ⭐ Star (A*)")
    star = cm.nfa_to_dfa(cm.star_nfa(_A))
    st.markdown(f"Empty string accepted (zero repetitions): **{dm.accepts(star, '')}**")
    st.markdown(f"`b` accepted (one repetition): **{dm.accepts(star, 'b')}**")
    st.markdown(f"`bb` accepted (two repetitions): **{dm.accepts(star, 'bb')}**")
    st.markdown(f"`ab` accepted (one repetition, 'ab' ends in b): **{dm.accepts(star, 'ab')}**")
    choice = st.radio("Why is the empty string always accepted by A*, even though A itself requires ending in 'b'?",
                       ["Because A* explicitly allows ZERO repetitions of A, and concatenating zero strings gives the empty string.",
                        "Because the empty string happens to end in 'b'."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Because A* explicitly allows ZERO"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct.")
        else:
            st.warning("Reconsider what 'zero or more repetitions' means.")

    if is_complete(instance_id):
        st.caption("✓ Built and understood the star construction.")


# --- 8.5.10: reversal --------------------------------------------------------------


def _render_reversal_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reversal")
    st.markdown("#### 🔃 Reversal (A^R)")
    rev = cm.nfa_to_dfa(cm.reversal_nfa(_A))
    rows = []
    all_ok = True
    for w in _TEST_STRINGS:
        actual = dm.accepts(rev, w)
        expected = _PRED_A(w[::-1])
        rows.append({"string": w or "(empty)", "A^R accepts": actual, "A accepts reverse(w)": expected})
        all_ok = all_ok and (actual == expected)
    st.table(rows)
    choice = st.radio("In plain English, what language is A^R (A = 'ends in b')?",
                       ["Strings that START with b.", "Strings that end in a.", "Strings that contain b."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if all_ok and choice == "Strings that START with b.":
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct - reversing 'ends in b' gives 'starts with b'.")
        elif not all_ok:
            st.error("Unexpected mismatch in the table above - please report this.")
        else:
            st.warning("Reconsider - reversing a string that ends in b makes it start with b.")

    if is_complete(instance_id):
        st.caption("✓ Built and correctly characterized the reversal construction.")


# --- 8.5.11: write a closure argument ----------------------------------------------


def _render_closure_argument_writing(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "argument")
    st.markdown("#### ✍️ Write a Closure Argument")
    operation = st.selectbox("Operation:", ["union", "intersection", "difference", "complement",
                                             "concatenation", "star", "reversal"], key=f"{instance_id}_op", index=None)
    if operation is not None:
        template = (f"Since regular languages are closed under {operation}, and A and B are both regular, "
                    f"their {operation} is also regular - witnessed by the machine just constructed.")
        st.text_area("Your closure argument:", value=template, key=f"{instance_id}_text", height=80)
    if st.button("Save argument", key=f"{instance_id}_save") and operation is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.session_state[f"{instance_id}_saved_op"] = operation
        st.success("Saved.")

    if is_complete(instance_id):
        st.caption("✓ Wrote a structured closure argument.")


# --- 8.5.12: Case File record -------------------------------------------------------


def _render_case_file_record(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "record")
    st.markdown("#### 🗂️ Case File: Record the Closure Work")
    if st.button("Record to Case File", key=f"{instance_id}_record"):
        result = cm.product_dfa(_A, _B, "AND")
        case_file.set_arc8_closure_operation(
            _CASE.id, "INTERSECTION (A ∩ case_c)",
            {"mode": "AND", "states": len(result.dfa.states)},
        )
        case_file.set_arc8_closure_argument(
            _CASE.id, "Since regular languages are closed under intersection, A ∩ case_c is also regular.")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Recorded.")

    if is_complete(instance_id):
        st.caption("✓ Case File updated with this mission's closure construction.")
    case_file.render_summary(_CASE.id)
