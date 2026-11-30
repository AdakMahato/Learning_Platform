"""Arc 14, Mission 14.4 ("Mark, Sweep, Return") - dispatched by
config["mode"]. ALSO the "toc_tm_three_block_matcher" Sandbox signature
system (mode "sandbox_explore"). The flagship investigation: build,
execute, debug, and formally conclude the real 0^n1^n2^n Turing machine
(toc_tm_reference.build_zero_n_one_n_two_n) that Arc 13 proved no PDA/CFG
could achieve - the strongest Case #015 evidence yet.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, tm_graph, toc_tape_view, toc_tokens
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_reference as ref

_NAMESPACE = "tm_three_region_matcher"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_MACHINE = ref.ALL_REFERENCE_MACHINES["zero_n_one_n_two_n"]


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "mark_first_0")
    dispatch = {
        "mark_first_0": _render_mark_first_0,
        "search_matching_1": _render_search_matching_1,
        "search_matching_2": _render_search_matching_2,
        "return": _render_return,
        "repeat_cycle": _render_repeat_cycle,
        "detect_missing_partner": _render_detect_missing_partner,
        "detect_extra_partner": _render_detect_extra_partner,
        "detect_wrong_ordering": _render_detect_wrong_ordering,
        "acceptance_cleanup": _render_acceptance_cleanup,
        "establish_invariant": _render_establish_invariant,
        "debug_broken_transition": _render_debug_broken_transition,
        "completed_machine": _render_completed_machine,
        "sandbox_explore": _render_sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_three_region_matcher mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 14")
    renderer(config)


def _run_to_step(w: str, step: int, max_steps: int = 3000):
    return tm.run_deterministic(_MACHINE, w, max_steps=max_steps)


def _render_mark_first_0(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 1️⃣ Mark the First 0")
    w = "001122"
    result = _run_to_step(w, 5)
    toc_tokens.render_token_strip(w)
    toc_tape_view.render_tape(result.configurations[3])
    st.caption("The leftmost unmarked 0 becomes X, and the head moves right to hunt for its matching 1.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched the first 0 get marked.")


def _render_search_matching_1(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 2️⃣ Search for the Matching 1")
    w = "001122"
    result = _run_to_step(w, 5)
    step = st.slider("Step", 3, 8, 5, key=f"{instance_id}_step")
    toc_tape_view.render_tape(result.configurations[min(step, len(result.configurations) - 1)])
    st.caption("q_find1 skips remaining 0s and already-marked X/Y until it finds an unmarked 1.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched the search for the matching 1.")


def _render_search_matching_2(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 3️⃣ Search for the Matching 2")
    w = "001122"
    result = _run_to_step(w, 8)
    step = st.slider("Step", 5, 12, 8, key=f"{instance_id}_step")
    toc_tape_view.render_tape(result.configurations[min(step, len(result.configurations) - 1)])
    st.caption("q_find2 skips remaining 1s and already-marked Y/Z until it finds an unmarked 2.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched the search for the matching 2.")


def _render_return(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 4️⃣ Return to the Left")
    w = "001122"
    result = _run_to_step(w, 12)
    step = st.slider("Step", 8, 16, 12, key=f"{instance_id}_step")
    toc_tape_view.render_tape(result.configurations[min(step, len(result.configurations) - 1)])
    st.caption("q_return walks left off the edge, then steps back onto position 0 - ready for the next cycle.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched the return-to-start phase.")


def _render_repeat_cycle(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔁 Repeat the Cycle")
    w = "001122"
    result = _run_to_step(w, 0, max_steps=3000)
    step = st.slider("Full execution step", 0, len(result.configurations) - 1, 0, key=f"{instance_id}_step")
    toc_tape_view.render_tape(result.configurations[step])
    st.caption(f"Total steps for n=2: {len(result.configurations) - 1}. Final status: {toc_tape_view.status_label(result.status)}")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched the full cycle repeat for n=2.")


def _render_detect_missing_partner(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ❌ Detect a Missing Partner")
    w = "001222"  # missing a 1
    result = tm.run_deterministic(_MACHINE, w, max_steps=3000)
    toc_tokens.render_token_strip(w)
    st.markdown(f"Real result: **{toc_tape_view.status_label(result.status)}**")
    st.caption("count(0)=2, count(1)=1, count(2)=3 - the second 0 can never find its matching 1.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed a real rejection from a missing partner.")


def _render_detect_extra_partner(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ❌ Detect an Extra Partner")
    w = "0011222"  # extra 2
    result = tm.run_deterministic(_MACHINE, w, max_steps=3000)
    toc_tokens.render_token_strip(w)
    st.markdown(f"Real result: **{toc_tape_view.status_label(result.status)}**")
    st.caption("Once all 0s and 1s are matched, the leftover unmarked 2 is caught by q_find0's own leftover check.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed a real rejection from an extra symbol.")


def _render_detect_wrong_ordering(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ❌ Detect Wrong Ordering")
    w = "010212"
    result = tm.run_deterministic(_MACHINE, w, max_steps=3000)
    toc_tokens.render_token_strip(w)
    st.markdown(f"Real result: **{toc_tape_view.status_label(result.status)}**")
    st.caption("Equal counts of 0/1/2 here, but the ORDER is wrong - the machine's own order-check phase catches this before any marking begins.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed order violations are caught, not just count mismatches.")


def _render_acceptance_cleanup(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ Acceptance Cleanup")
    w = "001122"
    result = tm.run_deterministic(_MACHINE, w, max_steps=3000)
    final = result.configurations[-1]
    toc_tape_view.render_tape(final)
    st.caption("Acceptance fires only when a fresh cycle begins and finds nothing left unmarked - never early.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Confirmed acceptance only fires after a clean final check.")


def _render_establish_invariant(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📐 Establish the Invariant")
    st.info("**Invariant:** at the start of every cycle, the number of X's, Y's, and Z's already written are all equal.")
    choice = st.radio("Why does this invariant guarantee correctness when the machine finally accepts?",
                       ["It doesn't specifically guarantee anything", "If it holds AND no unmarked symbol remains, every 0 has exactly one matched 1 and one matched 2"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "exactly one matched" in choice:
            st.success("Correct - the invariant plus 'nothing left unmarked' together is exactly count(0)=count(1)=count(2).")
        else:
            st.warning("Think about what MUST be true if the X/Y/Z counts stayed equal through every cycle and nothing is left over.")
    if is_complete(instance_id):
        st.caption("✓ Stated the machine's own correctness invariant explicitly.")


def _render_debug_broken_transition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🐛 Debug a Broken Transition")
    bug_names = {
        "never_returns": "BUG 1", "reprocesses_marked_symbol": "BUG 2", "wrong_region_after_match": "BUG 3",
        "accepts_with_leftovers": "BUG 4", "loses_place_after_marking": "BUG 5",
    }
    bug_key = st.selectbox("Choose a broken variant to investigate", list(bug_names), format_func=lambda k: bug_names[k], key=f"{instance_id}_bug")
    broken = ref.ALL_FAULTY_VARIANTS[bug_key]
    w = st.selectbox("Test input", ["012", "001122", "0011222"], key=f"{instance_id}_w")
    result = tm.run_deterministic(broken, w, max_steps=500)
    st.markdown(f"Broken machine's result on {w!r}: **{toc_tape_view.status_label(result.status)}**")
    correct_result = tm.run_deterministic(_MACHINE, w, max_steps=3000)
    st.markdown(f"Correct machine's result on {w!r}: **{toc_tape_view.status_label(correct_result.status)}**")
    step = st.slider("Inspect a step of the BROKEN run", 0, len(result.configurations) - 1, len(result.configurations) - 1, key=f"{instance_id}_step")
    toc_tape_view.render_tape(result.configurations[step])
    st.caption("Use the trace above to figure out exactly where the broken machine's behavior diverges from what the invariant requires.")
    if st.button("I've identified the issue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Investigated a broken machine's real configuration trace.")


def _render_completed_machine(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏁 The Completed Machine")
    st.plotly_chart(tm_graph.render_figure(_MACHINE), use_container_width=True, key=f"{instance_id}_g")
    st.success("L(M) = {0ⁿ1ⁿ2ⁿ : n ≥ 0} - a real Turing machine recognizes exactly what Arc 13 proved no PDA or CFG could.")
    if st.button("Record in the Case File", key=f"{instance_id}_record"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        case_file.set_arc14_machine_design(_CASE_PRESSURE.id, "Mark-sweep-return three-block matcher for 0ⁿ1ⁿ2ⁿ")
        case_file.set_arc14_tape_model(_CASE_PRESSURE.id, "Single sparse tape, markers X/Y/Z over input symbols 0/1/2")
        case_file.set_arc14_marking_strategy(_CASE_PRESSURE.id, "One 0, one 1, one 2 marked per cycle; invariant: equal X/Y/Z counts at every cycle start")
    if is_complete(instance_id):
        st.caption("✓ Completed the flagship 0ⁿ1ⁿ2ⁿ Turing machine.")
    case_file.render_summary(_CASE_PRESSURE.id)


def _render_sandbox_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Three-Region Matcher")
    st.caption("Test any string over {0,1,2} against the real flagship machine.")
    w = st.text_input("Test string", value="001122", key=f"{instance_id}_w")
    if not all(c in "012" for c in w):
        st.error("Use only symbols 0, 1, 2.")
        return
    toc_tokens.render_token_strip(w)
    if st.button("Run", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        result = tm.run_deterministic(_MACHINE, w, max_steps=5000)
        st.markdown(f"Result: **{toc_tape_view.status_label(result.status)}**  ·  steps: {len(result.configurations) - 1}")
        step = st.slider("Inspect a step", 0, len(result.configurations) - 1, len(result.configurations) - 1, key=f"{instance_id}_step")
        toc_tape_view.render_tape(result.configurations[step])
        st.caption("✓ Explored the flagship machine freely.")
