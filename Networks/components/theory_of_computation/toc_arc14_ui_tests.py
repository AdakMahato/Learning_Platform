"""Permanent UI test suite for Arc 14 ("Give It a Tape").

Model-level correctness of the underlying engines is covered exhaustively
by toc_arc14_tm_model_tests.py (56 checks), toc_arc14_tm_reference_tests.py
(1281 checks, exhaustive small-length sweeps against independent oracles),
toc_arc14_tm_variants_tests.py (49 checks), and
toc_arc14_tm_encoding_universal_tests.py (85 checks) - 1471 checks total,
all against independent oracles, never the engine validated against
itself.

This file covers what those cannot: real Streamlit widget interaction
through every guided mission component and Sandbox tool, following the
same technique as the Arc 13 permanent suite
(toc_arc13_ui_tests.py). Specifically:

  - every guided mode (90) and every Sandbox mode (8) across all 8 Arc 14
    components renders with zero exceptions;
  - a genuine success path and a genuine failure path on the real
    flagship 0^n1^n2^n machine (accept vs. reject), driven through the
    real Sandbox UI;
  - the exact widget-persistence risk class CLAUDE.md flags (a slider's
    max_value shrinking below its own persisted value after switching to
    a shorter execution trace) survives with zero exception;
  - all 6 Case-File-writing stages verified by reading real written
    fields back AND confirming the dossier itself renders on-page (the
    exact bug class found and fixed during Arc 13's own freeze);
  - completion state persists across an extra rerun with no new
    interaction;
  - a Sandbox instance completing never marks an unrelated Learn instance
    complete;
  - all 8 modules' own _NAMESPACE values are pairwise distinct.

Run via:

    python -m components.theory_of_computation.toc_arc14_ui_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from streamlit.testing.v1 import AppTest

from components.theory_of_computation import tm_motivation_lab
from components.theory_of_computation import tm_anatomy
from components.theory_of_computation import tm_tape_workshop
from components.theory_of_computation import tm_three_region_matcher
from components.theory_of_computation import tm_program_lab
from components.theory_of_computation import tm_variant_lab
from components.theory_of_computation import tm_encoding_lab
from components.theory_of_computation import tm_universal_case_file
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
    try:
        value = at.session_state[key]
    except Exception:
        return {}
    return value if isinstance(value, dict) else {}


def _is_marked(at, namespace: str, instance_id: str) -> bool:
    return bool(_session_dict(at, f"{namespace}_instances").get(instance_id, False))


_MODULES = {
    "tm_motivation_lab": tm_motivation_lab,
    "tm_anatomy": tm_anatomy,
    "tm_tape_workshop": tm_tape_workshop,
    "tm_three_region_matcher": tm_three_region_matcher,
    "tm_program_lab": tm_program_lab,
    "tm_variant_lab": tm_variant_lab,
    "tm_encoding_lab": tm_encoding_lab,
    "tm_universal_case_file": tm_universal_case_file,
}

_ALL_MODES = {
    "tm_motivation_lab": [
        "retrieve_boundary", "retrieve_pda", "compare_memory_access", "write_something", "leave_and_return",
        "rewrite", "move_both_directions", "working_memory", "revisit_pattern", "formal_bridge",
    ],
    "tm_anatomy": [
        "tape", "input_alphabet", "tape_alphabet", "blank_symbol", "head", "read_write_move",
        "state", "transition", "configuration", "accept_reject_continue", "formal_tuple", "sandbox_explore",
    ],
    "tm_tape_workshop": [
        "mark_a_symbol", "scan_right", "detect_condition", "scan_left", "return_to_remembered_position",
        "introduce_work_symbols", "modify_original_input", "preserve_vs_destroy", "build_repeated_scan_pattern",
        "track_head_position", "inspect_one_transition_detail", "mini_open_ended_program", "sandbox_explore",
    ],
    "tm_three_region_matcher": [
        "mark_first_0", "search_matching_1", "search_matching_2", "return", "repeat_cycle",
        "detect_missing_partner", "detect_extra_partner", "detect_wrong_ordering", "acceptance_cleanup",
        "establish_invariant", "debug_broken_transition", "completed_machine", "sandbox_explore",
    ],
    "tm_program_lab": [
        "recognizer_vs_transformer", "unary_increment", "copy_duplicate_region", "separator_handling",
        "scan_mark_return_abstraction", "algorithmic_macro_idea", "macro_expansion", "debug_macro",
        "intentionally_looping_machine", "accept_reject_continue", "simulation_bound_vs_behavior",
        "trace_analysis", "open_ended_mini_task", "sandbox_explore", "sandbox_debugger",
    ],
    "tm_variant_lab": [
        "stay_put_move", "simulate_stay_with_lr", "multiple_tapes", "multi_tape_execution",
        "encode_multiple_tapes_on_one", "one_tape_simulation", "nondeterministic_branching",
        "existential_acceptance", "compare_convenience_vs_power", "representation_equivalence",
        "formal_conclusion", "sandbox_explore",
    ],
    "tm_encoding_lab": [
        "transition_rule_as_data", "encode_a_state", "encode_a_symbol", "encode_a_transition",
        "encode_entire_machine", "encode_machine_plus_input", "interpreter_idea", "simulate_one_step",
        "simulated_tape", "machine_as_data", "compare_direct_and_simulated", "universal_machine_concept",
        "sandbox_explore",
    ],
    "tm_universal_case_file": [
        "choose_machine", "encode_it", "choose_input", "run_direct", "run_universal",
        "compare_behaviors", "modify_encoded_machine", "test_unfamiliar_machine",
        "final_case_file_conclusion", "sandbox_explore",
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

check(f"render sweep covered all 8 components and every declared mode ({total_modes} total, 90 guided + 8 sandbox)",
      total_modes == 90 + 8)


# --- B. Flagship machine: real success (accept) vs. real failure (reject) --


def _app_matcher_sandbox(instance_id: str) -> None:
    from components.theory_of_computation import tm_three_region_matcher as m
    m.render({"mode": "sandbox_explore", "instance_id": instance_id})


at_accept = _run(_app_matcher_sandbox, instance_id="uitest_matcher_accept")
check("matcher sandbox initial render OK", not at_accept.exception, str(at_accept.exception))
if not at_accept.exception:
    at_accept.text_input(key="uitest_matcher_accept_w").set_value("001122")
    at_accept.run()
    at_accept.button(key="uitest_matcher_accept_run").click()
    at_accept.run()
    check("matcher sandbox: real ACCEPT on a well-formed 0^n1^n2^n string",
          any("ACCEPTED" in b.value for b in at_accept.markdown), str(at_accept.exception))

at_reject = _run(_app_matcher_sandbox, instance_id="uitest_matcher_reject")
if not at_reject.exception:
    at_reject.text_input(key="uitest_matcher_reject_w").set_value("0011222")
    at_reject.run()
    at_reject.button(key="uitest_matcher_reject_run").click()
    at_reject.run()
    check("matcher sandbox: real REJECT on a malformed string (extra 2)",
          any("REJECTED" in b.value for b in at_reject.markdown), str(at_reject.exception))


# --- C. Widget-persistence risk: slider max_value shrinking below its own --
# --- persisted value after switching to a shorter execution trace --------


def _app_debugger(instance_id: str) -> None:
    from components.theory_of_computation import tm_program_lab as m
    m.render({"mode": "sandbox_debugger", "instance_id": instance_id})


at_sync = _run(_app_debugger, instance_id="uitest_sync")
check("debugger sandbox initial render OK", not at_sync.exception, str(at_sync.exception))
if not at_sync.exception:
    at_sync.selectbox(key="uitest_sync_bug").select("accepts_with_leftovers")
    at_sync.run()
    at_sync.text_input(key="uitest_sync_w").set_value("0011222")
    at_sync.run()
    at_sync.slider(key="uitest_sync_step").set_value(45)
    at_sync.run()
    check("no exception after moving the step slider near its (large) max", not at_sync.exception, str(at_sync.exception))
    at_sync.selectbox(key="uitest_sync_bug").select("loses_place_after_marking")
    at_sync.run()
    at_sync.text_input(key="uitest_sync_w").set_value("012")
    at_sync.run()
    check("no exception after switching to a MUCH shorter trace while the slider's "
          "persisted value (45) now exceeds the new, smaller max_value",
          not at_sync.exception, str(at_sync.exception))


# --- D. Case File writes: verified by reading fields back AND confirming --
# --- the dossier itself renders (the exact bug class found in Arc 13) ----

_CASE_ID = tpm.CASE_ZERO_N_ONE_N_TWO_N.id


def _check_case_file(app_fn, button_key: str, label: str, expected_fields: list[str]) -> None:
    at = _run(app_fn)
    check(f"{label}: initial render OK", not at.exception, str(at.exception))
    if at.exception:
        return
    at.button(key=button_key).click()
    at.run()
    check(f"{label}: button click raises no exception", not at.exception, str(at.exception))
    if at.exception:
        return
    from components.theory_of_computation import case_file as cf
    entry = _session_dict(at, cf._STORE_KEY).get(_CASE_ID)
    check(f"{label}: Case File entry exists after recording", entry is not None)
    if entry is not None:
        for field in expected_fields:
            check(f"{label}: field '{field}' was actually written", bool(entry.get(field)), f"got {entry.get(field)!r}")
    check(f"{label}: the dossier itself renders on-page (not just the underlying fields)",
          any("Give It a Tape Dossier" in md.value for md in at.markdown))


def _app_matcher_completed(instance_id="uitest_cf_matcher"):
    from components.theory_of_computation import tm_three_region_matcher as m
    m.render({"mode": "completed_machine", "instance_id": instance_id})


def _app_program_unary(instance_id="uitest_cf_program"):
    from components.theory_of_computation import tm_program_lab as m
    m.render({"mode": "unary_increment", "instance_id": instance_id})


def _app_variant_conclusion(instance_id="uitest_cf_variant"):
    from components.theory_of_computation import tm_variant_lab as m
    m.render({"mode": "formal_conclusion", "instance_id": instance_id})


def _app_encoding_concept(instance_id="uitest_cf_encoding"):
    from components.theory_of_computation import tm_encoding_lab as m
    m.render({"mode": "universal_machine_concept", "instance_id": instance_id})


def _app_capstone_compare(instance_id="uitest_cf_compare"):
    from components.theory_of_computation import tm_universal_case_file as m
    m.render({"mode": "compare_behaviors", "instance_id": instance_id})


def _app_capstone_final(instance_id="uitest_cf_final"):
    from components.theory_of_computation import tm_universal_case_file as m
    m.render({"mode": "final_case_file_conclusion", "instance_id": instance_id})


_check_case_file(_app_matcher_completed, "uitest_cf_matcher_record", "matcher (completed_machine)",
                  ["arc14_machine_design", "arc14_tape_model", "arc14_marking_strategy"])
_check_case_file(_app_program_unary, "uitest_cf_program_mark_btn", "program (unary_increment)",
                  ["arc14_transformation_program"])
_check_case_file(_app_variant_conclusion, "uitest_cf_variant_record", "variant (formal_conclusion)",
                  ["arc14_variant"])
_check_case_file(_app_encoding_concept, "uitest_cf_encoding_record", "encoding (universal_machine_concept)",
                  ["arc14_machine_encoding", "arc14_input_encoding"])
_check_case_file(_app_capstone_compare, "uitest_cf_compare_mark_btn", "capstone (compare_behaviors)",
                  ["arc14_simulation_trace", "arc14_universal_machine"])
_check_case_file(_app_capstone_final, "uitest_cf_final_record", "capstone (final_case_file_conclusion)",
                  ["arc14_final_conclusion"])


# --- E. Completion state persists across an extra rerun with no interaction


def _app_persist(instance_id: str) -> None:
    from components.theory_of_computation import tm_anatomy as m
    m.render({"mode": "tape", "instance_id": instance_id})


at_persist = _run(_app_persist, instance_id="uitest_persist")
if not at_persist.exception:
    at_persist.selectbox(key="uitest_persist_guess").select("1")
    at_persist.run()
    at_persist.button(key="uitest_persist_check").click()
    at_persist.run()
    was_complete = _is_marked(at_persist, tm_anatomy._NAMESPACE, "uitest_persist")
    at_persist.run()  # extra rerun, no new interaction
    check("completion persists across an extra rerun with no new interaction",
          was_complete and _is_marked(at_persist, tm_anatomy._NAMESPACE, "uitest_persist"))


# --- F. Sandbox isolation: a Sandbox instance_id never marks a Learn one ----


def _app_isolation() -> None:
    from components.theory_of_computation import tm_anatomy as m
    m.render({"mode": "sandbox_explore", "instance_id": "sandbox_toc_uitest14"})


at_iso = _run(_app_isolation)
check("sandbox isolation setup render OK", not at_iso.exception, str(at_iso.exception))
if not at_iso.exception:
    at_iso.button(key="sandbox_toc_uitest14_mark").click()
    at_iso.run()
    check("sandbox instance itself is marked complete after its own button click",
          _is_marked(at_iso, tm_anatomy._NAMESPACE, "sandbox_toc_uitest14"))
    check("a Sandbox instance_id completing never marks an unrelated Learn instance_id complete",
          not _is_marked(at_iso, tm_anatomy._NAMESPACE, "toc142_tape"))


# --- G. Namespace uniqueness -------------------------------------------------

_namespaces = {name: mod._NAMESPACE for name, mod in _MODULES.items()}
check("all 8 Arc 14 modules declare a distinct _NAMESPACE",
      len(set(_namespaces.values())) == len(_namespaces), str(_namespaces))

# also confirm no collision with any Arc13 namespace already in this session
_arc13_namespaces = set()
try:
    from components.theory_of_computation import (
        stack_capability_lab, memory_pressure_lab, stack_resistant_language, cfl_pumping_machine,
        cfl_decomposition_attack, cfl_closure_factory, cfl_boundary_lab, arc13_capstone,
    )
    _arc13_namespaces = {
        stack_capability_lab._NAMESPACE, memory_pressure_lab._NAMESPACE, stack_resistant_language._NAMESPACE,
        cfl_pumping_machine._NAMESPACE, cfl_decomposition_attack._NAMESPACE, cfl_closure_factory._NAMESPACE,
        cfl_boundary_lab._NAMESPACE, arc13_capstone._NAMESPACE,
    }
except ImportError:
    pass
check("no Arc14 namespace collides with any Arc13 namespace",
      not (set(_namespaces.values()) & _arc13_namespaces))


# --- H. Universal simulation and variant comparison, exercised via UI ------


def _app_universal_compare(instance_id: str) -> None:
    from components.theory_of_computation import tm_encoding_lab as m
    m.render({"mode": "compare_direct_and_simulated", "instance_id": instance_id})


at_uni = _run(_app_universal_compare, instance_id="uitest_universal_compare")
check("universal-vs-direct comparison stage renders with no exception", not at_uni.exception, str(at_uni.exception))
if not at_uni.exception:
    at_uni.radio(key="uitest_universal_compare_pred").set_value("Yes - same final status")
    at_uni.run()
    at_uni.button(key="uitest_universal_compare_reveal").click()
    at_uni.run()
    check("universal-vs-direct comparison reports real agreement (agree: True) for the default machine/input",
          any("agree: True" in b.value for b in at_uni.code))


def _app_variant_compare(instance_id: str) -> None:
    from components.theory_of_computation import tm_variant_lab as m
    m.render({"mode": "simulate_stay_with_lr", "instance_id": instance_id})


at_var = _run(_app_variant_compare, instance_id="uitest_variant_compare")
check("stay-put simulation comparison stage renders with no exception", not at_var.exception, str(at_var.exception))


# --- I. TOC-14.8 capstone: machine/input choice propagates across stages ---
# Regression for a real bug found during the Arc 14 freeze pass: each
# capstone stage gets its OWN instance_id (toc148_choose, toc148_encode, ...)
# for widget-key/completion isolation, but "choose a machine" must still be
# visible to every later stage in the SAME mission run. The component was
# keying that choice off each stage's own instance_id, so every stage after
# "Choose a Machine" silently ignored the learner's pick and always fell
# back to the hardcoded default machine.


def _app_capstone_choose_then_encode(choose_id: str, encode_id: str) -> None:
    from components.theory_of_computation import tm_universal_case_file as m
    m.render({"mode": "choose_machine", "instance_id": choose_id})
    m.render({"mode": "encode_it", "instance_id": encode_id})


at_prop = _run(_app_capstone_choose_then_encode, choose_id="uitest_prop_choose", encode_id="uitest_prop_encode")
check("capstone choose+encode render with no exception", not at_prop.exception, str(at_prop.exception))
if not at_prop.exception:
    check("Choose a Machine defaults to 'odd_number_of_ones' (its own selectbox shows that value)",
          at_prop.selectbox(key="uitest_prop_choose_pick").value == "odd_number_of_ones")
    check("Encode It reflects the SAME machine chosen in the prior stage (q_even in the encoded string), "
          "not a hardcoded default unrelated to the learner's choice",
          any("q_even" in b.value for b in at_prop.code))

at_prop2 = _run(_app_capstone_choose_then_encode, choose_id="uitest_prop2_choose", encode_id="uitest_prop2_encode")
if not at_prop2.exception:
    at_prop2.selectbox(key="uitest_prop2_choose_pick").select("zero_n_one_n_two_n")
    at_prop2.run()
    check("switching the chosen machine to 'zero_n_one_n_two_n' changes Encode It's output too "
          "(q_check0, the flagship's own state, appears in the encoding)",
          any("q_check0" in b.value for b in at_prop2.code))


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
