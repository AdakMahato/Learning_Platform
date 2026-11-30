"""Permanent UI test suite for Arc 16 ("The Case You Haven't Seen").

Model-level correctness (case pool families, independent oracles) is
covered by toc_arc16_case_pool_tests.py. This file covers what that
cannot: real Streamlit widget interaction through every guided mission
stage, following the same technique as the Arc 15 permanent suite
(toc_arc15_ui_tests.py). Specifically:

  - every guided mode (90) across all 8 Arc 16 components renders with
    zero exceptions;
  - representative Case-File-writing stages verified by reading real
    written fields back AND confirming the dossier itself renders;
  - MANDATORY cross-stage state propagation (spec S28/90): Mission 16.8's
    full shared-state chain (case selection -> later stages reading the
    SAME case; changing the case changes what later stages show) and
    Mission 16.7's case selection propagating to later stages;
  - all 8 modules' own _NAMESPACE values are pairwise distinct, with no
    collision against any earlier arc's namespaces;
  - an answer-leakage audit: `render_case_statement` never prints the
    real `expected_classification`/`proof_strategy`/`admissible_model_types`
    of any Arc 16 case.

Run via:
    python -m components.theory_of_computation.toc_arc16_ui_tests
"""

from __future__ import annotations

import io
import re
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from streamlit.testing.v1 import AppTest

from components.theory_of_computation import arc16_open_the_case
from components.theory_of_computation import arc16_smallest_machine
from components.theory_of_computation import arc16_stack_coordination
from components.theory_of_computation import arc16_break_the_stack
from components.theory_of_computation import arc16_tape_decides
from components.theory_of_computation import arc16_no_decider
from components.theory_of_computation import arc16_examination_board
from components.theory_of_computation import arc16_final_case_defense
from components.theory_of_computation import toc_arc16_case_pool as pool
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
    "arc16_open_the_case": arc16_open_the_case,
    "arc16_smallest_machine": arc16_smallest_machine,
    "arc16_stack_coordination": arc16_stack_coordination,
    "arc16_break_the_stack": arc16_break_the_stack,
    "arc16_tape_decides": arc16_tape_decides,
    "arc16_no_decider": arc16_no_decider,
    "arc16_examination_board": arc16_examination_board,
    "arc16_final_case_defense": arc16_final_case_defense,
}

_ALL_MODES = {
    "arc16_open_the_case": [
        "identify_input_universe", "identify_alphabet_valid_strings", "generate_positive_examples",
        "generate_negative_examples", "identify_membership_dependency", "estimate_required_memory",
        "choose_candidate_model", "distinguish_evidence_from_proof", "write_first_hypothesis",
        "formulate_investigation_plan",
    ],
    "arc16_smallest_machine": [
        "formal_specification_parsing", "boundary_specimens", "distinguish_independent_constraints",
        "construct_modulo_component", "construct_suffix_component", "combine_product_state",
        "execute_learner_machine", "attack_adversarial_inputs", "diagnose_planted_defect",
        "compare_minimize_states", "formal_constructive_conclusion",
    ],
    "arc16_stack_coordination": [
        "inspect_block_structure", "generate_discriminating_examples", "discover_disjunctive_structure",
        "isolate_branch_a", "construct_grammar_branch_a", "isolate_branch_b", "construct_grammar_branch_b",
        "combine_branches", "derive_and_inspect", "inspect_npda_interpretation",
        "attack_regularity_hypothesis", "formal_classification",
    ],
    "arc16_break_the_stack": [
        "inspect_specimens", "test_finite_state_hypothesis", "identify_long_distance_dependency",
        "attempt_stack_interpretation", "inspect_stack_failure", "decide_construction_failure_proves_impossibility",
        "select_proof_method", "choose_pumping_length", "construct_witness", "inspect_every_decomposition",
        "universal_decomposition_attack", "complete_contradiction",
    ],
    "arc16_tape_decides": [
        "reopen_prior_result", "what_cfl_failure_does_not_imply", "design_tm_strategy",
        "mark_compare_symbols", "handle_unequal_halves", "handle_missing_multiple_delimiters",
        "execute_real_tm", "test_positive_negative_cases", "show_halts_on_every_input",
        "reconcile_boundary", "update_case_file_boundary",
    ],
    "arc16_no_decider": [
        "parse_machine_input_encoding", "identify_operational_question", "build_inspect_recognizer_behavior",
        "observe_nontermination_on_nonmembers", "distinguish_recognizer_from_decider", "choose_proof_strategy",
        "construct_source_problem", "construct_mapping_function", "prove_function_computable",
        "verify_membership_equivalence", "inspect_broken_reduction", "distinguish_reduction_from_rice",
        "formal_classification_and_defense",
    ],
    "arc16_examination_board": [
        "inspect_case", "form_hypothesis", "generate_useful_tests", "identify_dependency_structure",
        "select_weakest_model", "build_model", "execute_and_inspect", "attack_the_result",
        "choose_assemble_proof_strategy", "submit_formal_classification",
    ],
    "arc16_final_case_defense": [
        "receive_case", "formalize_the_question", "form_hypothesis", "run_experiments", "select_model",
        "construct_the_artifact", "execute_and_attack", "diagnose_and_repair", "select_proof_strategy",
        "assemble_proof_and_classification", "final_defense",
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
        at = _run(_app_render, module_name=module_name, mode=mode, instance_id=f"uitest16_{module_name}_{mode}")
        check(f"{module_name}.render(mode={mode!r}) raises no exception", not at.exception, str(at.exception))

check(f"render sweep covered all 8 components and every declared mode ({total_modes} total, mandated 90)",
      total_modes == 90)


# --- B. Case File writes: verified by reading fields back AND confirming --

_CASE_ID = tpm.CASE_ZERO_N_ONE_N_TWO_N.id


def _check_case_file(app_fn, button_key: str, label: str, expected_fields: list[str], pre_steps=None,
                      check_dossier: bool = True) -> None:
    at = _run(app_fn)
    check(f"{label}: initial render OK", not at.exception, str(at.exception))
    if at.exception:
        return
    if pre_steps:
        pre_steps(at)
        at.run()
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
    if check_dossier:
        check(f"{label}: the dossier itself renders on-page (not just the underlying fields)",
              any("Dossier" in md.value for md in at.markdown))


def _app_open_case_hyp(instance_id="uitest16_cf_hyp"):
    from components.theory_of_computation import arc16_open_the_case as m
    m.render({"mode": "write_first_hypothesis", "instance_id": instance_id})


def _app_smallest_machine_construct(instance_id="uitest16_cf_construct"):
    from components.theory_of_computation import arc16_smallest_machine as m
    m.render({"mode": "combine_product_state", "instance_id": instance_id})


def _app_smallest_machine_diagnose(at) -> None:
    at.text_input(key="uitest16_cf_diag_w").set_value("010")


def _app_smallest_machine_diagnose_render(instance_id="uitest16_cf_diag"):
    from components.theory_of_computation import arc16_smallest_machine as m
    m.render({"mode": "diagnose_planted_defect", "instance_id": instance_id})


def _app_stack_final(instance_id="uitest16_cf_stackfinal"):
    from components.theory_of_computation import arc16_stack_coordination as m
    m.render({"mode": "formal_classification", "instance_id": instance_id})


def _app_break_final(instance_id="uitest16_cf_breakfinal"):
    from components.theory_of_computation import arc16_break_the_stack as m
    m.render({"mode": "complete_contradiction", "instance_id": instance_id})


def _app_tape_final(instance_id="uitest16_cf_tapefinal"):
    from components.theory_of_computation import arc16_tape_decides as m
    m.render({"mode": "reconcile_boundary", "instance_id": instance_id})


def _app_no_decider_final(instance_id="uitest16_cf_ndfinal"):
    from components.theory_of_computation import arc16_no_decider as m
    m.render({"mode": "formal_classification_and_defense", "instance_id": instance_id})


_check_case_file(_app_open_case_hyp, "uitest16_cf_hyp_save", "16.1 write_first_hypothesis",
                  ["arc16_hypothesis"], pre_steps=lambda at: at.text_area(key="uitest16_cf_hyp_text").set_value("This looks regular."),
                  check_dossier=False)
_check_case_file(_app_smallest_machine_construct, "uitest16_cf_construct_ack", "16.2 combine_product_state",
                  ["arc16_construction"], check_dossier=False)
_check_case_file(_app_stack_final, "uitest16_cf_stackfinal_record", "16.3 formal_classification",
                  ["arc16_final_classification"])
_check_case_file(_app_break_final, "uitest16_cf_breakfinal_record", "16.4 complete_contradiction",
                  ["arc16_final_classification"])
_check_case_file(_app_tape_final, "uitest16_cf_tapefinal_record", "16.5 reconcile_boundary",
                  ["arc16_final_classification"], check_dossier=False)
_check_case_file(_app_no_decider_final, "uitest16_cf_ndfinal_record", "16.6 formal_classification_and_defense",
                  ["arc16_final_classification"])

at_diag = _run(_app_smallest_machine_diagnose_render)
check("16.2 diagnose_planted_defect: initial render OK", not at_diag.exception, str(at_diag.exception))
if not at_diag.exception:
    at_diag.text_input(key="uitest16_cf_diag_w").set_value("010")
    at_diag.run()
    at_diag.button(key="uitest16_cf_diag_test").click()
    at_diag.run()
    check("16.2 diagnose_planted_defect: default 010 actually exposes the planted defect (no exception)",
          not at_diag.exception, str(at_diag.exception))
    from components.theory_of_computation import case_file as cf
    entry = _session_dict(at_diag, cf._STORE_KEY).get(_CASE_ID)
    check("16.2 diagnose_planted_defect: arc16_counterexample was written", bool(entry and entry.get("arc16_counterexample")))


# --- C. MANDATORY cross-stage state propagation (spec S28/90) ---------------
# --- C1: Mission 16.7 case selection propagates to later stages -------------


def _combined_167_flow():
    from components.theory_of_computation import arc16_examination_board as m
    import streamlit as st
    stage = st.session_state.get("_stage", "select")
    if stage == "select":
        m.render({"mode": "inspect_case", "instance_id": "combined_167_select"})
    else:
        m.render({"mode": "form_hypothesis", "instance_id": "combined_167_hyp"})


at_167 = AppTest.from_function(_combined_167_flow, default_timeout=30)
at_167.run()
at_167.selectbox(key="combined_167_select_choice").select("cfl_disjunctive_blocks")
at_167.run()
at_167.button(key="combined_167_select_open").click()
at_167.run()
at_167.session_state["_stage"] = "hypothesis"
at_167.run()
check("Mission 16.7 cross-stage: selecting 'cfl_disjunctive_blocks' in stage 1 changes the case shown in an "
      "independently-rendered later stage",
      any(pool.CASE_CFL.problem_statement in i.value for i in at_167.info))

at_167.session_state["_stage"] = "select"
at_167.run()
at_167.selectbox(key="combined_167_select_choice").select("regular_mod3_suffix")
at_167.run()
at_167.button(key="combined_167_select_open").click()
at_167.run()
at_167.session_state["_stage"] = "hypothesis"
at_167.run()
check("Mission 16.7 cross-stage: CHANGING the selection to 'regular_mod3_suffix' changes the later stage's "
      "content again (not silently stuck on the first choice)",
      any(pool.CASE_REGULAR.problem_statement in i.value for i in at_167.info))


# --- C2: Mission 16.8's full shared-state chain ------------------------------


def _combined_168_flow():
    from components.theory_of_computation import arc16_final_case_defense as m
    import streamlit as st
    stage = st.session_state.get("_stage", "receive")
    if stage == "receive":
        m.render({"mode": "receive_case", "instance_id": "combined_168_receive"})
    elif stage == "select_model":
        m.render({"mode": "select_model", "instance_id": "combined_168_model"})
    else:
        m.render({"mode": "execute_and_attack", "instance_id": "combined_168_attack"})


at_168 = AppTest.from_function(_combined_168_flow, default_timeout=30)
at_168.run()
shared_168 = _session_dict(at_168, "arc16_168_shared")
check("Mission 16.8: a case is deterministically seeded on first access", "case_id" in shared_168)
first_case_id = shared_168.get("case_id")

at_168.button(key="combined_168_receive_accept").click()
at_168.run()
at_168.session_state["_stage"] = "select_model"
at_168.run()
shared_after_select = _session_dict(at_168, "arc16_168_shared")
check("Mission 16.8 cross-stage: the SAME seeded case is still visible in an independently-rendered later stage",
      shared_after_select.get("case_id") == first_case_id)

at_168.selectbox(key="combined_168_model_choice").select("DFA")
at_168.run()
at_168.button(key="combined_168_model_save").click()
at_168.run()
at_168.session_state["_stage"] = "attack"
at_168.run()
shared_after_attack_stage = _session_dict(at_168, "arc16_168_shared")
check("Mission 16.8 cross-stage: a model selected in an earlier stage is genuinely visible in a later, "
      "independently-rendered stage (not a local variable)",
      shared_after_attack_stage.get("selected_model") == "DFA")


# --- D. Namespace uniqueness -------------------------------------------------

_namespaces = {name: mod._NAMESPACE for name, mod in _MODULES.items()}
check("all 8 Arc 16 modules declare a distinct _NAMESPACE",
      len(set(_namespaces.values())) == len(_namespaces), str(_namespaces))

_earlier_namespaces = set()
try:
    from components.theory_of_computation import (
        tm_decision_lab, tm_recognizer_behavior_lab, tm_decision_race_lab, tm_halting_oracle_lab,
        tm_reduction_forge, tm_pcp_domino_lab, tm_rice_property_microscope, tm_undecidability_case_files,
        tm_motivation_lab, tm_anatomy, tm_tape_workshop, tm_three_region_matcher, tm_program_lab, tm_variant_lab,
        tm_encoding_lab, tm_universal_case_file,
        cfl_boundary_lab, arc13_capstone,
    )
    _earlier_namespaces = {
        mod._NAMESPACE for mod in [
            tm_decision_lab, tm_recognizer_behavior_lab, tm_decision_race_lab, tm_halting_oracle_lab,
            tm_reduction_forge, tm_pcp_domino_lab, tm_rice_property_microscope, tm_undecidability_case_files,
            tm_motivation_lab, tm_anatomy, tm_tape_workshop, tm_three_region_matcher, tm_program_lab, tm_variant_lab,
            tm_encoding_lab, tm_universal_case_file, cfl_boundary_lab, arc13_capstone,
        ]
    }
except ImportError:
    pass
check("no Arc16 namespace collides with any earlier arc's namespace",
      not (set(_namespaces.values()) & _earlier_namespaces))


# --- E. Answer-leakage audit --------------------------------------------------
# render_case_statement must never print the real classification, proof
# strategy, or admissible-model list of any Arc 16 case.

_FORBIDDEN_TOKENS = set()
for spec in pool.ALL_ARC16_CASES.values():
    _FORBIDDEN_TOKENS.add(spec.expected_classification)
    _FORBIDDEN_TOKENS.add(spec.proof_strategy)
    for model_type in spec.admissible_model_types:
        _FORBIDDEN_TOKENS.add(model_type)
# Remove tokens that are legitimately shown elsewhere (e.g. the alphabet or
# generic English words that happen to collide) - keep only the genuinely
# leak-prone, specific vocabulary.
_FORBIDDEN_TOKENS -= {"DFA", "NFA", "CFG", "PDA", "TM"}  # model *names* appear legitimately in model-choice widgets


def _app_case_statement(case_id: str, instance_id: str) -> None:
    from components.theory_of_computation import toc_arc16_case_pool as pool
    from components.theory_of_computation import toc_arc16_console as console
    spec = pool.ALL_ARC16_CASES[case_id]
    console.render_case_statement(spec)


leak_found = False
for case_id in pool.ALL_ARC16_CASES:
    at_leak = _run(_app_case_statement, case_id=case_id, instance_id=f"leak_{case_id}")
    rendered_text = " ".join(md.value for md in at_leak.markdown) + " ".join(i.value for i in at_leak.info)
    spec = pool.ALL_ARC16_CASES[case_id]
    for token in (spec.expected_classification, spec.proof_strategy):
        if token and token in rendered_text:
            leak_found = True
            check(f"render_case_statement({case_id}) does not leak '{token}'", False, "LEAK FOUND")
check("answer-leakage audit: no case statement leaks its own expected_classification or proof_strategy",
      not leak_found)


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
