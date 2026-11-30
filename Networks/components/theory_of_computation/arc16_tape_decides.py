"""Arc 16, Mission 16.5 ("A Tape Can Still Decide It") - dispatched by
config["mode"]. Reuses the SAME w#w language (spec S11's own instruction),
now decided by the real `toc_arc16_ww_machine.build_ww_decider` TM -
demonstrating expressiveness (CFL) and decidability are different axes.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_arc16_ww_machine as ww
from components.theory_of_computation import toc_arc16_case_pool as pool
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "arc16_tape_decides"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_SPEC = pool.CASE_DNCFL
_MACHINE = ww.build_ww_decider()


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "reopen_prior_result")
    dispatch = {
        "reopen_prior_result": _reopen_prior_result,
        "what_cfl_failure_does_not_imply": _what_cfl_failure_does_not_imply,
        "design_tm_strategy": _design_tm_strategy,
        "mark_compare_symbols": _mark_compare_symbols,
        "handle_unequal_halves": _handle_unequal_halves,
        "handle_missing_multiple_delimiters": _handle_missing_multiple_delimiters,
        "execute_real_tm": _execute_real_tm,
        "test_positive_negative_cases": _test_positive_negative_cases,
        "show_halts_on_every_input": _show_halts_on_every_input,
        "reconcile_boundary": _reconcile_boundary,
        "update_case_file_boundary": _update_case_file_boundary,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown arc16_tape_decides mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 16")
    renderer(config)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _caption_done(instance_id: str, text: str) -> None:
    if is_complete(instance_id):
        st.caption(f"✓ {text}")


def _reopen_prior_result(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reopen")
    st.markdown("#### \U0001F4C2 Reopen the Prior Result")
    st.markdown(f"Mission 16.4 proved {_SPEC.problem_statement.split(' - ')[0]} is NOT context-free.")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Reopened the prior non-context-free result.")


def _what_cfl_failure_does_not_imply(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "notimply")
    st.markdown("#### ❓ What Does 'Not Context-Free' NOT Imply?")
    choice = st.radio("Does 'not context-free' automatically mean 'undecidable'?",
                       ["No - expressiveness (which grammar class generates it) and decidability (whether any "
                        "algorithm can decide it) are different questions entirely.",
                        "Yes - if a PDA can't do it, no algorithm can."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - this is the central point of this mission.")
        else:
            st.warning("Reconsider.")
    _caption_done(instance_id, "Rejected the 'not CFL implies undecidable' misconception.")


def _design_tm_strategy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "strategy")
    st.markdown("#### \U0001F9E0 Design a TM Strategy")
    st.markdown("Idea: mark the leftmost unmarked symbol before '#', then cross '#' to find and mark the "
                "corresponding leftmost unmarked symbol after '#', comparing them - repeat, then return to start.")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Designed the mark-and-compare TM strategy.")


def _mark_compare_symbols(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "markcompare")
    st.markdown("#### ✅ Mark and Compare Symbols")
    w = st.text_input("Trace a small example (real TM execution):", value="01#01", key=f"{instance_id}_w")
    if st.button("Run", key=f"{instance_id}_run"):
        run = tm.run_deterministic(_MACHINE, w, 2000)
        st.code(f"real TM run on {w!r}: {run.status} after {len(run.configurations)-1} steps")
        if run.status in (tm.STATUS_ACCEPTED, tm.STATUS_REJECTED):
            _mark(instance_id)
    _caption_done(instance_id, "Traced the real mark-and-compare execution.")


def _handle_unequal_halves(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "unequal")
    st.markdown("#### ⚠️ Handle Unequal Halves")
    w = st.text_input("Try halves of different length (real TM execution):", value="01#0", key=f"{instance_id}_w")
    if st.button("Run", key=f"{instance_id}_run"):
        run = tm.run_deterministic(_MACHINE, w, 2000)
        st.code(f"real TM run on {w!r}: {run.status}")
        if run.status == tm.STATUS_REJECTED:
            _mark(instance_id)
    _caption_done(instance_id, "Confirmed the machine correctly rejects unequal-length halves.")


def _handle_missing_multiple_delimiters(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "delimiters")
    st.markdown("#### ⚠️ Handle Missing/Multiple Delimiters")
    w = st.text_input("Try a string with zero or two '#' symbols:", value="01#01#01", key=f"{instance_id}_w")
    if st.button("Run", key=f"{instance_id}_run"):
        run = tm.run_deterministic(_MACHINE, w, 2000)
        st.code(f"real TM run on {w!r}: {run.status}")
        if run.status == tm.STATUS_REJECTED:
            _mark(instance_id)
    _caption_done(instance_id, "Confirmed the machine correctly handles malformed delimiter cases.")


def _execute_real_tm(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "execute")
    st.markdown("#### ▶️ Execute the Actual TM")
    w = st.text_input("Input:", value="0110010#0110010", key=f"{instance_id}_w")
    if st.button("Run", key=f"{instance_id}_run"):
        run = tm.run_deterministic(_MACHINE, w, 5000)
        expected = _SPEC.membership_predicate(w)
        got = run.status == tm.STATUS_ACCEPTED
        st.code(f"{run.status} after {len(run.configurations)-1} steps (independent predicate: {expected})")
        if got == expected:
            case_file.set_arc16_construction(_CASE.id, f"Real mark-and-compare TM decider for {_SPEC.id}.")
            _mark(instance_id)
    _caption_done(instance_id, "Executed the real TM decider.")


def _test_positive_negative_cases(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "testcases")
    st.markdown("#### \U0001F9EA Test Positive and Negative Cases")
    mismatches = 0
    for w in ["#", "0#0", "01#01", "0#1", "01#0", "0110010#0110010", "0110010#0110011"]:
        run = tm.run_deterministic(_MACHINE, w, 3000)
        expected = _SPEC.membership_predicate(w)
        got = run.status == tm.STATUS_ACCEPTED
        if got != expected:
            mismatches += 1
        st.code(f"{w!r}: {run.status} (expected member={expected}) {'OK' if got==expected else 'MISMATCH'}")
    if mismatches == 0 and st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Tested a real battery of positive and negative cases.")


def _show_halts_on_every_input(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "halts")
    st.markdown("#### ⏱️ Show It Halts on Every Input")
    st.markdown("Every phase (validation, mark, seek, return, verify) strictly makes progress toward either an "
                "accept or a reject state, and the mark-and-compare loop can run at most once per input symbol - "
                "so this machine halts on every input, by construction.")
    if st.button("Continue", key=f"{instance_id}_ack"):
        _mark(instance_id)
    _caption_done(instance_id, "Confirmed the machine halts on every input.")


def _reconcile_boundary(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "reconcile")
    st.markdown("#### \U0001F9E9 Reconcile: Not CFL, But Decidable")
    if st.button("This language is NOT context-free, but IS decidable", key=f"{instance_id}_record"):
        case_file.set_arc16_final_classification(_CASE.id, f"{_SPEC.id}: DECIDABLE (real TM constructed, halts "
                                                            f"on every tested input) but NOT CONTEXT-FREE (Mission 16.4).")
        _mark(instance_id)
    _caption_done(instance_id, "Reconciled the two results.")


def _update_case_file_boundary(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "updateboundary")
    st.markdown("#### \U0001F5FA️ Update the Case File Boundary Classification")
    if st.button("Record in Case File", key=f"{instance_id}_record"):
        case_file.set_arc16_evidence(_CASE.id, f"{_SPEC.id}: expressiveness (CFL) and decidability are independent axes - "
                                               f"this language sits in DECIDABLE minus CONTEXT_FREE.")
        _mark(instance_id)
    _caption_done(instance_id, "Updated the boundary classification.")
    case_file.render_summary(_CASE.id)
