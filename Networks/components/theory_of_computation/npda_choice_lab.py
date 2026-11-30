"""Arc 12, Mission 12.6 ("When the Machine Needs to Guess") - dispatched
by config["mode"]. L = { w wᴿ : w in {0,1}* } via the grammar
S -> 0S0 | 1S1 | ε, translated through our OWN toc_cfg_to_pda
construction - then compared to Arc 9's hand-built palindrome_wwr NPDA
for the SAME language (Mission 9.5), making the "nondeterminism is
essential here" point concrete via two independently-built machines that
agree.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_to_pda as c2p
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_pda_choice_points as cpp
from components.theory_of_computation import pda_computation_tree_graph as tg
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "npda_choice_lab"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_MIRROR
_GRAMMAR, _ = m.build_grammar(["S"], ["0", "1"], [("S", ["0", "S", "0"]), ("S", ["1", "S", "1"]), ("S", ["ε"])], "S")
_ARC9_PDA = pm.ALL_REFERENCE_PDAS["palindrome_wwr"]
_TARGET = "0110"


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "midpoint_problem")
    dispatch = {
        "midpoint_problem": _render_midpoint_problem,
        "construct_npda_from_mirror_grammar": _render_construct,
        "observe_genuine_branching": _render_branching,
        "existential_acceptance": _render_existential,
        "compare_to_arc9_handbuilt": _render_compare_arc9,
        "ambiguity_vs_nondeterminism": _render_ambiguity_vs_nondeterminism,
        "successful_vs_failed_branches": _render_success_fail,
        "computation_tree_inspection": _render_tree,
        "why_this_matters": _render_why_matters,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown npda_choice_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 12")
    renderer(config)


def _render_midpoint_problem(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "midpoint")
    st.markdown("#### ❓ L = { w wᴿ }, via a Grammar This Time")
    st.markdown("Grammar: `S -> 0S0 | 1S1 | ε`. Nothing in a string like `0110` marks where the first half ends.")
    if st.button("I see the problem", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Recognized the unmarked-midpoint problem, now via a grammar.")


def _render_construct(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "construct")
    st.markdown("#### 🏗️ Construct the NPDA From This Grammar")
    construction, _ = c2p.construct_npda_from_cfg(_GRAMMAR)
    result = pm.check_acceptance_bounded(construction.pda, _TARGET, c2p.ACCEPTANCE_MODE, max_nodes=2000, max_depth=80)
    st.markdown(f"Constructed NPDA on `{_TARGET}`: accepted = **{result.found_accepting_path}**")
    if st.button("I built and ran this real machine", key=f"{instance_id}_ack") and result.found_accepting_path:
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Constructed and ran a real NPDA from this grammar.")


def _render_branching(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "branching")
    st.markdown("#### 🌿 Genuine Branching")
    construction, _ = c2p.construct_npda_from_cfg(_GRAMMAR)
    is_det, issues = cpp.global_determinism_report(construction.pda)
    st.markdown(f"Is this constructed machine deterministic? **{is_det}**")
    for issue in issues[:3]:
        st.caption(issue)
    if st.button("I see the genuine branching", key=f"{instance_id}_ack") and not is_det:
        _mark(instance_id)
        case_file.set_arc12_nondeterminism_analysis(_CASE.id, "The constructed NPDA for w-wR genuinely branches at every push, guessing the midpoint.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed real, structural nondeterminism in the constructed machine.")


def _render_existential(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "existential")
    st.markdown("#### ∃ Existential Acceptance")
    choice = st.radio("An NPDA accepts a string if:",
                       ["Every computation branch accepts.", "AT LEAST ONE computation branch accepts."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("AT LEAST ONE"):
            _mark(instance_id)
            st.success("Correct - exactly like NFA acceptance in Arc 4.")
        else:
            st.warning("Reconsider - most branches for a wrong midpoint guess WILL fail; that's expected.")
    if is_complete(instance_id):
        st.caption("✓ Stated existential acceptance correctly.")


def _render_compare_arc9(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "comparearc9")
    st.markdown("#### 🔗 Two Independently-Built Machines, Same Language")
    construction, _ = c2p.construct_npda_from_cfg(_GRAMMAR)
    if st.button("Compare against Arc 9's hand-built machine", key=f"{instance_id}_run"):
        for w in ["", "0", "00", "0110", "0111", "010"]:
            ours = pm.check_acceptance_bounded(construction.pda, w, c2p.ACCEPTANCE_MODE, max_nodes=1500, max_depth=80).found_accepting_path
            arc9 = pm.check_acceptance_bounded(_ARC9_PDA, w, pm.ACCEPT_EMPTY_STACK, max_nodes=1500, max_depth=80).found_accepting_path
            st.markdown(f"`{w or 'ε'}`: our construction={ours}, Arc 9's hand-built machine={arc9} "
                        f"- {'✓ agree' if ours == arc9 else '✗ DISAGREE'}")
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Confirmed a systematically-constructed machine agrees with Arc 9's hand-built one.")


def _render_ambiguity_vs_nondeterminism(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "ambigvsnondeter")
    st.markdown("#### ⚠️ Ambiguity vs Nondeterminism")
    choice = st.radio("Does this machine having multiple computation branches for `0110` mean the GRAMMAR is ambiguous?",
                       ["Yes - multiple branches means multiple parse trees.",
                        "Not necessarily - machine nondeterminism (multiple computation PATHS) and grammar ambiguity "
                        "(multiple parse TREES for the same string) are different properties."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("Not necessarily"):
            _mark(instance_id)
            st.success("Correct - this grammar is actually UNAMBIGUOUS (exactly one parse tree per string), "
                       "even though its constructed NPDA branches while searching for the midpoint.")
        else:
            st.warning("Reconsider - a machine trying several guesses is not the same as a grammar having several parses.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished machine nondeterminism from grammar ambiguity.")


def _render_success_fail(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "successfail")
    st.markdown("#### ✅❌ Successful vs Failed Branches")
    construction, _ = c2p.construct_npda_from_cfg(_GRAMMAR)
    tree_result = pm.build_computation_tree(construction.pda, _TARGET, c2p.ACCEPTANCE_MODE, max_nodes=400, max_depth=60)
    verdicts = pm.tree_leaf_verdicts(construction.pda, tree_result.root, c2p.ACCEPTANCE_MODE)
    counts: dict[str, int] = {}
    for v in verdicts:
        counts[v.verdict] = counts.get(v.verdict, 0) + 1
    st.markdown(f"Leaf verdicts for `{_TARGET}`: {counts}")
    if st.button("I see both successful and failed branches", key=f"{instance_id}_ack") and counts.get("accept", 0) > 0:
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected both successful and failed real computation branches.")


def _render_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "tree")
    st.markdown("#### 🌳 The Computation Tree")
    construction, _ = c2p.construct_npda_from_cfg(_GRAMMAR)
    tree_result = pm.build_computation_tree(construction.pda, _TARGET, c2p.ACCEPTANCE_MODE, max_nodes=200, max_depth=40)
    st.plotly_chart(tg.render_tree_figure(tree_result.root, construction.pda, c2p.ACCEPTANCE_MODE), use_container_width=True, key=f"{instance_id}_tree")
    if st.button("I've inspected the real computation tree", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected a real, bounded computation tree.")


def _render_why_matters(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "whymatters")
    st.markdown("#### 🎯 Why This Matters")
    st.markdown(
        "For 0ⁿ1ⁿ, no guessing was ever needed - the machine always knew what to do next. Here, guessing is "
        "ESSENTIAL. Next mission asks: can a machine that can NEVER guess (a deterministic one) still recognize "
        "every context-free language?"
    )
    if st.button("On to the next investigation", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Connected this investigation to the upcoming DPDA/NPDA question.")
    case_file.render_summary(_CASE.id)
