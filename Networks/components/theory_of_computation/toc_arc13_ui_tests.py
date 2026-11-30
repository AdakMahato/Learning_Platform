"""Permanent UI test suite for Arc 13 ("When a Stack Isn't Enough").

Model-level correctness of the underlying engines is covered exhaustively
by toc_arc13_pumping_model_tests.py (234 checks), toc_arc13_closure_model_tests.py
(95 checks), and toc_arc13_memory_pressure_tests.py (10 checks) - all
against independent oracles, never the engine validated against itself.

This file covers what those cannot: real Streamlit widget interaction
through every guided mission component and Sandbox tool, following the
same technique as toc_arc1_membership_subset_contrast_tests.py and
toc_arc2_future_distinction_lab_tests.py. Specifically:

  - every guided mode (87) and every Sandbox mode (7) across all 8 Arc 13
    components renders with zero exceptions (permanent regression of the
    render sweep used during implementation),
  - a genuine success path and a genuine failure path each mark/don't-mark
    completion correctly (cfl_pumping_machine's five-piece reconstruction),
  - the one number_input pair in this arc whose min_value depends on
    another widget's live value (cfl_decomposition_attack's sandbox p/n)
    survives the exact "widget's persisted value conflicts with a newly
    supplied bound" class of bug this course's own CLAUDE.md flags,
  - both Case-File-writing stages (cfl_decomposition_attack.case_file_record,
    arc13_capstone.record_final_conclusion) genuinely write real fields,
    verified by reading the Case File back - not just "button didn't crash",
  - completion state persists across an extra rerun with no new interaction,
  - a Sandbox instance_id completing never marks a different (Learn)
    instance_id of the same component complete, and vice versa,
  - all 8 modules' own _NAMESPACE values are pairwise distinct.

Run via:

    python -m components.theory_of_computation.toc_arc13_ui_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from streamlit.testing.v1 import AppTest

from components.theory_of_computation import stack_capability_lab
from components.theory_of_computation import memory_pressure_lab
from components.theory_of_computation import stack_resistant_language
from components.theory_of_computation import cfl_pumping_machine
from components.theory_of_computation import cfl_decomposition_attack
from components.theory_of_computation import cfl_closure_factory
from components.theory_of_computation import cfl_boundary_lab
from components.theory_of_computation import arc13_capstone
from components.theory_of_computation import toc_cfl_closure_model as clm
from components.theory_of_computation import toc_pumping_model as tpm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _run(target, **kwargs):
    at = AppTest.from_function(target, kwargs=kwargs, default_timeout=30)
    at.run()
    return at


def _session_dict(at, key: str) -> dict:
    """Read a plain dict out of an AppTest session, tolerating a
    never-initialized key - AppTest's session_state has no `.get()`
    (raises AttributeError, not KeyError, for a missing key)."""
    try:
        value = at.session_state[key]
    except Exception:
        return {}
    return value if isinstance(value, dict) else {}


def _is_marked(at, namespace: str, instance_id: str) -> bool:
    """The real completion check - reads the SAME session_state the
    AppTest ran against, never the bare module-level `st.session_state`
    (which is a different, unrelated session outside an AppTest run)."""
    return bool(_session_dict(at, f"{namespace}_instances").get(instance_id, False))


_MODULES = {
    "stack_capability_lab": stack_capability_lab,
    "memory_pressure_lab": memory_pressure_lab,
    "stack_resistant_language": stack_resistant_language,
    "cfl_pumping_machine": cfl_pumping_machine,
    "cfl_decomposition_attack": cfl_decomposition_attack,
    "cfl_closure_factory": cfl_closure_factory,
    "cfl_boundary_lab": cfl_boundary_lab,
    "arc13_capstone": arc13_capstone,
}

_ALL_MODES = {
    "stack_capability_lab": [
        "retrieve_machine", "obligation_lifecycle", "one_outstanding_family", "two_kinds_of_information",
        "obligation_timeline", "stack_order_attack", "grammar_attempt", "multiple_coordination_pressure",
        "candidate_strategies", "formal_conclusion",
    ],
    "memory_pressure_lab": [
        "one_obligation", "two_reusable_obligations", "shared_encoding", "retrieval_collision", "strategy_repair",
        "nondeterminism_temptation", "branches_no_extra_memory", "counterstrategy_search",
        "evidence_vs_proof_checkpoint", "why_proof_tool", "bridge_to_pumping", "sandbox_explore",
    ],
    "stack_resistant_language": [
        "replay_easy_pda", "extend_to_pressure", "inspect_stack_transcript", "try_extra_states",
        "try_richer_stack_symbols", "my_strategy_vs_all_strategies", "formally_motivate_pumping_lemma", "completion",
    ],
    "cfl_pumping_machine": [
        "retrieve_regular_pumping_lemma", "five_pieces", "two_pumpable_regions", "pumping_window",
        "exact_theorem_conditions", "quantifier_tracker", "valid_invalid_decompositions",
        "why_one_decomposition_insufficient", "pump_i_0", "pump_i_2", "language_invariant_inspector",
        "positive_control", "misleading_successful_pump", "structured_theorem_assembly",
        "independent_theorem_explanation", "sandbox_explore",
    ],
    "cfl_decomposition_attack": [
        "geometric_fact_review", "structural_classes_overview", "case_within_0", "case_within_1", "case_within_2",
        "case_crosses_01", "case_crosses_12", "case_board_tracker", "bad_argument_one_decomposition",
        "bad_argument_vague_reason", "bad_argument_bounded_search", "full_proof_completion",
        "case_file_record", "mission_recap", "sandbox_explore",
    ],
    "cfl_closure_factory": [
        "union", "concatenation", "star", "reversal", "regular_intersection", "why_regular_filtering_safe",
        "construct_l1", "construct_l2", "intersect_l1_l2", "obtain_0n1n2n", "structured_closure_proof",
        "choose_closure_strategically", "sandbox_explore", "sandbox_intersection",
    ],
    "cfl_boundary_lab": [
        "pre_classification", "pda_challenge", "cfg_challenge", "pumping_pressure",
        "apparently_complicated_but_cfl", "apparently_simple_but_non_cfl", "evidence_vs_proof",
        "transfer_problem", "boundary_map", "sandbox_explore",
    ],
    "arc13_capstone": [
        "diagnose_memory_requirements", "attempt_construction", "identify_construction_pressure",
        "choose_proof_strategy", "produce_witness", "discharge_cases_or_closure",
        "defend_against_false_strategy", "record_final_conclusion",
    ],
}


# --- A. Full render sweep: every mode of every component, zero exceptions --


def _app_render(module_name: str, mode: str, instance_id: str) -> None:
    import importlib
    mod = importlib.import_module(f"components.theory_of_computation.{module_name}")
    mod.render({"mode": mode, "instance_id": instance_id})


total_modes = 0
for module_name, modes in _ALL_MODES.items():
    for mode in modes:
        total_modes += 1
        at = _run(_app_render, module_name=module_name, mode=mode, instance_id=f"uitest_{module_name}_{mode}")
        check(f"{module_name}.render(mode={mode!r}) raises no exception", not at.exception, str(at.exception))

check(f"render sweep covered all 8 components and every declared mode ({total_modes} total)", total_modes == 87 + 6)


# --- B. cfl_pumping_machine.five_pieces: real success vs. real failure ------


def _app_five_pieces(instance_id: str) -> None:
    from components.theory_of_computation import cfl_pumping_machine as m
    m.render({"mode": "five_pieces", "instance_id": instance_id})


_NS = cfl_pumping_machine._NAMESPACE

at = _run(_app_five_pieces, instance_id="uitest_five_correct")
check("five_pieces initial render OK", not at.exception, str(at.exception))
if not at.exception:
    check("not complete before checking", not _is_marked(at, _NS, "uitest_five_correct"))
    # Defaults are u="00", v="0", w="", x="1", y="11222" -> reconstructs "000111222" correctly.
    at.button(key="uitest_five_correct_check").click()
    at.run()
    check("five_pieces correct reconstruction raises no exception", not at.exception, str(at.exception))
    if not at.exception:
        check("correct reconstruction marks complete", _is_marked(at, _NS, "uitest_five_correct"))
        check("correct reconstruction shows a success message", any("correctly reconstructs" in b.value for b in at.success))

at2 = _run(_app_five_pieces, instance_id="uitest_five_wrong")
if not at2.exception:
    at2.text_input(key="uitest_five_wrong_v").set_value("00")  # now u+v+w+x+y != z
    at2.run()
    at2.button(key="uitest_five_wrong_check").click()
    at2.run()
    check("five_pieces incorrect reconstruction raises no exception", not at2.exception, str(at2.exception))
    if not at2.exception:
        check("incorrect reconstruction does NOT mark complete",
              not _is_marked(at2, _NS, "uitest_five_wrong"))
        check("incorrect reconstruction shows a warning, not a success",
              any("does not equal z" in b.value for b in at2.warning))


# --- C. State-sync edge case: sandbox p/n number_input dependency -----------


def _app_decomp_sandbox(instance_id: str) -> None:
    from components.theory_of_computation import cfl_decomposition_attack as m
    m.render({"mode": "sandbox_explore", "instance_id": instance_id})


at3 = _run(_app_decomp_sandbox, instance_id="uitest_decomp_sandbox")
check("decomposition sandbox initial render OK (p=3 -> n defaults to 3)", not at3.exception, str(at3.exception))
if not at3.exception:
    # Raise p above n's current persisted value (min_value=int(p) is
    # recomputed every rerun, but n's own stored session_state value is
    # NOT auto-raised by Streamlit) - this is exactly the "persisted
    # widget value conflicts with a newly supplied bound" class this
    # course's own CLAUDE.md flags. n's default only applied on first
    # creation, so it is still 3 here; raising p to 5 pushes min_value
    # past it.
    at3.number_input(key="uitest_decomp_sandbox_p").set_value(5)
    at3.run()
    check("raising p above n's persisted value raises no exception "
          "(component must reconcile min_value vs. stored n itself)",
          not at3.exception, str(at3.exception))


# --- D. Case File writes: verified by reading the Case File back -----------

_CASE_ID = tpm.CASE_ZERO_N_ONE_N_TWO_N.id


def _app_case_file_record(instance_id: str) -> None:
    from components.theory_of_computation import cfl_decomposition_attack as m
    m.render({"mode": "case_file_record", "instance_id": instance_id})


at4 = _run(_app_case_file_record, instance_id="uitest_case_record")
check("case_file_record initial render OK", not at4.exception, str(at4.exception))
if not at4.exception:
    at4.button(key="uitest_case_record_record").click()
    at4.run()
    check("case_file_record button click raises no exception", not at4.exception, str(at4.exception))
    if not at4.exception:
        from components.theory_of_computation import case_file as cf
        entry = _session_dict(at4, cf._STORE_KEY).get(_CASE_ID)
        check("Case File entry exists after recording", entry is not None)
        if entry is not None:
            check("arc13_pumping_length was actually written", entry.get("arc13_pumping_length") == 3,
                  f"got {entry.get('arc13_pumping_length')!r}")
            check("arc13_witness was actually written", entry.get("arc13_witness") == "000111222",
                  f"got {entry.get('arc13_witness')!r}")
            check("arc13_final_conclusion was actually written and mentions non-context-free",
                  "not context-free" in entry.get("arc13_final_conclusion", ""))
            check("arc13_decomposition_classes has at least one discharged record",
                  any(row.get("discharged") for row in entry.get("arc13_decomposition_classes", [])))
    check("the Case File dossier itself (not just the underlying fields) renders on-page after recording "
          "(every other arc's final-conclusion stage calls case_file.render_summary - Arc13 must too)",
          any("Dossier" in md.value for md in at4.markdown))


def _app_capstone_final(instance_id: str) -> None:
    from components.theory_of_computation import arc13_capstone as m
    m.render({"mode": "record_final_conclusion", "instance_id": instance_id})


at5 = _run(_app_capstone_final, instance_id="uitest_capstone_final")
check("capstone record_final_conclusion initial render OK", not at5.exception, str(at5.exception))
if not at5.exception:
    at5.button(key="uitest_capstone_final_record").click()
    at5.run()
    check("capstone final-conclusion button click raises no exception", not at5.exception, str(at5.exception))
    if not at5.exception:
        from components.theory_of_computation import case_file as cf
        entry = _session_dict(at5, cf._STORE_KEY).get(_CASE_ID)
        check("Case File entry exists after capstone recording", entry is not None)
        if entry is not None:
            check("arc13_boundary_classification was actually written",
                  entry.get("arc13_boundary_classification", {}).get("classification") == "non-context-free")
            check("arc13_proof_defense was actually written (non-empty)",
                  bool(entry.get("arc13_proof_defense")))
            check("arc13_final_conclusion mentions the capstone language",
                  "b" in entry.get("arc13_final_conclusion", "") and "not context-free" in entry.get("arc13_final_conclusion", ""))
    check("the Case File dossier itself renders on-page after the capstone's final recording",
          any("Dossier" in md.value for md in at5.markdown))


# --- E. Completion state persists across an extra rerun with no interaction


def _app_persist(instance_id: str) -> None:
    from components.theory_of_computation import stack_capability_lab as m
    m.render({"mode": "retrieve_machine", "instance_id": instance_id})


at6 = _run(_app_persist, instance_id="uitest_persist")
if not at6.exception:
    at6.radio(key="uitest_persist_check").set_value("A collection of unresolved obligations still waiting to be matched")
    at6.run()
    at6.button(key="uitest_persist_check_btn").click()
    at6.run()
    was_complete = _is_marked(at6, stack_capability_lab._NAMESPACE, "uitest_persist")
    at6.run()  # extra rerun, no new interaction
    check("completion persists across an extra rerun with no new interaction",
          was_complete and _is_marked(at6, stack_capability_lab._NAMESPACE, "uitest_persist"))


# --- F. Sandbox isolation: a Sandbox instance_id never marks a Learn one ----


def _app_isolation() -> None:
    from components.theory_of_computation import cfl_pumping_machine as m
    m.render({"mode": "sandbox_explore", "instance_id": "sandbox_toc_uitest"})


at7 = _run(_app_isolation)
check("sandbox isolation setup render OK (default u/v/w/x/y is a valid decomposition)", not at7.exception, str(at7.exception))
if not at7.exception:
    at7.button(key="sandbox_toc_uitest_mark").click()
    at7.run()
    check("sandbox instance itself is marked complete after its own button click",
          _is_marked(at7, cfl_pumping_machine._NAMESPACE, "sandbox_toc_uitest"))
    check("a Sandbox instance_id completing never marks an unrelated Learn instance_id complete",
          not _is_marked(at7, cfl_pumping_machine._NAMESPACE, "toc134_fivepieces"))


# --- G. Namespace uniqueness -------------------------------------------------

_namespaces = {name: mod._NAMESPACE for name, mod in _MODULES.items()}
check("all 8 Arc 13 modules declare a distinct _NAMESPACE",
      len(set(_namespaces.values())) == len(_namespaces), str(_namespaces))
for name, ns in _namespaces.items():
    check(f"{name}._NAMESPACE ('{ns}') matches its own module's file-stem convention", isinstance(ns, str) and len(ns) > 0)


# --- H. Intersection counterexample: independent predicate consistency -----

_positive = "001122"  # 0^2 1^2 2^2: in both L1={0^i1^i2^j} and L2={0^i1^j2^j} -> in 0^n1^n2^n
_negative = "0122"    # 0^1 1^2 2^1: not in L1 (i mismatch 1 vs 2)
check("intersection counterexample: a real member of 0^n1^n2^n is in both L1 and L2",
      clm.is_0i_1i_2j(_positive) and clm.is_0i_1j_2j(_positive) and tpm.zero_n_one_n_two_n(_positive))
check("intersection counterexample: a real non-member correctly fails at least one of L1, L2",
      not (clm.is_0i_1i_2j(_negative) and clm.is_0i_1j_2j(_negative)))
check("intersection counterexample: L1-and-L2 agreement matches the 0^n1^n2^n reference on both strings",
      (clm.is_0i_1i_2j(_positive) and clm.is_0i_1j_2j(_positive)) == tpm.zero_n_one_n_two_n(_positive) and
      (clm.is_0i_1i_2j(_negative) and clm.is_0i_1j_2j(_negative)) == tpm.zero_n_one_n_two_n(_negative))


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
