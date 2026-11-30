"""The Computational Case File: Theory of Computation's persistent,
cross-mission (and, from this revision on, cross-SESSION) investigation
record (Arc 1 spec S49-51).

PERSISTENCE: live state is plain st.session_state (a dedicated,
course-scoped key) exactly like the Architecture course's own
atlas_repair_ledger precedent - but unlike that precedent, every mutation
here also durably saves through core.persistence's generic
save_course_artifact()/load_course_artifact() primitive, and the store is
hydrated from it once per session (see _maybe_hydrate/_maybe_save below).
This is NOT routed through core.persistence's mission-progress JSON
schema (core/progress_schema.py) - that schema is versioned and validated
exclusively for {mission_id: {stage_index, completed_stages, responses}}
and folding an unrelated shape into it would be real schema expansion,
not a safe extension. save_course_artifact/load_course_artifact are a
second, deliberately generic primitive (any future course's own
learner-owned artifact could use the same pair, keyed by its own
artifact_key) that reuses the exact same StorageBackend the mission-
progress lifecycle already constructs - see core/persistence.py's own
docstring on this. This keeps mission-completion state and Case File
state conceptually distinct, per CLAUDE.md S27, while still giving the
Case File the durability its own explicitly multi-arc lifecycle
(Arc 1 -> Arc 3 -> Arc 6 -> Arc 8 -> Arc 15) actually needs.

Write-function semantics are field-specific, not uniformly append-only.
The Arc 1-era history fields (`hypothesis_history`, `tested_strings`,
`positive_examples`, `negative_examples`) and their mutators (e.g.
`add_hypothesis`, `record_tested_string`) genuinely APPEND - nothing
there ever overwrites an earlier hypothesis, tested string, or example
(Arc 1 spec S12/S51), by design, so a learner's reasoning history stays
visible. Most later per-arc fields (e.g. `arc13_boundary_classification`,
`arc15_boundary_classification`, `arc16_selected_model`,
`arc16_evidence`, `arc16_counterexample`, `arc16_construction`,
`arc16_proof_method`, `arc16_final_classification`) are LATEST-VALUE
setters that overwrite on each call - they represent the case's current
state on that dimension, not a history, and overwriting is the correct,
intended behavior for them. `set_arc16_hypothesis` is the one Arc 16
field that deliberately appends (via " || THEN: ") rather than
overwrites, matching the Arc 1-era hypothesis-history convention.
Future arcs will read and extend the same case entries this module
creates - the plain-dict shape does not prevent a later arc from adding
its own keys to the same entry.
"""

from __future__ import annotations

import json
from typing import Any

import streamlit as st

from components.theory_of_computation import toc_model as m

_STORE_KEY = "toc_case_file"
_ARTIFACT_KEY = "case_file"
_HYDRATED_SESSION_KEY = "_toc_case_file_hydrated"
_SNAPSHOT_SESSION_KEY = "_toc_case_file_snapshot"

STATUS_HYPOTHESIS = "HYPOTHESIS"
STATUS_TESTED = "TESTED"
STATUS_SUPPORTED = "SUPPORTED BY EVIDENCE"
STATUS_COUNTEREXAMPLE_FOUND = "COUNTEREXAMPLE FOUND"


def _store() -> dict[str, Any]:
    return st.session_state.setdefault(_STORE_KEY, {})


# --- Serialization (Rule dataclasses are not JSON-safe on their own) ------


def _serialize_entry(entry: dict[str, Any]) -> dict[str, Any]:
    history = []
    current_index = None
    for i, h in enumerate(entry["hypothesis_history"]):
        history.append({
            "summary": h["summary"], "status": h["status"], "note": h.get("note", ""),
            "rule_type": h["rule"].rule_type, "rule_params": h["rule"].params,
        })
        if entry.get("current_hypothesis") is h:
            current_index = i
    return {
        "case_id": entry["case_id"], "case_number": entry["case_number"], "title": entry["title"],
        "alphabet": entry["alphabet"], "language_description": entry["language_description"],
        "positive_examples": entry["positive_examples"], "negative_examples": entry["negative_examples"],
        "hypothesis_history": history, "current_hypothesis_index": current_index,
        "tested_strings": entry["tested_strings"], "arc_last_touched": entry["arc_last_touched"],
        # Arc 2 fields - stabilization-pass Phase 7: canonical arc2_-
        # prefixed names, matching the Arc 6+ convention (see
        # _deserialize_entry's own note on reading the OLD unprefixed
        # names for backward compatibility with saves made before this
        # migration - writes only ever use the canonical name below).
        # entry.get(...) so this also serializes cleanly for an entry that
        # predates these fields (already backfilled by ensure_case's
        # setdefault, but defensive here too).
        "arc2_relevant_information": entry.get("arc2_relevant_information"),
        "arc2_state_meanings": entry.get("arc2_state_meanings", {}),
        "arc2_tested_histories": entry.get("arc2_tested_histories", []),
        "arc2_tested_continuations": entry.get("arc2_tested_continuations", []),
        "arc2_memory_size_estimate": entry.get("arc2_memory_size_estimate"),
        # Arc 3 fields - canonical arc3_-prefixed names (stabilization-pass
        # Phase 7). dfa_transition_table is stored as a list of [state,
        # symbol, dest] triples (never a dict with tuple keys) so the
        # whole entry stays JSON-safe for save_course_artifact.
        "arc3_dfa_state_set": entry.get("arc3_dfa_state_set", []),
        "arc3_dfa_state_meanings": entry.get("arc3_dfa_state_meanings", {}),
        "arc3_dfa_transition_table": entry.get("arc3_dfa_transition_table", []),
        "arc3_dfa_start_state": entry.get("arc3_dfa_start_state"),
        "arc3_dfa_accepting_states": entry.get("arc3_dfa_accepting_states", []),
        "arc3_dfa_tests": entry.get("arc3_dfa_tests", []),
        "arc3_dfa_counterexamples": entry.get("arc3_dfa_counterexamples", []),
        "arc3_dfa_definition": entry.get("arc3_dfa_definition"),
        # Arc 4 fields - canonical arc4_-prefixed names (stabilization-pass
        # Phase 7). nfa_transitions is a list of [state, symbol,
        # dest_list] rows (never a dict with tuple keys, and dest_list can
        # hold zero, one, or several destinations, unlike Arc 3's single-
        # destination dfa_transition_table) so the whole entry stays
        # JSON-safe. nfa_epsilon_transitions is a list of [state,
        # dest_list] rows.
        "arc4_nfa_state_set": entry.get("arc4_nfa_state_set", []),
        "arc4_nfa_state_meanings": entry.get("arc4_nfa_state_meanings", {}),
        "arc4_nfa_transitions": entry.get("arc4_nfa_transitions", []),
        "arc4_nfa_epsilon_transitions": entry.get("arc4_nfa_epsilon_transitions", []),
        "arc4_nfa_start_state": entry.get("arc4_nfa_start_state"),
        "arc4_nfa_accepting_states": entry.get("arc4_nfa_accepting_states", []),
        "arc4_nfa_tests": entry.get("arc4_nfa_tests", []),
        "arc4_nfa_counterexamples": entry.get("arc4_nfa_counterexamples", []),
        "arc4_nfa_active_state_traces": entry.get("arc4_nfa_active_state_traces", []),
        "arc4_nfa_epsilon_closures": entry.get("arc4_nfa_epsilon_closures", []),
        "arc4_nfa_definition": entry.get("arc4_nfa_definition"),
        # Arc 5 fields - canonical arc5_-prefixed names (stabilization-pass
        # Phase 7). regex/grammar/moore/mealy are independent
        # representations of the same case, so none of them overwrite the
        # Arc 3/4 dfa_*/nfa_* fields above; representation_notes is a
        # plain-text scratchpad, never a generated-language dump (spec S71:
        # "do not store unnecessarily large generated-language samples").
        "arc5_regex_expression": entry.get("arc5_regex_expression"),
        "arc5_regex_tests": entry.get("arc5_regex_tests", []),
        "arc5_grammar_nonterminals": entry.get("arc5_grammar_nonterminals", []),
        "arc5_grammar_terminals": entry.get("arc5_grammar_terminals", []),
        "arc5_grammar_productions": entry.get("arc5_grammar_productions", []),
        "arc5_grammar_derivations": entry.get("arc5_grammar_derivations", []),
        "arc5_grammar_tests": entry.get("arc5_grammar_tests", []),
        "arc5_moore_states": entry.get("arc5_moore_states", []),
        "arc5_moore_outputs": entry.get("arc5_moore_outputs", {}),
        "arc5_moore_transitions": entry.get("arc5_moore_transitions", []),
        "arc5_moore_output_trace": entry.get("arc5_moore_output_trace"),
        "arc5_mealy_states": entry.get("arc5_mealy_states", []),
        "arc5_mealy_transition_outputs": entry.get("arc5_mealy_transition_outputs", []),
        "arc5_mealy_output_trace": entry.get("arc5_mealy_output_trace"),
        "arc5_representation_notes": entry.get("arc5_representation_notes"),
        # Arc 6 fields - independent of Arc 1-5 fields, exactly like Arc 5's
        # own block above; every value here is already JSON-safe plain data.
        "arc6_source_language": entry.get("arc6_source_language"),
        "arc6_source_representation": entry.get("arc6_source_representation"),
        "arc6_regex_ast_text": entry.get("arc6_regex_ast_text"),
        "arc6_thompson_nfa": entry.get("arc6_thompson_nfa"),
        "arc6_thompson_step_count": entry.get("arc6_thompson_step_count"),
        "arc6_subset_dfa": entry.get("arc6_subset_dfa"),
        "arc6_reachable_subsets": entry.get("arc6_reachable_subsets", []),
        "arc6_dfa": entry.get("arc6_dfa"),
        "arc6_unreachable_states": entry.get("arc6_unreachable_states", []),
        "arc6_equivalence_classes": entry.get("arc6_equivalence_classes", []),
        "arc6_minimized_dfa": entry.get("arc6_minimized_dfa"),
        "arc6_gnfa_states": entry.get("arc6_gnfa_states", []),
        "arc6_elimination_order": entry.get("arc6_elimination_order", []),
        "arc6_generated_regex": entry.get("arc6_generated_regex"),
        "arc6_equivalence_tests": entry.get("arc6_equivalence_tests", []),
        "arc6_counterexamples": entry.get("arc6_counterexamples", []),
        "arc6_pipeline_defense": entry.get("arc6_pipeline_defense"),
        # Arc 7 fields - independent of Arc 1-6 fields, same factory pattern.
        # History samples are stored as small, bounded lists of plain
        # strings (never a giant generated-language dump - spec S25 "avoid
        # storing unnecessary giant generated datasets").
        "arc7_language_hypothesis": entry.get("arc7_language_hypothesis"),
        "arc7_required_information": entry.get("arc7_required_information"),
        "arc7_memory_scheme": entry.get("arc7_memory_scheme"),
        "arc7_memory_budget": entry.get("arc7_memory_budget"),
        "arc7_history_samples": entry.get("arc7_history_samples", []),
        "arc7_collisions": entry.get("arc7_collisions", []),
        "arc7_separating_suffixes": entry.get("arc7_separating_suffixes", []),
        "arc7_future_behavior_profiles": entry.get("arc7_future_behavior_profiles", []),
        "arc7_candidate_boundary_cases": entry.get("arc7_candidate_boundary_cases", []),
        "arc7_machine_independent_argument": entry.get("arc7_machine_independent_argument"),
        "arc7_evidence_vs_proof": entry.get("arc7_evidence_vs_proof"),
        "arc7_final_diagnosis": entry.get("arc7_final_diagnosis"),
        # Arc 8 fields - independent of Arc 1-7 fields, same factory pattern.
        "arc8_claims": entry.get("arc8_claims", []),
        "arc8_proof_strategy": entry.get("arc8_proof_strategy"),
        "arc8_theorem_used": entry.get("arc8_theorem_used"),
        "arc8_quantifier_plan": entry.get("arc8_quantifier_plan", []),
        "arc8_pumping_length": entry.get("arc8_pumping_length"),
        "arc8_witness_word": entry.get("arc8_witness_word"),
        "arc8_decomposition": entry.get("arc8_decomposition"),
        "arc8_pumping_amount": entry.get("arc8_pumping_amount"),
        "arc8_pumping_counterexample": entry.get("arc8_pumping_counterexample"),
        "arc8_invalid_proof_diagnoses": entry.get("arc8_invalid_proof_diagnoses", []),
        "arc8_closure_operation": entry.get("arc8_closure_operation"),
        "arc8_closure_construction": entry.get("arc8_closure_construction"),
        "arc8_closure_argument": entry.get("arc8_closure_argument"),
        "arc8_decision_problem": entry.get("arc8_decision_problem"),
        "arc8_decision_pipeline": entry.get("arc8_decision_pipeline", []),
        "arc8_decision_result": entry.get("arc8_decision_result"),
        "arc8_decision_witness": entry.get("arc8_decision_witness"),
        "arc8_evidence_vs_proof": entry.get("arc8_evidence_vs_proof"),
        "arc8_final_case_defense": entry.get("arc8_final_case_defense"),
        # Arc 9 fields - independent of Arc 1-8 fields, same factory pattern.
        "arc9_memory_need": entry.get("arc9_memory_need"),
        "arc9_stack_invariant": entry.get("arc9_stack_invariant"),
        "arc9_stack_alphabet": entry.get("arc9_stack_alphabet", []),
        "arc9_bottom_marker": entry.get("arc9_bottom_marker"),
        "arc9_pda_definition": entry.get("arc9_pda_definition"),
        "arc9_machine": entry.get("arc9_machine"),
        "arc9_transition_rules": entry.get("arc9_transition_rules", []),
        "arc9_configuration_trace": entry.get("arc9_configuration_trace", []),
        "arc9_acceptance_mode": entry.get("arc9_acceptance_mode"),
        "arc9_computation_branches": entry.get("arc9_computation_branches", []),
        "arc9_successful_branch": entry.get("arc9_successful_branch"),
        "arc9_finite_control_role": entry.get("arc9_finite_control_role"),
        "arc9_stack_role": entry.get("arc9_stack_role"),
        "arc9_nondeterminism_role": entry.get("arc9_nondeterminism_role"),
        "arc9_construction_case": entry.get("arc9_construction_case"),
        "arc9_debug_findings": entry.get("arc9_debug_findings", []),
        "arc9_attack_strings": entry.get("arc9_attack_strings", []),
        "arc9_final_defense": entry.get("arc9_final_defense"),
        # Arc 10 fields - independent of Arc 1-9 fields, same factory pattern.
        "arc10_grammar_definition": entry.get("arc10_grammar_definition"),
        "arc10_terminals": entry.get("arc10_terminals", []),
        "arc10_nonterminals": entry.get("arc10_nonterminals", []),
        "arc10_start_symbol": entry.get("arc10_start_symbol"),
        "arc10_productions": entry.get("arc10_productions", []),
        "arc10_generated_examples": entry.get("arc10_generated_examples", []),
        "arc10_counterexamples": entry.get("arc10_counterexamples", []),
        "arc10_derivation_trace": entry.get("arc10_derivation_trace", []),
        "arc10_parse_tree_summary": entry.get("arc10_parse_tree_summary"),
        "arc10_ambiguity_evidence": entry.get("arc10_ambiguity_evidence"),
        "arc10_debugging_evidence": entry.get("arc10_debugging_evidence", []),
        "arc10_final_conclusion": entry.get("arc10_final_conclusion"),
        # Arc 11 fields - independent of Arc 1-10 fields, same factory pattern.
        "arc11_original_grammar": entry.get("arc11_original_grammar"),
        "arc11_nullable_set": entry.get("arc11_nullable_set", []),
        "arc11_epsilon_removal_result": entry.get("arc11_epsilon_removal_result"),
        "arc11_unit_production_analysis": entry.get("arc11_unit_production_analysis"),
        "arc11_productive_symbols": entry.get("arc11_productive_symbols", []),
        "arc11_reachable_symbols": entry.get("arc11_reachable_symbols", []),
        "arc11_useless_symbols": entry.get("arc11_useless_symbols", []),
        "arc11_simplified_grammar": entry.get("arc11_simplified_grammar"),
        "arc11_cnf_grammar": entry.get("arc11_cnf_grammar"),
        "arc11_gnf_evidence": entry.get("arc11_gnf_evidence"),
        "arc11_transformation_history": entry.get("arc11_transformation_history", []),
        "arc11_language_preservation_tests": entry.get("arc11_language_preservation_tests", []),
        "arc11_cyk_input": entry.get("arc11_cyk_input"),
        "arc11_cyk_table_summary": entry.get("arc11_cyk_table_summary"),
        "arc11_witnesses": entry.get("arc11_witnesses", []),
        "arc11_parse_tree": entry.get("arc11_parse_tree"),
        "arc11_final_conclusion": entry.get("arc11_final_conclusion"),
        # Arc 12 fields - independent of Arc 1-11 fields, same factory pattern.
        "arc12_structural_hypothesis": entry.get("arc12_structural_hypothesis"),
        "arc12_cfg": entry.get("arc12_cfg"),
        "arc12_cfg_derivation": entry.get("arc12_cfg_derivation"),
        "arc12_parse_tree": entry.get("arc12_parse_tree"),
        "arc12_cfg_to_npda_construction": entry.get("arc12_cfg_to_npda_construction"),
        "arc12_npda_execution": entry.get("arc12_npda_execution"),
        "arc12_npda_to_cfg_construction": entry.get("arc12_npda_to_cfg_construction"),
        "arc12_equivalence_evidence": entry.get("arc12_equivalence_evidence", []),
        "arc12_nondeterminism_analysis": entry.get("arc12_nondeterminism_analysis"),
        "arc12_determinism_analysis": entry.get("arc12_determinism_analysis"),
        "arc12_final_conclusion": entry.get("arc12_final_conclusion"),
        # Arc 13 fields - independent of Arc 1-12 fields, same factory pattern.
        "arc13_memory_pressure": entry.get("arc13_memory_pressure"),
        "arc13_candidate_language": entry.get("arc13_candidate_language"),
        "arc13_pda_attempt": entry.get("arc13_pda_attempt"),
        "arc13_obligation_analysis": entry.get("arc13_obligation_analysis"),
        "arc13_pumping_length": entry.get("arc13_pumping_length"),
        "arc13_witness": entry.get("arc13_witness"),
        "arc13_decomposition_strategy": entry.get("arc13_decomposition_strategy"),
        "arc13_decomposition_classes": entry.get("arc13_decomposition_classes", []),
        "arc13_pumping_attack": entry.get("arc13_pumping_attack"),
        "arc13_closure_strategy": entry.get("arc13_closure_strategy"),
        "arc13_boundary_classification": entry.get("arc13_boundary_classification"),
        "arc13_proof_defense": entry.get("arc13_proof_defense"),
        "arc13_final_conclusion": entry.get("arc13_final_conclusion"),
        # Arc 14 fields - independent of Arc 1-13 fields, same factory pattern.
        "arc14_machine_design": entry.get("arc14_machine_design"),
        "arc14_tape_model": entry.get("arc14_tape_model"),
        "arc14_marking_strategy": entry.get("arc14_marking_strategy"),
        "arc14_transformation_program": entry.get("arc14_transformation_program"),
        "arc14_variant": entry.get("arc14_variant"),
        "arc14_machine_encoding": entry.get("arc14_machine_encoding"),
        "arc14_input_encoding": entry.get("arc14_input_encoding"),
        "arc14_simulation_trace": entry.get("arc14_simulation_trace"),
        "arc14_universal_machine": entry.get("arc14_universal_machine"),
        "arc14_final_conclusion": entry.get("arc14_final_conclusion"),
        # Arc 15 fields - independent of Arc 1-14 fields, same factory pattern.
        "arc15_decision_status": entry.get("arc15_decision_status"),
        "arc15_recognizability_status": entry.get("arc15_recognizability_status"),
        "arc15_diagonal_argument": entry.get("arc15_diagonal_argument"),
        "arc15_reduction_source": entry.get("arc15_reduction_source"),
        "arc15_reduction_target": entry.get("arc15_reduction_target"),
        "arc15_reduction_equivalence": entry.get("arc15_reduction_equivalence"),
        "arc15_pcp_instance": entry.get("arc15_pcp_instance"),
        "arc15_pcp_match": entry.get("arc15_pcp_match"),
        "arc15_rice_property": entry.get("arc15_rice_property"),
        "arc15_boundary_classification": entry.get("arc15_boundary_classification"),
        "arc15_proof_strategy": entry.get("arc15_proof_strategy"),
        "arc15_final_conclusion": entry.get("arc15_final_conclusion"),
        "arc15_investigation": _copy_investigation(entry.get("arc15_investigation")),
        # Arc 16 fields - independent of Arc 1-15 fields, same factory pattern.
        "arc16_case_id": entry.get("arc16_case_id"),
        "arc16_problem_statement": entry.get("arc16_problem_statement"),
        "arc16_hypothesis": entry.get("arc16_hypothesis"),
        "arc16_selected_model": entry.get("arc16_selected_model"),
        "arc16_evidence": entry.get("arc16_evidence"),
        "arc16_counterexample": entry.get("arc16_counterexample"),
        "arc16_construction": entry.get("arc16_construction"),
        "arc16_proof_method": entry.get("arc16_proof_method"),
        "arc16_final_classification": entry.get("arc16_final_classification"),
        "arc16_final_defense": entry.get("arc16_final_defense"),
    }


def _deserialize_entry(data: dict[str, Any]) -> dict[str, Any]:
    history = [
        {"summary": h["summary"], "status": h["status"], "note": h.get("note", ""),
         "rule": m.Rule(h["rule_type"], h["rule_params"])}
        for h in data.get("hypothesis_history", [])
    ]
    idx = data.get("current_hypothesis_index")
    current = history[idx] if isinstance(idx, int) and 0 <= idx < len(history) else None
    return {
        "case_id": data["case_id"], "case_number": data["case_number"], "title": data["title"],
        "alphabet": data["alphabet"], "language_description": data.get("language_description"),
        "positive_examples": data.get("positive_examples", []),
        "negative_examples": data.get("negative_examples", []),
        "hypothesis_history": history, "tested_strings": data.get("tested_strings", []),
        "current_hypothesis": current, "arc_last_touched": data.get("arc_last_touched", "Arc 1"),
        # Arc 2 fields - stabilization-pass Phase 7: read the CANONICAL
        # arc2_-prefixed key if present, else fall back to the OLD
        # unprefixed key a save made before this migration would still
        # have (never the other way around - a canonical key, once
        # written, is always preferred), else the same default ensure_case
        # uses. This is the entire migration: every WRITE (mutators,
        # _serialize_entry above) uses only the canonical key from now on,
        # so a save/reload cycle quietly retires the old key with zero
        # data loss and no risk of the two ever going out of sync.
        "arc2_relevant_information": data.get("arc2_relevant_information", data.get("relevant_information")),
        "arc2_state_meanings": data.get("arc2_state_meanings", data.get("state_meanings", {})),
        "arc2_tested_histories": data.get("arc2_tested_histories", data.get("tested_histories", [])),
        "arc2_tested_continuations": data.get("arc2_tested_continuations", data.get("tested_continuations", [])),
        "arc2_memory_size_estimate": data.get("arc2_memory_size_estimate", data.get("memory_size_estimate")),
        # Arc 3 fields - same canonical-or-old-key migration as Arc 2 above.
        "arc3_dfa_state_set": data.get("arc3_dfa_state_set", data.get("dfa_state_set", [])),
        "arc3_dfa_state_meanings": data.get("arc3_dfa_state_meanings", data.get("dfa_state_meanings", {})),
        "arc3_dfa_transition_table": data.get("arc3_dfa_transition_table", data.get("dfa_transition_table", [])),
        "arc3_dfa_start_state": data.get("arc3_dfa_start_state", data.get("dfa_start_state")),
        "arc3_dfa_accepting_states": data.get("arc3_dfa_accepting_states", data.get("dfa_accepting_states", [])),
        "arc3_dfa_tests": data.get("arc3_dfa_tests", data.get("dfa_tests", [])),
        "arc3_dfa_counterexamples": data.get("arc3_dfa_counterexamples", data.get("dfa_counterexamples", [])),
        "arc3_dfa_definition": data.get("arc3_dfa_definition", data.get("dfa_definition")),
        # Arc 4 fields - same canonical-or-old-key migration as Arc 2/3 above.
        "arc4_nfa_state_set": data.get("arc4_nfa_state_set", data.get("nfa_state_set", [])),
        "arc4_nfa_state_meanings": data.get("arc4_nfa_state_meanings", data.get("nfa_state_meanings", {})),
        "arc4_nfa_transitions": data.get("arc4_nfa_transitions", data.get("nfa_transitions", [])),
        "arc4_nfa_epsilon_transitions": data.get("arc4_nfa_epsilon_transitions", data.get("nfa_epsilon_transitions", [])),
        "arc4_nfa_start_state": data.get("arc4_nfa_start_state", data.get("nfa_start_state")),
        "arc4_nfa_accepting_states": data.get("arc4_nfa_accepting_states", data.get("nfa_accepting_states", [])),
        "arc4_nfa_tests": data.get("arc4_nfa_tests", data.get("nfa_tests", [])),
        "arc4_nfa_counterexamples": data.get("arc4_nfa_counterexamples", data.get("nfa_counterexamples", [])),
        "arc4_nfa_active_state_traces": data.get("arc4_nfa_active_state_traces", data.get("nfa_active_state_traces", [])),
        "arc4_nfa_epsilon_closures": data.get("arc4_nfa_epsilon_closures", data.get("nfa_epsilon_closures", [])),
        "arc4_nfa_definition": data.get("arc4_nfa_definition", data.get("nfa_definition")),
        # Arc 5 fields - same canonical-or-old-key migration as Arc 2/3/4 above.
        "arc5_regex_expression": data.get("arc5_regex_expression", data.get("regex_expression")),
        "arc5_regex_tests": data.get("arc5_regex_tests", data.get("regex_tests", [])),
        "arc5_grammar_nonterminals": data.get("arc5_grammar_nonterminals", data.get("grammar_nonterminals", [])),
        "arc5_grammar_terminals": data.get("arc5_grammar_terminals", data.get("grammar_terminals", [])),
        "arc5_grammar_productions": data.get("arc5_grammar_productions", data.get("grammar_productions", [])),
        "arc5_grammar_derivations": data.get("arc5_grammar_derivations", data.get("grammar_derivations", [])),
        "arc5_grammar_tests": data.get("arc5_grammar_tests", data.get("grammar_tests", [])),
        "arc5_moore_states": data.get("arc5_moore_states", data.get("moore_states", [])),
        "arc5_moore_outputs": data.get("arc5_moore_outputs", data.get("moore_outputs", {})),
        "arc5_moore_transitions": data.get("arc5_moore_transitions", data.get("moore_transitions", [])),
        "arc5_moore_output_trace": data.get("arc5_moore_output_trace", data.get("moore_output_trace")),
        "arc5_mealy_states": data.get("arc5_mealy_states", data.get("mealy_states", [])),
        "arc5_mealy_transition_outputs": data.get("arc5_mealy_transition_outputs", data.get("mealy_transition_outputs", [])),
        "arc5_mealy_output_trace": data.get("arc5_mealy_output_trace", data.get("mealy_output_trace")),
        "arc5_representation_notes": data.get("arc5_representation_notes", data.get("representation_notes")),
        # Arc 6 fields - .get(...) so restoring an Arc-1/2/3/4/5-era save
        # (with none of these keys) is safe.
        "arc6_source_language": data.get("arc6_source_language"),
        "arc6_source_representation": data.get("arc6_source_representation"),
        "arc6_regex_ast_text": data.get("arc6_regex_ast_text"),
        "arc6_thompson_nfa": data.get("arc6_thompson_nfa"),
        "arc6_thompson_step_count": data.get("arc6_thompson_step_count"),
        "arc6_subset_dfa": data.get("arc6_subset_dfa"),
        "arc6_reachable_subsets": data.get("arc6_reachable_subsets", []),
        "arc6_dfa": data.get("arc6_dfa"),
        "arc6_unreachable_states": data.get("arc6_unreachable_states", []),
        "arc6_equivalence_classes": data.get("arc6_equivalence_classes", []),
        "arc6_minimized_dfa": data.get("arc6_minimized_dfa"),
        "arc6_gnfa_states": data.get("arc6_gnfa_states", []),
        "arc6_elimination_order": data.get("arc6_elimination_order", []),
        "arc6_generated_regex": data.get("arc6_generated_regex"),
        "arc6_equivalence_tests": data.get("arc6_equivalence_tests", []),
        "arc6_counterexamples": data.get("arc6_counterexamples", []),
        "arc6_pipeline_defense": data.get("arc6_pipeline_defense"),
        # Arc 7 fields - .get(...) so restoring an Arc-1..6-era save (with
        # none of these keys) is safe.
        "arc7_language_hypothesis": data.get("arc7_language_hypothesis"),
        "arc7_required_information": data.get("arc7_required_information"),
        "arc7_memory_scheme": data.get("arc7_memory_scheme"),
        "arc7_memory_budget": data.get("arc7_memory_budget"),
        "arc7_history_samples": data.get("arc7_history_samples", []),
        "arc7_collisions": data.get("arc7_collisions", []),
        "arc7_separating_suffixes": data.get("arc7_separating_suffixes", []),
        "arc7_future_behavior_profiles": data.get("arc7_future_behavior_profiles", []),
        "arc7_candidate_boundary_cases": data.get("arc7_candidate_boundary_cases", []),
        "arc7_machine_independent_argument": data.get("arc7_machine_independent_argument"),
        "arc7_evidence_vs_proof": data.get("arc7_evidence_vs_proof"),
        "arc7_final_diagnosis": data.get("arc7_final_diagnosis"),
        # Arc 8 fields - .get(...) so restoring an Arc-1..7-era save (with
        # none of these keys) is safe.
        "arc8_claims": data.get("arc8_claims", []),
        "arc8_proof_strategy": data.get("arc8_proof_strategy"),
        "arc8_theorem_used": data.get("arc8_theorem_used"),
        "arc8_quantifier_plan": data.get("arc8_quantifier_plan", []),
        "arc8_pumping_length": data.get("arc8_pumping_length"),
        "arc8_witness_word": data.get("arc8_witness_word"),
        "arc8_decomposition": data.get("arc8_decomposition"),
        "arc8_pumping_amount": data.get("arc8_pumping_amount"),
        "arc8_pumping_counterexample": data.get("arc8_pumping_counterexample"),
        "arc8_invalid_proof_diagnoses": data.get("arc8_invalid_proof_diagnoses", []),
        "arc8_closure_operation": data.get("arc8_closure_operation"),
        "arc8_closure_construction": data.get("arc8_closure_construction"),
        "arc8_closure_argument": data.get("arc8_closure_argument"),
        "arc8_decision_problem": data.get("arc8_decision_problem"),
        "arc8_decision_pipeline": data.get("arc8_decision_pipeline", []),
        "arc8_decision_result": data.get("arc8_decision_result"),
        "arc8_decision_witness": data.get("arc8_decision_witness"),
        "arc8_evidence_vs_proof": data.get("arc8_evidence_vs_proof"),
        "arc8_final_case_defense": data.get("arc8_final_case_defense"),
        # Arc 9 fields - .get(...) so restoring an Arc-1..8-era save (with
        # none of these keys) is safe.
        "arc9_memory_need": data.get("arc9_memory_need"),
        "arc9_stack_invariant": data.get("arc9_stack_invariant"),
        "arc9_stack_alphabet": data.get("arc9_stack_alphabet", []),
        "arc9_bottom_marker": data.get("arc9_bottom_marker"),
        "arc9_pda_definition": data.get("arc9_pda_definition"),
        "arc9_machine": data.get("arc9_machine"),
        "arc9_transition_rules": data.get("arc9_transition_rules", []),
        "arc9_configuration_trace": data.get("arc9_configuration_trace", []),
        "arc9_acceptance_mode": data.get("arc9_acceptance_mode"),
        "arc9_computation_branches": data.get("arc9_computation_branches", []),
        "arc9_successful_branch": data.get("arc9_successful_branch"),
        "arc9_finite_control_role": data.get("arc9_finite_control_role"),
        "arc9_stack_role": data.get("arc9_stack_role"),
        "arc9_nondeterminism_role": data.get("arc9_nondeterminism_role"),
        "arc9_construction_case": data.get("arc9_construction_case"),
        "arc9_debug_findings": data.get("arc9_debug_findings", []),
        "arc9_attack_strings": data.get("arc9_attack_strings", []),
        "arc9_final_defense": data.get("arc9_final_defense"),
        # Arc 10 fields - .get(...) so restoring an Arc-1..9-era save (with
        # none of these keys) is safe.
        "arc10_grammar_definition": data.get("arc10_grammar_definition"),
        "arc10_terminals": data.get("arc10_terminals", []),
        "arc10_nonterminals": data.get("arc10_nonterminals", []),
        "arc10_start_symbol": data.get("arc10_start_symbol"),
        "arc10_productions": data.get("arc10_productions", []),
        "arc10_generated_examples": data.get("arc10_generated_examples", []),
        "arc10_counterexamples": data.get("arc10_counterexamples", []),
        "arc10_derivation_trace": data.get("arc10_derivation_trace", []),
        "arc10_parse_tree_summary": data.get("arc10_parse_tree_summary"),
        "arc10_ambiguity_evidence": data.get("arc10_ambiguity_evidence"),
        "arc10_debugging_evidence": data.get("arc10_debugging_evidence", []),
        "arc10_final_conclusion": data.get("arc10_final_conclusion"),
        # Arc 11 fields - .get(...) so restoring an Arc-1..10-era save (with
        # none of these keys) is safe.
        "arc11_original_grammar": data.get("arc11_original_grammar"),
        "arc11_nullable_set": data.get("arc11_nullable_set", []),
        "arc11_epsilon_removal_result": data.get("arc11_epsilon_removal_result"),
        "arc11_unit_production_analysis": data.get("arc11_unit_production_analysis"),
        "arc11_productive_symbols": data.get("arc11_productive_symbols", []),
        "arc11_reachable_symbols": data.get("arc11_reachable_symbols", []),
        "arc11_useless_symbols": data.get("arc11_useless_symbols", []),
        "arc11_simplified_grammar": data.get("arc11_simplified_grammar"),
        "arc11_cnf_grammar": data.get("arc11_cnf_grammar"),
        "arc11_gnf_evidence": data.get("arc11_gnf_evidence"),
        "arc11_transformation_history": data.get("arc11_transformation_history", []),
        "arc11_language_preservation_tests": data.get("arc11_language_preservation_tests", []),
        "arc11_cyk_input": data.get("arc11_cyk_input"),
        "arc11_cyk_table_summary": data.get("arc11_cyk_table_summary"),
        "arc11_witnesses": data.get("arc11_witnesses", []),
        "arc11_parse_tree": data.get("arc11_parse_tree"),
        "arc11_final_conclusion": data.get("arc11_final_conclusion"),
        # Arc 12 fields - .get(...) so restoring an Arc-1..11-era save (with
        # none of these keys) is safe.
        "arc12_structural_hypothesis": data.get("arc12_structural_hypothesis"),
        "arc12_cfg": data.get("arc12_cfg"),
        "arc12_cfg_derivation": data.get("arc12_cfg_derivation"),
        "arc12_parse_tree": data.get("arc12_parse_tree"),
        "arc12_cfg_to_npda_construction": data.get("arc12_cfg_to_npda_construction"),
        "arc12_npda_execution": data.get("arc12_npda_execution"),
        "arc12_npda_to_cfg_construction": data.get("arc12_npda_to_cfg_construction"),
        "arc12_equivalence_evidence": data.get("arc12_equivalence_evidence", []),
        "arc12_nondeterminism_analysis": data.get("arc12_nondeterminism_analysis"),
        "arc12_determinism_analysis": data.get("arc12_determinism_analysis"),
        "arc12_final_conclusion": data.get("arc12_final_conclusion"),
        # Arc 13 fields - .get(...) so restoring an Arc-1-12-era save
        # (with none of these keys) is safe.
        "arc13_memory_pressure": data.get("arc13_memory_pressure"),
        "arc13_candidate_language": data.get("arc13_candidate_language"),
        "arc13_pda_attempt": data.get("arc13_pda_attempt"),
        "arc13_obligation_analysis": data.get("arc13_obligation_analysis"),
        "arc13_pumping_length": data.get("arc13_pumping_length"),
        "arc13_witness": data.get("arc13_witness"),
        "arc13_decomposition_strategy": data.get("arc13_decomposition_strategy"),
        "arc13_decomposition_classes": data.get("arc13_decomposition_classes", []),
        "arc13_pumping_attack": data.get("arc13_pumping_attack"),
        "arc13_closure_strategy": data.get("arc13_closure_strategy"),
        "arc13_boundary_classification": data.get("arc13_boundary_classification"),
        "arc13_proof_defense": data.get("arc13_proof_defense"),
        "arc13_final_conclusion": data.get("arc13_final_conclusion"),
        # Arc 14 fields - .get(...) so restoring an Arc-1-13-era save
        # (with none of these keys) is safe.
        "arc14_machine_design": data.get("arc14_machine_design"),
        "arc14_tape_model": data.get("arc14_tape_model"),
        "arc14_marking_strategy": data.get("arc14_marking_strategy"),
        "arc14_transformation_program": data.get("arc14_transformation_program"),
        "arc14_variant": data.get("arc14_variant"),
        "arc14_machine_encoding": data.get("arc14_machine_encoding"),
        "arc14_input_encoding": data.get("arc14_input_encoding"),
        "arc14_simulation_trace": data.get("arc14_simulation_trace"),
        "arc14_universal_machine": data.get("arc14_universal_machine"),
        "arc14_final_conclusion": data.get("arc14_final_conclusion"),
        # Arc 15 fields - .get(...) so restoring an Arc-1-14-era save
        # (with none of these keys) is safe.
        "arc15_decision_status": data.get("arc15_decision_status"),
        "arc15_recognizability_status": data.get("arc15_recognizability_status"),
        "arc15_diagonal_argument": data.get("arc15_diagonal_argument"),
        "arc15_reduction_source": data.get("arc15_reduction_source"),
        "arc15_reduction_target": data.get("arc15_reduction_target"),
        "arc15_reduction_equivalence": data.get("arc15_reduction_equivalence"),
        "arc15_pcp_instance": data.get("arc15_pcp_instance"),
        "arc15_pcp_match": data.get("arc15_pcp_match"),
        "arc15_rice_property": data.get("arc15_rice_property"),
        "arc15_boundary_classification": data.get("arc15_boundary_classification"),
        "arc15_proof_strategy": data.get("arc15_proof_strategy"),
        "arc15_final_conclusion": data.get("arc15_final_conclusion"),
        "arc15_investigation": _copy_investigation(data.get("arc15_investigation")),
        # Arc 16 fields - .get(...) so restoring an Arc-1-15-era save
        # (with none of these keys) is safe.
        "arc16_case_id": data.get("arc16_case_id"),
        "arc16_problem_statement": data.get("arc16_problem_statement"),
        "arc16_hypothesis": data.get("arc16_hypothesis"),
        "arc16_selected_model": data.get("arc16_selected_model"),
        "arc16_evidence": data.get("arc16_evidence"),
        "arc16_counterexample": data.get("arc16_counterexample"),
        "arc16_construction": data.get("arc16_construction"),
        "arc16_proof_method": data.get("arc16_proof_method"),
        "arc16_final_classification": data.get("arc16_final_classification"),
        "arc16_final_defense": data.get("arc16_final_defense"),
    }


def _serialize_store(store: dict[str, Any]) -> dict[str, Any]:
    return {cid: _serialize_entry(entry) for cid, entry in store.items()}


def _deserialize_store(data: dict[str, Any]) -> dict[str, Any]:
    return {cid: _deserialize_entry(entry) for cid, entry in data.items()}


# --- Hydrate-once / save-on-change, mirroring core.persistence's own
# run_persistence_lifecycle pattern exactly (see its docstring) ------------


def _maybe_hydrate() -> None:
    if st.session_state.get(_HYDRATED_SESSION_KEY, False):
        return
    st.session_state[_HYDRATED_SESSION_KEY] = True
    try:
        from core.course_context import get_active_course_id
        from core import persistence as p
        course_id = get_active_course_id()
        backend, _ = p.get_session_backend()
        restored = p.load_course_artifact(backend, course_id, _ARTIFACT_KEY)
        if restored:
            st.session_state[_STORE_KEY] = _deserialize_store(restored)
    except Exception:
        # Never let a restore failure block the investigation - a brand
        # new, empty Case File is always a safe fallback.
        pass


def _maybe_save() -> None:
    try:
        from core.course_context import get_active_course_id
        from core import persistence as p
        course_id = get_active_course_id()
        serialized = _serialize_store(_store())
        snapshot = json.dumps(serialized, sort_keys=True)
        if snapshot == st.session_state.get(_SNAPSHOT_SESSION_KEY):
            return
        st.session_state[_SNAPSHOT_SESSION_KEY] = snapshot
        backend, is_durable = p.get_session_backend()
        if is_durable:
            p.save_course_artifact(backend, course_id, _ARTIFACT_KEY, serialized)
    except Exception:
        # Saving is best-effort - never let it crash the investigation.
        pass


def ensure_case(case: m.LanguageCase, arc_label: str = "Arc 1") -> dict[str, Any]:
    """Return this case's Case File entry, creating it on first touch.
    Never resets an existing entry - reopening the same case later in the
    investigation (or in a later mission, or a later browser session)
    continues the same record."""
    _maybe_hydrate()
    store = _store()
    if case.id not in store:
        store[case.id] = {
            "case_id": case.id,
            "case_number": case.case_number,
            "title": case.title,
            "alphabet": list(case.alphabet),
            "language_description": None,
            "positive_examples": [],
            "negative_examples": [],
            "hypothesis_history": [],
            "tested_strings": [],
            "current_hypothesis": None,
            "arc_last_touched": arc_label,
            **_ARC2_DEFAULT_FIELDS(),
            **_ARC3_DEFAULT_FIELDS(),
            **_ARC4_DEFAULT_FIELDS(),
            **_ARC5_DEFAULT_FIELDS(),
            **_ARC6_DEFAULT_FIELDS(),
            **_ARC7_DEFAULT_FIELDS(),
            **_ARC8_DEFAULT_FIELDS(),
            **_ARC9_DEFAULT_FIELDS(),
            **_ARC10_DEFAULT_FIELDS(),
            **_ARC11_DEFAULT_FIELDS(),
            **_ARC12_DEFAULT_FIELDS(),
            **_ARC13_DEFAULT_FIELDS(),
            **_ARC14_DEFAULT_FIELDS(),
            **_ARC15_DEFAULT_FIELDS(),
            **_ARC16_DEFAULT_FIELDS(),
        }
    else:
        store[case.id]["arc_last_touched"] = arc_label
        # Backfill: an entry created during Arc 1 (or restored from an
        # Arc-1-era durable save) won't have the Arc 2 fields yet - add
        # them in place without touching anything already there.
        for key, default in _ARC2_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 3 (Arc 1 or Arc 2 era)
        # won't have the Arc 3 fields yet - same pattern.
        for key, default in _ARC3_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 4 (Arc 1/2/3 era) won't
        # have the Arc 4 fields yet - same pattern.
        for key, default in _ARC4_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 5 (Arc 1/2/3/4 era) won't
        # have the Arc 5 fields yet - same pattern.
        for key, default in _ARC5_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 6 (Arc 1-5 era) won't have
        # the Arc 6 fields yet - same pattern.
        for key, default in _ARC6_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 7 (Arc 1-6 era) won't have
        # the Arc 7 fields yet - same pattern.
        for key, default in _ARC7_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 8 (Arc 1-7 era) won't have
        # the Arc 8 fields yet - same pattern.
        for key, default in _ARC8_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 9 (Arc 1-8 era) won't have
        # the Arc 9 fields yet - same pattern.
        for key, default in _ARC9_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 10 (Arc 1-9 era) won't have
        # the Arc 10 fields yet - same pattern.
        for key, default in _ARC10_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 11 (Arc 1-10 era) won't have
        # the Arc 11 fields yet - same pattern.
        for key, default in _ARC11_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 12 (Arc 1-11 era) won't have
        # the Arc 12 fields yet - same pattern.
        for key, default in _ARC12_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 13 (Arc 1-12 era) won't have
        # the Arc 13 fields yet - same pattern.
        for key, default in _ARC13_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 14 (Arc 1-13 era) won't have
        # the Arc 14 fields yet - same pattern.
        for key, default in _ARC14_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 15 (Arc 1-14 era) won't have
        # the Arc 15 fields yet - same pattern.
        for key, default in _ARC15_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
        # Backfill: an entry created before Arc 16 (Arc 1-15 era) won't have
        # the Arc 16 fields yet - same pattern.
        for key, default in _ARC16_DEFAULT_FIELDS().items():
            store[case.id].setdefault(key, default)
    _maybe_save()
    return store[case.id]


def _ARC2_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 2 Case File field -
    called as a factory (never a shared literal) so two entries never
    accidentally share the same mutable list/dict object. Field names use
    the canonical arc2_-prefixed convention (stabilization-pass Phase 7 -
    these fields originally used unprefixed names before Arc 6 established
    the arc{N}_ prefix; see _deserialize_entry for the backward-compatible
    read of any old-style persisted save)."""
    return {
        "arc2_relevant_information": None,
        "arc2_state_meanings": {},
        "arc2_tested_histories": [],
        "arc2_tested_continuations": [],
        "arc2_memory_size_estimate": None,
    }


def _ARC3_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 3 Case File field -
    same factory pattern as _ARC2_DEFAULT_FIELDS, for the same reason
    (never share a mutable list/dict across two entries). Canonical
    arc3_-prefixed names (stabilization-pass Phase 7 - see
    _ARC2_DEFAULT_FIELDS's own note)."""
    return {
        "arc3_dfa_state_set": [],
        "arc3_dfa_state_meanings": {},
        "arc3_dfa_transition_table": [],
        "arc3_dfa_start_state": None,
        "arc3_dfa_accepting_states": [],
        "arc3_dfa_tests": [],
        "arc3_dfa_counterexamples": [],
        "arc3_dfa_definition": None,
    }


def _ARC4_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 4 Case File field -
    same factory pattern as _ARC2_DEFAULT_FIELDS/_ARC3_DEFAULT_FIELDS.
    Canonical arc4_-prefixed names (stabilization-pass Phase 7 - see
    _ARC2_DEFAULT_FIELDS's own note)."""
    return {
        "arc4_nfa_state_set": [],
        "arc4_nfa_state_meanings": {},
        "arc4_nfa_transitions": [],
        "arc4_nfa_epsilon_transitions": [],
        "arc4_nfa_start_state": None,
        "arc4_nfa_accepting_states": [],
        "arc4_nfa_tests": [],
        "arc4_nfa_counterexamples": [],
        "arc4_nfa_active_state_traces": [],
        "arc4_nfa_epsilon_closures": [],
        "arc4_nfa_definition": None,
    }


def _ARC5_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 5 Case File field -
    same factory pattern as _ARC2_DEFAULT_FIELDS/_ARC3_DEFAULT_FIELDS/
    _ARC4_DEFAULT_FIELDS. Canonical arc5_-prefixed names (stabilization-
    pass Phase 7 - see _ARC2_DEFAULT_FIELDS's own note)."""
    return {
        "arc5_regex_expression": None,
        "arc5_regex_tests": [],
        "arc5_grammar_nonterminals": [],
        "arc5_grammar_terminals": [],
        "arc5_grammar_productions": [],
        "arc5_grammar_derivations": [],
        "arc5_grammar_tests": [],
        "arc5_moore_states": [],
        "arc5_moore_outputs": {},
        "arc5_moore_transitions": [],
        "arc5_moore_output_trace": None,
        "arc5_mealy_states": [],
        "arc5_mealy_transition_outputs": [],
        "arc5_mealy_output_trace": None,
        "arc5_representation_notes": None,
    }


def _ARC6_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 6 Case File field -
    same factory pattern as _ARC2_DEFAULT_FIELDS/.../_ARC5_DEFAULT_FIELDS.
    Graph/expression objects (Thompson NFA, subset-construction DFA,
    minimized DFA, GNFA) are stored as plain serializable definitions
    (state lists, [from, symbol, to] rows, regex TEXT via to_text()) -
    never as the live dataclass/AST objects themselves, exactly like
    Arc 3/4's own dfa_definition/nfa_definition fields."""
    return {
        "arc6_source_language": None,
        "arc6_source_representation": None,
        "arc6_regex_ast_text": None,
        "arc6_thompson_nfa": None,
        "arc6_thompson_step_count": None,
        "arc6_subset_dfa": None,
        "arc6_reachable_subsets": [],
        "arc6_dfa": None,
        "arc6_unreachable_states": [],
        "arc6_equivalence_classes": [],
        "arc6_minimized_dfa": None,
        "arc6_gnfa_states": [],
        "arc6_elimination_order": [],
        "arc6_generated_regex": None,
        "arc6_equivalence_tests": [],
        "arc6_counterexamples": [],
        "arc6_pipeline_defense": None,
    }


def _ARC7_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 7 Case File field -
    same factory pattern as _ARC2_DEFAULT_FIELDS/.../_ARC6_DEFAULT_FIELDS.
    History/collision/separator lists are always small, bounded, plain
    lists of strings/dicts - never a giant generated-history dump (spec
    S25); the generators themselves (toc_finite_memory_model) already keep
    every family deterministic and bounded, so the Case File only ever
    needs to remember the small subset the learner actually inspected."""
    return {
        "arc7_language_hypothesis": None,
        "arc7_required_information": None,
        "arc7_memory_scheme": None,
        "arc7_memory_budget": None,
        "arc7_history_samples": [],
        "arc7_collisions": [],
        "arc7_separating_suffixes": [],
        "arc7_future_behavior_profiles": [],
        "arc7_candidate_boundary_cases": [],
        "arc7_machine_independent_argument": None,
        "arc7_evidence_vs_proof": None,
        "arc7_final_diagnosis": None,
    }


def _ARC8_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 8 Case File field -
    same factory pattern as _ARC2_DEFAULT_FIELDS/.../_ARC7_DEFAULT_FIELDS.
    Decompositions/constructions/decision results are stored as small
    plain dicts (x/y/z strings, a construction's mode + state count, a
    decision's problem id + verdict + witness) - never a live DFA/NFA
    dataclass and never a giant generated-language dump, matching every
    earlier arc's own discipline."""
    return {
        "arc8_claims": [],
        "arc8_proof_strategy": None,
        "arc8_theorem_used": None,
        "arc8_quantifier_plan": [],
        "arc8_pumping_length": None,
        "arc8_witness_word": None,
        "arc8_decomposition": None,
        "arc8_pumping_amount": None,
        "arc8_pumping_counterexample": None,
        "arc8_invalid_proof_diagnoses": [],
        "arc8_closure_operation": None,
        "arc8_closure_construction": None,
        "arc8_closure_argument": None,
        "arc8_decision_problem": None,
        "arc8_decision_pipeline": [],
        "arc8_decision_result": None,
        "arc8_decision_witness": None,
        "arc8_evidence_vs_proof": None,
        "arc8_final_case_defense": None,
    }


def _ARC9_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 9 Case File field -
    same factory pattern as _ARC2_DEFAULT_FIELDS/.../_ARC8_DEFAULT_FIELDS.
    `arc9_pda_definition`/`arc9_machine` store small plain-data summaries
    (state lists, counts, a description) - never a live PDA dataclass -
    and `arc9_transition_rules`/`arc9_configuration_trace` are append-only
    bounded lists the caller keeps small, matching every earlier arc's
    'never a giant generated dump' discipline."""
    return {
        "arc9_memory_need": None,
        "arc9_stack_invariant": None,
        "arc9_stack_alphabet": [],
        "arc9_bottom_marker": None,
        "arc9_pda_definition": None,
        "arc9_machine": None,
        "arc9_transition_rules": [],
        "arc9_configuration_trace": [],
        "arc9_acceptance_mode": None,
        "arc9_computation_branches": [],
        "arc9_successful_branch": None,
        "arc9_finite_control_role": None,
        "arc9_stack_role": None,
        "arc9_nondeterminism_role": None,
        "arc9_construction_case": None,
        "arc9_debug_findings": [],
        "arc9_attack_strings": [],
        "arc9_final_defense": None,
    }


def _ARC10_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 10 Case File field -
    same factory pattern as _ARC2_DEFAULT_FIELDS/.../_ARC9_DEFAULT_FIELDS.
    `arc10_grammar_definition` stores a small plain-data summary (terminal/
    nonterminal counts, start symbol, production count) - never a live
    `toc_cfg_model.Grammar` dataclass; `arc10_derivation_trace` and
    `arc10_debugging_evidence` are append-only bounded lists the caller
    keeps small, matching every earlier arc's discipline."""
    return {
        "arc10_grammar_definition": None,
        "arc10_terminals": [],
        "arc10_nonterminals": [],
        "arc10_start_symbol": None,
        "arc10_productions": [],
        "arc10_generated_examples": [],
        "arc10_counterexamples": [],
        "arc10_derivation_trace": [],
        "arc10_parse_tree_summary": None,
        "arc10_ambiguity_evidence": None,
        "arc10_debugging_evidence": [],
        "arc10_final_conclusion": None,
    }


def _ARC11_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 11 Case File field -
    same factory pattern as _ARC2_DEFAULT_FIELDS/.../_ARC10_DEFAULT_FIELDS.
    `arc11_original_grammar`/`arc11_simplified_grammar`/`arc11_cnf_grammar`
    store small plain-data summaries (never a live `toc_cfg_model.Grammar`
    dataclass), and `arc11_transformation_history`/`arc11_witnesses` are
    append-only bounded lists the caller keeps small, matching every
    earlier arc's discipline."""
    return {
        "arc11_original_grammar": None,
        "arc11_nullable_set": [],
        "arc11_epsilon_removal_result": None,
        "arc11_unit_production_analysis": None,
        "arc11_productive_symbols": [],
        "arc11_reachable_symbols": [],
        "arc11_useless_symbols": [],
        "arc11_simplified_grammar": None,
        "arc11_cnf_grammar": None,
        "arc11_gnf_evidence": None,
        "arc11_transformation_history": [],
        "arc11_language_preservation_tests": [],
        "arc11_cyk_input": None,
        "arc11_cyk_table_summary": None,
        "arc11_witnesses": [],
        "arc11_parse_tree": None,
        "arc11_final_conclusion": None,
    }


def _ARC12_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 12 Case File field -
    same factory pattern as _ARC2_DEFAULT_FIELDS/.../_ARC11_DEFAULT_FIELDS.
    `arc12_cfg` stores a small plain-data grammar summary (never a live
    `toc_cfg_model.Grammar` dataclass), matching Arc 11's own discipline,
    and `arc12_equivalence_evidence` is an append-only bounded list the
    caller keeps small."""
    return {
        "arc12_structural_hypothesis": None,
        "arc12_cfg": None,
        "arc12_cfg_derivation": None,
        "arc12_parse_tree": None,
        "arc12_cfg_to_npda_construction": None,
        "arc12_npda_execution": None,
        "arc12_npda_to_cfg_construction": None,
        "arc12_equivalence_evidence": [],
        "arc12_nondeterminism_analysis": None,
        "arc12_determinism_analysis": None,
        "arc12_final_conclusion": None,
    }


def _ARC13_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 13 Case File field -
    same factory pattern as _ARC2_DEFAULT_FIELDS/.../_ARC12_DEFAULT_FIELDS.
    `arc13_pda_attempt`/`arc13_obligation_analysis` store small plain-data
    summaries (never a live PDA dataclass), and `arc13_decomposition_classes`
    is an append-only bounded list of {class_name, discharged} records the
    caller keeps small, matching every earlier arc's discipline."""
    return {
        "arc13_memory_pressure": None,
        "arc13_candidate_language": None,
        "arc13_pda_attempt": None,
        "arc13_obligation_analysis": None,
        "arc13_pumping_length": None,
        "arc13_witness": None,
        "arc13_decomposition_strategy": None,
        "arc13_decomposition_classes": [],
        "arc13_pumping_attack": None,
        "arc13_closure_strategy": None,
        "arc13_boundary_classification": None,
        "arc13_proof_defense": None,
        "arc13_final_conclusion": None,
    }


def _ARC14_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 14 Case File field -
    same factory pattern as every earlier arc's own _ARC{N}_DEFAULT_FIELDS.
    Only fields with a genuine, real-interaction mutator are included
    (master prompt S23's own "do not create empty metadata" instruction) -
    `arc14_configuration_trace` and `arc14_memory_access` were considered
    but dropped since their content already overlaps with
    `arc14_machine_design`/`arc14_tape_model`, which do have real mutators."""
    return {
        "arc14_machine_design": None,
        "arc14_tape_model": None,
        "arc14_marking_strategy": None,
        "arc14_transformation_program": None,
        "arc14_variant": None,
        "arc14_machine_encoding": None,
        "arc14_input_encoding": None,
        "arc14_simulation_trace": None,
        "arc14_universal_machine": None,
        "arc14_final_conclusion": None,
    }


def _ARC15_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 15 Case File field -
    same factory pattern as every earlier arc's own _ARC{N}_DEFAULT_FIELDS.
    Only fields with a genuine, real-interaction mutator are included."""
    return {
        "arc15_decision_status": None,
        "arc15_recognizability_status": None,
        "arc15_diagonal_argument": None,
        "arc15_reduction_source": None,
        "arc15_reduction_target": None,
        "arc15_reduction_equivalence": None,
        "arc15_pcp_instance": None,
        "arc15_pcp_match": None,
        "arc15_rice_property": None,
        "arc15_boundary_classification": None,
        "arc15_proof_strategy": None,
        "arc15_final_conclusion": None,
        "arc15_investigation": _empty_investigation(),
    }


def _ARC16_DEFAULT_FIELDS() -> dict[str, Any]:
    """Fresh, independent default values for every Arc 16 Case File field -
    same factory pattern as every earlier arc's own _ARC{N}_DEFAULT_FIELDS."""
    return {
        "arc16_case_id": None,
        "arc16_problem_statement": None,
        "arc16_hypothesis": None,
        "arc16_selected_model": None,
        "arc16_evidence": None,
        "arc16_counterexample": None,
        "arc16_construction": None,
        "arc16_proof_method": None,
        "arc16_final_classification": None,
        "arc16_final_defense": None,
    }


def get_case(case_id: str) -> dict[str, Any] | None:
    return _store().get(case_id)


def record_tested_string(case_id: str, w: str, verdict_label: str) -> None:
    """Append a tested-string record (string, verdict) - if `w` was already
    tested, updates only that entry's verdict in place rather than
    duplicating the row; never removes history."""
    entry = _store()[case_id]
    for row in entry["tested_strings"]:
        if row["string"] == w:
            row["verdict"] = verdict_label
            _maybe_save()
            return
    entry["tested_strings"].append({"string": w, "verdict": verdict_label})
    _maybe_save()


def record_example(case_id: str, w: str, is_positive: bool) -> None:
    entry = _store()[case_id]
    bucket = entry["positive_examples"] if is_positive else entry["negative_examples"]
    if w not in bucket:
        bucket.append(w)
        _maybe_save()


def add_hypothesis(case_id: str, rule: m.Rule, note: str = "") -> None:
    """Append a brand-new hypothesis to the history - never replaces an
    earlier one. Becomes the case's `current_hypothesis`. Stores the
    actual Rule object (not just its text) so later stages/components can
    test it against the hidden rule, not merely display it."""
    entry = _store()[case_id]
    record = {"summary": m.describe_rule(rule), "status": STATUS_HYPOTHESIS, "note": note, "rule": rule}
    entry["hypothesis_history"].append(record)
    entry["current_hypothesis"] = record
    _maybe_save()


def set_relevant_information(case_id: str, description: str) -> None:
    """Arc 2: the plain-language description of what about the past the
    machine needs to remember for this case (e.g. 'parity of the number
    of 1s seen so far'). Storage key is canonical arc2_relevant_information
    (stabilization-pass Phase 7) - the public function name is unchanged,
    only the internal Case File key was renamed."""
    _store()[case_id]["arc2_relevant_information"] = description
    _maybe_save()


def set_state_meaning(case_id: str, state_name: str, meaning: str) -> None:
    """Arc 2: record one semantic state's meaning - additive (a dict
    keyed by state name), never clears meanings already recorded for
    other states in the same case."""
    _store()[case_id]["arc2_state_meanings"][state_name] = meaning
    _maybe_save()


def record_tested_history(case_id: str, history: str, resulting_state: str) -> None:
    """Arc 2: append a (history, resulting memory state) pair the learner
    has inspected - if already recorded, updates in place rather than
    duplicating, exactly like record_tested_string in Arc 1."""
    entry = _store()[case_id]
    for row in entry["arc2_tested_histories"]:
        if row["history"] == history:
            row["resulting_state"] = resulting_state
            _maybe_save()
            return
    entry["arc2_tested_histories"].append({"history": history, "resulting_state": resulting_state})
    _maybe_save()


def record_tested_continuation(case_id: str, history_a: str, history_b: str, continuation: str, distinguished: bool) -> None:
    """Arc 2: append a record of one future-continuation test between two
    histories (spec S32-34) - append-only, a full log of what was tried,
    never just the latest result."""
    entry = _store()[case_id]
    entry["arc2_tested_continuations"].append({
        "history_a": history_a, "history_b": history_b,
        "continuation": continuation, "distinguished": distinguished,
    })
    _maybe_save()


def set_memory_size_estimate(case_id: str, n: int) -> None:
    _store()[case_id]["arc2_memory_size_estimate"] = n
    _maybe_save()


def set_dfa_construction(
    case_id: str,
    states: list[str],
    meanings: dict[str, str],
    transitions: dict[tuple[str, str], str],
    start: str | None,
    accept: set[str] | list[str],
) -> None:
    """Arc 3: record the learner's own constructed DFA for this case - the
    learner's state names, never a reference machine's names, since a
    learner may name states however they like (Arc 3 spec's behavioral,
    not structural, validation stance). Overwrites the prior construction
    for this case (the current state of the learner's own checker, not an
    append-only history like hypothesis_history - there is exactly one
    "current construction" per case, same idea as current_hypothesis)."""
    entry = _store()[case_id]
    entry["arc3_dfa_state_set"] = list(states)
    entry["arc3_dfa_state_meanings"] = dict(meanings)
    entry["arc3_dfa_transition_table"] = [[s, a, dest] for (s, a), dest in transitions.items()]
    entry["arc3_dfa_start_state"] = start
    entry["arc3_dfa_accepting_states"] = list(accept)
    entry["arc3_dfa_definition"] = {
        "Q": list(states), "Sigma": sorted({a for (_, a) in transitions.keys()}),
        "q0": start, "F": list(accept),
    }
    _maybe_save()


def record_dfa_test(case_id: str, w: str, verdict_label: str, correct: bool) -> None:
    """Arc 3: append a tested-string record against the learner's own
    construction - if `w` was already tested, updates that entry in place
    rather than duplicating, exactly like record_tested_string."""
    entry = _store()[case_id]
    for row in entry["arc3_dfa_tests"]:
        if row["string"] == w:
            row["verdict"] = verdict_label
            row["correct"] = correct
            _maybe_save()
            return
    entry["arc3_dfa_tests"].append({"string": w, "verdict": verdict_label, "correct": correct})
    _maybe_save()


def record_dfa_counterexample(case_id: str, w: str) -> None:
    """Arc 3: append a genuine counterexample string that exposed an error
    in the learner's construction - append-only, never cleared, so the
    Case File keeps the full record of what broke the machine along the way."""
    entry = _store()[case_id]
    if w not in entry["arc3_dfa_counterexamples"]:
        entry["arc3_dfa_counterexamples"].append(w)
        _maybe_save()


def set_nfa_construction(
    case_id: str,
    states: list[str],
    meanings: dict[str, str],
    transitions: dict[tuple[str, str], set[str]],
    epsilon_transitions: dict[str, set[str]],
    start: str | None,
    accept: set[str] | list[str],
) -> None:
    """Arc 4: record the learner's own constructed NFA/ε-NFA for this case
    - overwrites the prior construction for this case (the current state
    of the learner's own checker), exactly like set_dfa_construction.
    `transitions` values and `epsilon_transitions` values are sets (zero,
    one, or several destinations) - stored as [state, symbol, dest_list]
    / [state, dest_list] rows, never a dict with tuple keys, so the whole
    entry stays JSON-safe."""
    entry = _store()[case_id]
    entry["arc4_nfa_state_set"] = list(states)
    entry["arc4_nfa_state_meanings"] = dict(meanings)
    entry["arc4_nfa_transitions"] = [[s, a, sorted(dests)] for (s, a), dests in transitions.items()]
    entry["arc4_nfa_epsilon_transitions"] = [[s, sorted(dests)] for s, dests in epsilon_transitions.items()]
    entry["arc4_nfa_start_state"] = start
    entry["arc4_nfa_accepting_states"] = list(accept)
    entry["arc4_nfa_definition"] = {
        "Q": list(states), "Sigma": sorted({a for (_, a) in transitions.keys()}),
        "q0": start, "F": list(accept),
        "has_epsilon": bool(epsilon_transitions),
    }
    _maybe_save()


def record_nfa_test(case_id: str, w: str, verdict_label: str, correct: bool) -> None:
    """Arc 4: append a tested-string record against the learner's own NFA
    construction - update in place if already tested, exactly like
    record_dfa_test."""
    entry = _store()[case_id]
    for row in entry["arc4_nfa_tests"]:
        if row["string"] == w:
            row["verdict"] = verdict_label
            row["correct"] = correct
            _maybe_save()
            return
    entry["arc4_nfa_tests"].append({"string": w, "verdict": verdict_label, "correct": correct})
    _maybe_save()


def record_nfa_counterexample(case_id: str, w: str) -> None:
    """Arc 4: append a genuine counterexample string that exposed an error
    in the learner's NFA construction - append-only, exactly like
    record_dfa_counterexample."""
    entry = _store()[case_id]
    if w not in entry["arc4_nfa_counterexamples"]:
        entry["arc4_nfa_counterexamples"].append(w)
        _maybe_save()


def record_nfa_active_state_trace(case_id: str, input_string: str, final_active_states: list[str]) -> None:
    """Arc 4: append one (input, final active state set) pair the learner
    has inspected while executing their own NFA - update in place if the
    same input was already recorded."""
    entry = _store()[case_id]
    for row in entry["arc4_nfa_active_state_traces"]:
        if row["input"] == input_string:
            row["final_active_states"] = sorted(final_active_states)
            _maybe_save()
            return
    entry["arc4_nfa_active_state_traces"].append({"input": input_string, "final_active_states": sorted(final_active_states)})
    _maybe_save()


def record_nfa_epsilon_closure(case_id: str, state: str, closure: set[str] | list[str]) -> None:
    """Arc 4: append one (state, its ε-closure) pair the learner has
    inspected - update in place if that state was already recorded."""
    entry = _store()[case_id]
    for row in entry["arc4_nfa_epsilon_closures"]:
        if row["state"] == state:
            row["closure"] = sorted(closure)
            _maybe_save()
            return
    entry["arc4_nfa_epsilon_closures"].append({"state": state, "closure": sorted(closure)})
    _maybe_save()


def set_regex_expression(case_id: str, expression: str) -> None:
    """Arc 5: record the learner's own regex text for this case - a
    single "current expression" per case (overwrites), exactly like
    set_dfa_construction/set_nfa_construction's own "current construction"
    convention, not an append-only history."""
    _store()[case_id]["arc5_regex_expression"] = expression
    _maybe_save()


def record_regex_test(case_id: str, w: str, verdict_label: str, correct: bool) -> None:
    entry = _store()[case_id]
    for row in entry["arc5_regex_tests"]:
        if row["string"] == w:
            row["verdict"] = verdict_label
            row["correct"] = correct
            _maybe_save()
            return
    entry["arc5_regex_tests"].append({"string": w, "verdict": verdict_label, "correct": correct})
    _maybe_save()


def set_grammar_construction(
    case_id: str, nonterminals: list[str], terminals: list[str],
    productions: list[tuple[str, list[str]]], start: str | None,
) -> None:
    """Arc 5: record the learner's own regular grammar - overwrites the
    prior construction for this case, exactly like set_dfa_construction."""
    entry = _store()[case_id]
    entry["arc5_grammar_nonterminals"] = list(nonterminals)
    entry["arc5_grammar_terminals"] = list(terminals)
    entry["arc5_grammar_productions"] = [[lhs, list(rhs)] for lhs, rhs in productions]
    if start is not None:
        entry.setdefault("arc5_grammar_derivations", [])
    _maybe_save()


def record_grammar_derivation(case_id: str, production_sequence: list[str], generated_string: str) -> None:
    """Arc 5: append one (productions applied, resulting string) record -
    append-only, never cleared, so the Case File keeps the full generation
    history for this grammar (never just the large bounded-sample dump -
    spec S71's "do not store unnecessarily large generated-language
    samples")."""
    entry = _store()[case_id]
    entry["arc5_grammar_derivations"].append({"productions": list(production_sequence), "string": generated_string})
    _maybe_save()


def record_grammar_test(case_id: str, w: str, generated: bool, correct: bool) -> None:
    entry = _store()[case_id]
    for row in entry["arc5_grammar_tests"]:
        if row["string"] == w:
            row["generated"] = generated
            row["correct"] = correct
            _maybe_save()
            return
    entry["arc5_grammar_tests"].append({"string": w, "generated": generated, "correct": correct})
    _maybe_save()


def set_moore_construction(
    case_id: str, states: list[str], outputs: dict[str, str], transitions: dict[tuple[str, str], str],
) -> None:
    """Arc 5: record the learner's own (or chosen reference) Moore machine
    - overwrites the prior construction, exactly like set_dfa_construction."""
    entry = _store()[case_id]
    entry["arc5_moore_states"] = list(states)
    entry["arc5_moore_outputs"] = dict(outputs)
    entry["arc5_moore_transitions"] = [[s, a, dest] for (s, a), dest in transitions.items()]
    _maybe_save()


def set_moore_output_trace(case_id: str, input_string: str, output_sequence: list[str]) -> None:
    _store()[case_id]["arc5_moore_output_trace"] = {"input": input_string, "outputs": list(output_sequence)}
    _maybe_save()


def set_mealy_construction(
    case_id: str, states: list[str], transitions: dict[tuple[str, str], str], transition_outputs: dict[tuple[str, str], str],
) -> None:
    """Arc 5: record the learner's own (or chosen reference) Mealy machine
    - overwrites the prior construction, exactly like set_moore_construction."""
    entry = _store()[case_id]
    entry["arc5_mealy_states"] = list(states)
    entry["arc5_mealy_transition_outputs"] = [[s, a, dest, transition_outputs.get((s, a))] for (s, a), dest in transitions.items()]
    _maybe_save()


def set_mealy_output_trace(case_id: str, input_string: str, output_sequence: list[str]) -> None:
    _store()[case_id]["arc5_mealy_output_trace"] = {"input": input_string, "outputs": list(output_sequence)}
    _maybe_save()


def set_representation_notes(case_id: str, notes: str) -> None:
    _store()[case_id]["arc5_representation_notes"] = notes
    _maybe_save()


# --- Arc 6 mutators ("Turn One Machine Into Another") ----------------------
#
# Every graph/automaton object is stored as a plain, JSON-safe definition
# (state lists, [from, symbol, to] rows, plain regex TEXT via to_text()) -
# never the live dataclass/AST object itself, exactly like Arc 3/4's own
# dfa_definition/nfa_definition fields. None of these ever touch an Arc
# 1-5 field, even when writing to a case an earlier arc already touched.


def set_investigation_brief(case_id: str, source_language: str, source_representation: str,
                             target_representation: str, invariant: str) -> None:
    entry = _store()[case_id]
    entry["arc6_source_language"] = source_language
    entry["arc6_source_representation"] = source_representation
    entry["arc5_representation_notes"] = (entry.get("arc5_representation_notes") or "") + \
        f"\n[Arc 6 brief] target: {target_representation}; invariant: {invariant}"
    _maybe_save()


def set_arc6_regex(case_id: str, regex_text: str) -> None:
    _store()[case_id]["arc6_regex_ast_text"] = regex_text
    _maybe_save()


def set_arc6_thompson(case_id: str, nfa, step_count: int) -> None:
    """`nfa` is a toc_nfa_model.NFA - stored here as the same plain
    definition shape Arc 4's own nfa_definition field already uses."""
    entry = _store()[case_id]
    entry["arc6_thompson_nfa"] = {
        "Q": list(nfa.states), "Sigma": list(nfa.alphabet), "q0": nfa.start, "F": list(nfa.accept),
        "transitions": [[s, a, sorted(dests)] for (s, a), dests in nfa.transitions.items()],
        "epsilon_transitions": [[s, sorted(dests)] for s, dests in nfa.epsilon_transitions.items()],
    }
    entry["arc6_thompson_step_count"] = step_count
    _maybe_save()


def set_arc6_subset_construction(case_id: str, dfa, reachable_subset_labels: list[str]) -> None:
    entry = _store()[case_id]
    entry["arc6_subset_dfa"] = {
        "Q": list(dfa.states), "Sigma": list(dfa.alphabet), "q0": dfa.start, "F": list(dfa.accept),
        "transitions": [[s, a, d] for (s, a), d in dfa.transitions.items()],
    }
    entry["arc6_reachable_subsets"] = list(reachable_subset_labels)
    _maybe_save()


def set_arc6_dfa(case_id: str, dfa, unreachable_states: list[str]) -> None:
    entry = _store()[case_id]
    entry["arc6_dfa"] = {
        "Q": list(dfa.states), "Sigma": list(dfa.alphabet), "q0": dfa.start, "F": list(dfa.accept),
        "transitions": [[s, a, d] for (s, a), d in dfa.transitions.items()],
    }
    entry["arc6_unreachable_states"] = list(unreachable_states)
    _maybe_save()


def set_arc6_minimized_dfa(case_id: str, dfa, equivalence_classes: list[list[str]]) -> None:
    entry = _store()[case_id]
    entry["arc6_minimized_dfa"] = {
        "Q": list(dfa.states), "Sigma": list(dfa.alphabet), "q0": dfa.start, "F": list(dfa.accept),
        "transitions": [[s, a, d] for (s, a), d in dfa.transitions.items()],
    }
    entry["arc6_equivalence_classes"] = [list(grp) for grp in equivalence_classes]
    _maybe_save()


def set_arc6_gnfa(case_id: str, gnfa_states: list[str], elimination_order: list[str]) -> None:
    entry = _store()[case_id]
    entry["arc6_gnfa_states"] = list(gnfa_states)
    entry["arc6_elimination_order"] = list(elimination_order)
    _maybe_save()


def set_arc6_generated_regex(case_id: str, regex_text: str) -> None:
    _store()[case_id]["arc6_generated_regex"] = regex_text
    _maybe_save()


def record_arc6_equivalence_test(case_id: str, w: str, agree: bool) -> None:
    entry = _store()[case_id]
    entry["arc6_equivalence_tests"].append({"string": w, "agree": agree})
    _maybe_save()


def record_arc6_counterexample(case_id: str, w: str) -> None:
    entry = _store()[case_id]
    if w not in entry["arc6_counterexamples"]:
        entry["arc6_counterexamples"].append(w)
        _maybe_save()


def set_arc6_pipeline_defense(case_id: str, defense_text: str) -> None:
    _store()[case_id]["arc6_pipeline_defense"] = defense_text
    _maybe_save()


def set_arc7_language_hypothesis(case_id: str, hypothesis: str) -> None:
    """Arc 7: the learner's classification of a language as
    finite-memory-friendly / candidate hard / uncertain - a hypothesis in
    the Arc 1 sense (never claimed to be a proved theorem)."""
    _store()[case_id]["arc7_language_hypothesis"] = hypothesis
    _maybe_save()


def set_arc7_required_information(case_id: str, description: str) -> None:
    _store()[case_id]["arc7_required_information"] = description
    _maybe_save()


def set_arc7_memory_scheme(case_id: str, scheme_label: str, budget: int | None = None) -> None:
    entry = _store()[case_id]
    entry["arc7_memory_scheme"] = scheme_label
    if budget is not None:
        entry["arc7_memory_budget"] = budget
    _maybe_save()


def record_arc7_history_sample(case_id: str, histories: list[str]) -> None:
    """Append-only, and deliberately bounded by the caller - this stores
    only the small subset of a (bounded, deterministic) generated family
    the learner actually inspected, never the full generated set."""
    entry = _store()[case_id]
    for h in histories:
        if h not in entry["arc7_history_samples"]:
            entry["arc7_history_samples"].append(h)
    _maybe_save()


def record_arc7_collision(case_id: str, summary_label: str, colliding_histories: list[str]) -> None:
    entry = _store()[case_id]
    entry["arc7_collisions"].append({"summary": summary_label, "histories": list(colliding_histories)})
    _maybe_save()


def record_arc7_separating_suffix(case_id: str, history_a: str, history_b: str, suffix: str | None, found: bool) -> None:
    """Append-only log of every separator search the learner ran - a
    found=False entry is recorded exactly like a found=True one (spec
    S39): "no separator found up to the bound," never silently dropped or
    reworded as equivalence."""
    entry = _store()[case_id]
    entry["arc7_separating_suffixes"].append({
        "history_a": history_a, "history_b": history_b, "suffix": suffix, "found": found,
    })
    _maybe_save()


def record_arc7_future_behavior_profile(case_id: str, prefix: str, profile: list[tuple[str, bool]]) -> None:
    entry = _store()[case_id]
    entry["arc7_future_behavior_profiles"].append({
        "prefix": prefix, "results": [[suf, bool(v)] for suf, v in profile],
    })
    _maybe_save()


def record_arc7_candidate_boundary_case(case_id: str, language_id: str, classification: str) -> None:
    """classification in {'finite_memory_friendly', 'candidate_hard', 'uncertain'}."""
    entry = _store()[case_id]
    entry["arc7_candidate_boundary_cases"].append({"language": language_id, "classification": classification})
    _maybe_save()


def set_arc7_machine_independent_argument(case_id: str, argument_text: str) -> None:
    _store()[case_id]["arc7_machine_independent_argument"] = argument_text
    _maybe_save()


def set_arc7_evidence_vs_proof(case_id: str, observed: str, inferred: str, still_needed: str) -> None:
    _store()[case_id]["arc7_evidence_vs_proof"] = {
        "observed": observed, "inferred": inferred, "still_needed": still_needed,
    }
    _maybe_save()


def set_arc7_final_diagnosis(case_id: str, diagnosis_text: str) -> None:
    _store()[case_id]["arc7_final_diagnosis"] = diagnosis_text
    _maybe_save()


def record_arc8_claim(case_id: str, claim_text: str) -> None:
    """Append-only log of every regularity/non-regularity claim the
    learner made about this case (spec: claims preserve history, exactly
    like Arc 1's hypothesis_history - never overwritten)."""
    entry = _store()[case_id]
    entry["arc8_claims"].append(claim_text)
    _maybe_save()


def set_arc8_proof_strategy(case_id: str, strategy_label: str, theorem_used: str | None = None) -> None:
    entry = _store()[case_id]
    entry["arc8_proof_strategy"] = strategy_label
    if theorem_used is not None:
        entry["arc8_theorem_used"] = theorem_used
    _maybe_save()


def record_arc8_quantifier_plan(case_id: str, ordered_step_ids: list[str]) -> None:
    entry = _store()[case_id]
    entry["arc8_quantifier_plan"].append(list(ordered_step_ids))
    _maybe_save()


def set_arc8_pumping_setup(case_id: str, pumping_length: int, witness_word: str) -> None:
    entry = _store()[case_id]
    entry["arc8_pumping_length"] = pumping_length
    entry["arc8_witness_word"] = witness_word
    _maybe_save()


def record_arc8_decomposition(case_id: str, x: str, y: str, z: str) -> None:
    entry = _store()[case_id]
    entry["arc8_decomposition"] = {"x": x, "y": y, "z": z}
    _maybe_save()


def record_arc8_pumping_experiment(case_id: str, i: int, pumped_word: str, in_language: bool) -> None:
    entry = _store()[case_id]
    entry["arc8_pumping_amount"] = i
    entry["arc8_pumping_counterexample"] = {"i": i, "pumped_word": pumped_word, "in_language": in_language}
    _maybe_save()


def record_arc8_invalid_proof_diagnosis(case_id: str, diagnosis_text: str) -> None:
    """Append-only log of invalid-proof-attempt diagnoses the learner
    correctly identified (e.g. 'chose a convenient decomposition instead
    of handling all valid ones') - never overwritten, so a repeated
    misconception check accumulates evidence rather than replacing it."""
    entry = _store()[case_id]
    entry["arc8_invalid_proof_diagnoses"].append(diagnosis_text)
    _maybe_save()


def set_arc8_closure_operation(case_id: str, operation_label: str, construction_summary: dict[str, Any]) -> None:
    entry = _store()[case_id]
    entry["arc8_closure_operation"] = operation_label
    entry["arc8_closure_construction"] = dict(construction_summary)
    _maybe_save()


def set_arc8_closure_argument(case_id: str, argument_text: str) -> None:
    _store()[case_id]["arc8_closure_argument"] = argument_text
    _maybe_save()


def set_arc8_decision(case_id: str, problem_id: str, pipeline_steps: list[str],
                       result_summary: dict[str, Any], witness: str | None) -> None:
    entry = _store()[case_id]
    entry["arc8_decision_problem"] = problem_id
    entry["arc8_decision_pipeline"].append(list(pipeline_steps))
    entry["arc8_decision_result"] = dict(result_summary)
    entry["arc8_decision_witness"] = witness
    _maybe_save()


def set_arc8_evidence_vs_proof(case_id: str, observed: str, inferred: str, still_needed: str) -> None:
    _store()[case_id]["arc8_evidence_vs_proof"] = {
        "observed": observed, "inferred": inferred, "still_needed": still_needed,
    }
    _maybe_save()


def set_arc8_final_case_defense(case_id: str, defense_text: str) -> None:
    _store()[case_id]["arc8_final_case_defense"] = defense_text
    _maybe_save()


def record_arc9_memory_need(case_id: str, description: str) -> None:
    """Arc 9: what the learner identified a machine would actually need
    to remember - a hypothesis in the Arc 1 sense, recorded before any
    stack has necessarily been built yet."""
    _store()[case_id]["arc9_memory_need"] = description
    _maybe_save()


def set_arc9_stack_invariant(case_id: str, phase: str, stack_symbol: str, meaning: str) -> None:
    _store()[case_id]["arc9_stack_invariant"] = {"phase": phase, "stack_symbol": stack_symbol, "meaning": meaning}
    _maybe_save()


def set_arc9_stack_alphabet(case_id: str, symbols: list[str], bottom_marker: str) -> None:
    entry = _store()[case_id]
    entry["arc9_stack_alphabet"] = list(symbols)
    entry["arc9_bottom_marker"] = bottom_marker
    _maybe_save()


def set_arc9_pda_definition(case_id: str, states: list[str], input_alphabet: list[str], stack_alphabet: list[str],
                             start: str, accept: list[str], bottom_marker: str) -> None:
    _store()[case_id]["arc9_pda_definition"] = {
        "states": list(states), "input_alphabet": list(input_alphabet), "stack_alphabet": list(stack_alphabet),
        "start": start, "accept": list(accept), "bottom_marker": bottom_marker,
    }
    _maybe_save()


def set_arc9_machine(case_id: str, description: str, states_count: int, transitions_count: int) -> None:
    _store()[case_id]["arc9_machine"] = {
        "description": description, "states_count": states_count, "transitions_count": transitions_count,
    }
    _maybe_save()


def record_arc9_transition_rule(case_id: str, from_state: str, input_symbol: str | None, required_top: str,
                                 to_state: str, replacement: list[str]) -> None:
    entry = _store()[case_id]
    entry["arc9_transition_rules"].append({
        "from": from_state, "input": input_symbol if input_symbol is not None else "ε",
        "top": required_top, "to": to_state, "replacement": list(replacement) or ["ε"],
    })
    _maybe_save()


def record_arc9_configuration_step(case_id: str, state: str, remaining_input: str, stack_display: str) -> None:
    """Append-only, and deliberately bounded by the caller - a small
    inspected excerpt of a trace, never a full generated execution dump
    (same discipline as Arc 7's history_samples)."""
    entry = _store()[case_id]
    entry["arc9_configuration_trace"].append({
        "state": state, "remaining_input": remaining_input, "stack": stack_display,
    })
    _maybe_save()


def set_arc9_acceptance_mode(case_id: str, mode: str) -> None:
    _store()[case_id]["arc9_acceptance_mode"] = mode
    _maybe_save()


def record_arc9_computation_branch_summary(case_id: str, nodes_explored: int, note: str) -> None:
    entry = _store()[case_id]
    entry["arc9_computation_branches"].append({"nodes_explored": nodes_explored, "note": note})
    _maybe_save()


def set_arc9_successful_branch(case_id: str, path_summary: str) -> None:
    _store()[case_id]["arc9_successful_branch"] = path_summary
    _maybe_save()


def set_arc9_finite_control_role(case_id: str, description: str) -> None:
    _store()[case_id]["arc9_finite_control_role"] = description
    _maybe_save()


def set_arc9_stack_role(case_id: str, description: str) -> None:
    _store()[case_id]["arc9_stack_role"] = description
    _maybe_save()


def set_arc9_nondeterminism_role(case_id: str, description: str) -> None:
    _store()[case_id]["arc9_nondeterminism_role"] = description
    _maybe_save()


def set_arc9_construction_case(case_id: str, description: str) -> None:
    _store()[case_id]["arc9_construction_case"] = description
    _maybe_save()


def record_arc9_debug_finding(case_id: str, finding_text: str) -> None:
    entry = _store()[case_id]
    entry["arc9_debug_findings"].append(finding_text)
    _maybe_save()


def record_arc9_attack_string(case_id: str, string: str, predicted: bool, actual: bool) -> None:
    entry = _store()[case_id]
    entry["arc9_attack_strings"].append({"string": string, "predicted": predicted, "actual": actual})
    _maybe_save()


def set_arc9_final_defense(case_id: str, defense_text: str) -> None:
    _store()[case_id]["arc9_final_defense"] = defense_text
    _maybe_save()


def set_arc10_grammar_definition(case_id: str, terminals: list[str], nonterminals: list[str],
                                  start: str, production_count: int) -> None:
    entry = _store()[case_id]
    entry["arc10_grammar_definition"] = {
        "terminals": list(terminals), "nonterminals": list(nonterminals),
        "start": start, "production_count": production_count,
    }
    entry["arc10_terminals"] = list(terminals)
    entry["arc10_nonterminals"] = list(nonterminals)
    entry["arc10_start_symbol"] = start
    _maybe_save()


def set_arc10_productions(case_id: str, production_texts: list[str]) -> None:
    _store()[case_id]["arc10_productions"] = list(production_texts)
    _maybe_save()


def record_arc10_generated_example(case_id: str, string: str) -> None:
    entry = _store()[case_id]
    if string not in entry["arc10_generated_examples"]:
        entry["arc10_generated_examples"].append(string)
    _maybe_save()


def record_arc10_counterexample(case_id: str, string: str, reason: str) -> None:
    entry = _store()[case_id]
    entry["arc10_counterexamples"].append({"string": string, "reason": reason})
    _maybe_save()


def record_arc10_derivation_step(case_id: str, step_number: int, sentential_form: str, production_used: str) -> None:
    entry = _store()[case_id]
    entry["arc10_derivation_trace"].append({
        "step_number": step_number, "sentential_form": sentential_form, "production_used": production_used,
    })
    _maybe_save()


def set_arc10_parse_tree_summary(case_id: str, yield_string: str, node_count: int, depth: int) -> None:
    _store()[case_id]["arc10_parse_tree_summary"] = {
        "yield": yield_string, "node_count": node_count, "depth": depth,
    }
    _maybe_save()


def set_arc10_ambiguity_evidence(case_id: str, target_string: str, distinct_tree_count: int, is_ambiguous: bool) -> None:
    _store()[case_id]["arc10_ambiguity_evidence"] = {
        "target_string": target_string, "distinct_tree_count": distinct_tree_count, "is_ambiguous": is_ambiguous,
    }
    _maybe_save()


def record_arc10_debugging_evidence(case_id: str, finding_text: str) -> None:
    entry = _store()[case_id]
    entry["arc10_debugging_evidence"].append(finding_text)
    _maybe_save()


def set_arc10_final_conclusion(case_id: str, conclusion_text: str) -> None:
    _store()[case_id]["arc10_final_conclusion"] = conclusion_text
    _maybe_save()


def set_arc11_original_grammar(case_id: str, terminals: list[str], nonterminals: list[str], start: str, production_count: int) -> None:
    _store()[case_id]["arc11_original_grammar"] = {
        "terminals": list(terminals), "nonterminals": list(nonterminals), "start": start, "production_count": production_count,
    }
    _maybe_save()


def set_arc11_nullable_set(case_id: str, nullable: list[str]) -> None:
    _store()[case_id]["arc11_nullable_set"] = list(nullable)
    _maybe_save()


def set_arc11_epsilon_removal_result(case_id: str, before_count: int, after_count: int) -> None:
    _store()[case_id]["arc11_epsilon_removal_result"] = {"before_production_count": before_count, "after_production_count": after_count}
    _maybe_save()


def set_arc11_unit_production_analysis(case_id: str, unit_productions: list[str]) -> None:
    _store()[case_id]["arc11_unit_production_analysis"] = {"unit_productions": list(unit_productions)}
    _maybe_save()


def set_arc11_productive_symbols(case_id: str, symbols: list[str]) -> None:
    _store()[case_id]["arc11_productive_symbols"] = list(symbols)
    _maybe_save()


def set_arc11_reachable_symbols(case_id: str, symbols: list[str]) -> None:
    _store()[case_id]["arc11_reachable_symbols"] = list(symbols)
    _maybe_save()


def set_arc11_useless_symbols(case_id: str, symbols: list[str]) -> None:
    _store()[case_id]["arc11_useless_symbols"] = list(symbols)
    _maybe_save()


def set_arc11_simplified_grammar(case_id: str, production_count: int) -> None:
    _store()[case_id]["arc11_simplified_grammar"] = {"production_count": production_count}
    _maybe_save()


def set_arc11_cnf_grammar(case_id: str, production_count: int, nonterminal_count: int) -> None:
    _store()[case_id]["arc11_cnf_grammar"] = {"production_count": production_count, "nonterminal_count": nonterminal_count}
    _maybe_save()


def set_arc11_gnf_evidence(case_id: str, supported: bool, note: str) -> None:
    _store()[case_id]["arc11_gnf_evidence"] = {"supported": supported, "note": note}
    _maybe_save()


def record_arc11_transformation_step(case_id: str, transformation_name: str, explanation: str) -> None:
    entry = _store()[case_id]
    entry["arc11_transformation_history"].append({"transformation": transformation_name, "explanation": explanation})
    _maybe_save()


def record_arc11_language_preservation_test(case_id: str, target_string: str, before_status: str, after_status: str) -> None:
    entry = _store()[case_id]
    entry["arc11_language_preservation_tests"].append({"target": target_string, "before": before_status, "after": after_status})
    _maybe_save()


def set_arc11_cyk_input(case_id: str, input_string: str) -> None:
    _store()[case_id]["arc11_cyk_input"] = input_string
    _maybe_save()


def set_arc11_cyk_table_summary(case_id: str, accepted: bool, cell_count: int) -> None:
    _store()[case_id]["arc11_cyk_table_summary"] = {"accepted": accepted, "cell_count": cell_count}
    _maybe_save()


def record_arc11_witness(case_id: str, cell_span: str, nonterminal: str, production_text: str) -> None:
    entry = _store()[case_id]
    entry["arc11_witnesses"].append({"cell_span": cell_span, "nonterminal": nonterminal, "production": production_text})
    _maybe_save()


def set_arc11_parse_tree(case_id: str, yield_string: str, node_count: int) -> None:
    _store()[case_id]["arc11_parse_tree"] = {"yield": yield_string, "node_count": node_count}
    _maybe_save()


def set_arc11_final_conclusion(case_id: str, conclusion_text: str) -> None:
    _store()[case_id]["arc11_final_conclusion"] = conclusion_text
    _maybe_save()


def set_arc12_structural_hypothesis(case_id: str, hypothesis_text: str) -> None:
    _store()[case_id]["arc12_structural_hypothesis"] = hypothesis_text
    _maybe_save()


def set_arc12_cfg(case_id: str, production_count: int, start_symbol: str) -> None:
    _store()[case_id]["arc12_cfg"] = {"production_count": production_count, "start_symbol": start_symbol}
    _maybe_save()


def set_arc12_cfg_derivation(case_id: str, target_string: str, step_count: int) -> None:
    _store()[case_id]["arc12_cfg_derivation"] = {"target": target_string, "step_count": step_count}
    _maybe_save()


def set_arc12_parse_tree(case_id: str, yield_string: str, node_count: int) -> None:
    _store()[case_id]["arc12_parse_tree"] = {"yield": yield_string, "node_count": node_count}
    _maybe_save()


def set_arc12_cfg_to_npda_construction(case_id: str, state_count: int, transition_count: int) -> None:
    _store()[case_id]["arc12_cfg_to_npda_construction"] = {"state_count": state_count, "transition_count": transition_count}
    _maybe_save()


def set_arc12_npda_execution(case_id: str, target_string: str, accepted: bool) -> None:
    _store()[case_id]["arc12_npda_execution"] = {"target": target_string, "accepted": accepted}
    _maybe_save()


def set_arc12_npda_to_cfg_construction(case_id: str, production_count: int) -> None:
    _store()[case_id]["arc12_npda_to_cfg_construction"] = {"production_count": production_count}
    _maybe_save()


def record_arc12_equivalence_evidence(case_id: str, target_string: str, cfg_side: bool, pda_side: bool) -> None:
    entry = _store()[case_id]
    entry["arc12_equivalence_evidence"].append({"target": target_string, "cfg_side": cfg_side, "pda_side": pda_side})
    _maybe_save()


def set_arc12_nondeterminism_analysis(case_id: str, description: str) -> None:
    _store()[case_id]["arc12_nondeterminism_analysis"] = description
    _maybe_save()


def set_arc12_determinism_analysis(case_id: str, is_deterministic: bool, description: str) -> None:
    _store()[case_id]["arc12_determinism_analysis"] = {"is_deterministic": is_deterministic, "description": description}
    _maybe_save()


def set_arc12_final_conclusion(case_id: str, conclusion_text: str) -> None:
    _store()[case_id]["arc12_final_conclusion"] = conclusion_text
    _maybe_save()


# --- Arc 13 mutators ("When a Stack Isn't Enough") --------------------------
#
# Every graph/machine object is stored as a plain, JSON-safe description
# (a string summary, small counts) - never a live PDA/Grammar dataclass,
# matching every earlier arc's own discipline. None of these ever touch
# an Arc 1-12 field, even when writing to a case an earlier arc already
# touched.


def set_arc13_memory_pressure(case_id: str, description: str) -> None:
    _store()[case_id]["arc13_memory_pressure"] = description
    _maybe_save()


def set_arc13_candidate_language(case_id: str, description: str) -> None:
    _store()[case_id]["arc13_candidate_language"] = description
    _maybe_save()


def set_arc13_pda_attempt(case_id: str, description: str) -> None:
    _store()[case_id]["arc13_pda_attempt"] = description
    _maybe_save()


def set_arc13_obligation_analysis(case_id: str, description: str) -> None:
    _store()[case_id]["arc13_obligation_analysis"] = description
    _maybe_save()


def set_arc13_pumping_length(case_id: str, p: int) -> None:
    _store()[case_id]["arc13_pumping_length"] = p
    _maybe_save()


def set_arc13_witness(case_id: str, witness: str) -> None:
    _store()[case_id]["arc13_witness"] = witness
    _maybe_save()


def set_arc13_decomposition_strategy(case_id: str, description: str) -> None:
    _store()[case_id]["arc13_decomposition_strategy"] = description
    _maybe_save()


def record_arc13_decomposition_class(case_id: str, class_name: str, discharged: bool) -> None:
    """Append-only, never cleared - update-in-place if the same class
    name was already recorded, exactly like record_tested_string."""
    entry = _store()[case_id]
    for row in entry["arc13_decomposition_classes"]:
        if row["class_name"] == class_name:
            row["discharged"] = discharged
            _maybe_save()
            return
    entry["arc13_decomposition_classes"].append({"class_name": class_name, "discharged": discharged})
    _maybe_save()


def set_arc13_pumping_attack(case_id: str, description: str) -> None:
    _store()[case_id]["arc13_pumping_attack"] = description
    _maybe_save()


def set_arc13_closure_strategy(case_id: str, description: str) -> None:
    _store()[case_id]["arc13_closure_strategy"] = description
    _maybe_save()


def set_arc13_boundary_classification(case_id: str, language: str, classification: str) -> None:
    _store()[case_id]["arc13_boundary_classification"] = {"language": language, "classification": classification}
    _maybe_save()


def set_arc13_proof_defense(case_id: str, defense_text: str) -> None:
    _store()[case_id]["arc13_proof_defense"] = defense_text
    _maybe_save()


def set_arc13_final_conclusion(case_id: str, conclusion_text: str) -> None:
    _store()[case_id]["arc13_final_conclusion"] = conclusion_text
    _maybe_save()


def set_arc14_machine_design(case_id: str, description: str) -> None:
    _store()[case_id]["arc14_machine_design"] = description
    _maybe_save()


def set_arc14_tape_model(case_id: str, description: str) -> None:
    _store()[case_id]["arc14_tape_model"] = description
    _maybe_save()


def set_arc14_marking_strategy(case_id: str, description: str) -> None:
    _store()[case_id]["arc14_marking_strategy"] = description
    _maybe_save()


def set_arc14_transformation_program(case_id: str, description: str) -> None:
    _store()[case_id]["arc14_transformation_program"] = description
    _maybe_save()


def set_arc14_variant(case_id: str, description: str) -> None:
    _store()[case_id]["arc14_variant"] = description
    _maybe_save()


def set_arc14_machine_encoding(case_id: str, encoded: str) -> None:
    _store()[case_id]["arc14_machine_encoding"] = encoded
    _maybe_save()


def set_arc14_input_encoding(case_id: str, description: str) -> None:
    _store()[case_id]["arc14_input_encoding"] = description
    _maybe_save()


def set_arc14_simulation_trace(case_id: str, description: str) -> None:
    _store()[case_id]["arc14_simulation_trace"] = description
    _maybe_save()


def set_arc14_universal_machine(case_id: str, description: str) -> None:
    _store()[case_id]["arc14_universal_machine"] = description
    _maybe_save()


def set_arc14_final_conclusion(case_id: str, conclusion_text: str) -> None:
    _store()[case_id]["arc14_final_conclusion"] = conclusion_text
    _maybe_save()


def set_arc15_decision_status(case_id: str, description: str) -> None:
    _store()[case_id]["arc15_decision_status"] = description
    _maybe_save()


def set_arc15_recognizability_status(case_id: str, description: str) -> None:
    _store()[case_id]["arc15_recognizability_status"] = description
    _maybe_save()


def set_arc15_diagonal_argument(case_id: str, description: str) -> None:
    _store()[case_id]["arc15_diagonal_argument"] = description
    _maybe_save()


def set_arc15_reduction(case_id: str, source: str, target: str, equivalence_description: str) -> None:
    _store()[case_id]["arc15_reduction_source"] = source
    _store()[case_id]["arc15_reduction_target"] = target
    _store()[case_id]["arc15_reduction_equivalence"] = equivalence_description
    _maybe_save()


def set_arc15_pcp(case_id: str, instance_description: str, match_description: str) -> None:
    _store()[case_id]["arc15_pcp_instance"] = instance_description
    _store()[case_id]["arc15_pcp_match"] = match_description
    _maybe_save()


def set_arc15_rice_property(case_id: str, description: str) -> None:
    _store()[case_id]["arc15_rice_property"] = description
    _maybe_save()


def set_arc15_boundary_classification(case_id: str, description: str) -> None:
    _store()[case_id]["arc15_boundary_classification"] = description
    _maybe_save()


def set_arc15_proof_strategy(case_id: str, description: str) -> None:
    _store()[case_id]["arc15_proof_strategy"] = description
    _maybe_save()


def set_arc15_final_conclusion(case_id: str, conclusion_text: str) -> None:
    _store()[case_id]["arc15_final_conclusion"] = conclusion_text
    _maybe_save()


# --- Arc 15 structured investigation record (additive; the nine text fields above are unchanged). One dict, one place, with
# sections for the decision contract, recognizer findings, the race, the oracle proof, reductions, PCP, Rice and the boundary
# map, plus a CLAIM HISTORY that is only ever appended to (statuses HYPOTHESIS -> TESTED -> COUNTEREXAMPLE FOUND / PROVED).

ARC15_DICT_SECTIONS = ("decision_contract", "recognizer", "race", "oracle", "pcp", "boundary")
ARC15_LIST_SECTIONS = ("reductions", "rice", "claims")
ARC15_CLAIM_STATUSES = ("HYPOTHESIS", "TESTED", "COUNTEREXAMPLE FOUND", "PROVED")


def _empty_investigation() -> dict[str, Any]:
    return {**{k: {} for k in ARC15_DICT_SECTIONS}, **{k: [] for k in ARC15_LIST_SECTIONS}}


def _copy_investigation(value: Any) -> dict[str, Any]:
    """A deep, JSON-safe copy; an Arc-1-14-era or malformed value becomes the empty record (never an error)."""
    out = _empty_investigation()
    if not isinstance(value, dict):
        return out
    for k in ARC15_DICT_SECTIONS:
        if isinstance(value.get(k), dict):
            out[k] = {str(a): b for a, b in value[k].items()}
    for k in ARC15_LIST_SECTIONS:
        if isinstance(value.get(k), list):
            out[k] = [dict(x) for x in value[k] if isinstance(x, dict)]
    return out


def _investigation(case_id: str) -> dict[str, Any]:
    entry = _store()[case_id]
    inv = entry.get("arc15_investigation")
    if not isinstance(inv, dict) or any(k not in inv for k in ARC15_DICT_SECTIONS + ARC15_LIST_SECTIONS):
        inv = entry["arc15_investigation"] = _copy_investigation(inv)
    return inv


def set_arc15_section(case_id: str, section: str, value: dict[str, Any]) -> None:
    """Replace one DICT section of the Arc 15 investigation record (decision_contract, recognizer, race, oracle, pcp, boundary)."""
    if section not in ARC15_DICT_SECTIONS:
        raise ValueError(f"unknown Arc 15 section {section!r}; expected one of {ARC15_DICT_SECTIONS}")
    _investigation(case_id)[section] = dict(value)
    _maybe_save()


def update_arc15_section(case_id: str, section: str, **fields: Any) -> None:
    """Merge fields into one DICT section (earlier fields are kept)."""
    if section not in ARC15_DICT_SECTIONS:
        raise ValueError(f"unknown Arc 15 section {section!r}; expected one of {ARC15_DICT_SECTIONS}")
    _investigation(case_id)[section].update(fields)
    _maybe_save()


def add_arc15_record(case_id: str, section: str, record: dict[str, Any], key: str | None = None) -> None:
    """Append to a LIST section (reductions, rice). With `key`, a record whose `key` field matches is replaced in place instead of duplicated."""
    if section not in ("reductions", "rice"):
        raise ValueError(f"unknown Arc 15 list section {section!r}")
    rows = _investigation(case_id)[section]
    if key is not None:
        for i, r in enumerate(rows):
            if r.get(key) == record.get(key):
                rows[i] = dict(record)
                break
        else:
            rows.append(dict(record))
    else:
        rows.append(dict(record))
    _maybe_save()


def record_arc15_claim(case_id: str, stage: str, claim: str, status: str) -> None:
    """Append a claim to the history. Earlier claims are never overwritten; a repeated (stage, claim, status) is not duplicated."""
    if status not in ARC15_CLAIM_STATUSES:
        raise ValueError(f"unknown claim status {status!r}; expected one of {ARC15_CLAIM_STATUSES}")
    rows = _investigation(case_id)["claims"]
    row = {"stage": stage, "claim": claim, "status": status}
    if not rows or rows[-1] != row:
        rows.append(row)
    _maybe_save()


def arc15_investigation(case_id: str) -> dict[str, Any]:
    return _copy_investigation(_store()[case_id].get("arc15_investigation"))


def set_arc16_case(case_id: str, arc16_case_id: str, problem_statement: str) -> None:
    _store()[case_id]["arc16_case_id"] = arc16_case_id
    _store()[case_id]["arc16_problem_statement"] = problem_statement
    _maybe_save()


def set_arc16_hypothesis(case_id: str, hypothesis_text: str) -> None:
    """Appends rather than overwrites - preserves the evolution of the
    learner's thinking, per this course's own established Case File
    convention (hypothesis history is never silently discarded)."""
    entry = _store()[case_id]
    if entry.get("arc16_hypothesis"):
        entry["arc16_hypothesis"] = entry["arc16_hypothesis"] + " || THEN: " + hypothesis_text
    else:
        entry["arc16_hypothesis"] = hypothesis_text
    _maybe_save()


def set_arc16_selected_model(case_id: str, model_and_justification: str) -> None:
    _store()[case_id]["arc16_selected_model"] = model_and_justification
    _maybe_save()


def set_arc16_evidence(case_id: str, evidence_text: str) -> None:
    _store()[case_id]["arc16_evidence"] = evidence_text
    _maybe_save()


def set_arc16_counterexample(case_id: str, counterexample_text: str) -> None:
    _store()[case_id]["arc16_counterexample"] = counterexample_text
    _maybe_save()


def set_arc16_construction(case_id: str, construction_text: str) -> None:
    _store()[case_id]["arc16_construction"] = construction_text
    _maybe_save()


def set_arc16_proof_method(case_id: str, proof_method_text: str) -> None:
    _store()[case_id]["arc16_proof_method"] = proof_method_text
    _maybe_save()


def set_arc16_final_classification(case_id: str, classification_text: str) -> None:
    _store()[case_id]["arc16_final_classification"] = classification_text
    _maybe_save()


def set_arc16_final_defense(case_id: str, defense_text: str) -> None:
    _store()[case_id]["arc16_final_defense"] = defense_text
    _maybe_save()


def get_current_hypothesis_rule(case_id: str) -> m.Rule | None:
    entry = get_case(case_id)
    if not entry or not entry.get("current_hypothesis"):
        return None
    return entry["current_hypothesis"]["rule"]


def update_current_hypothesis_status(case_id: str, status: str, note: str = "") -> None:
    """Update the STATUS of the current (most recent) hypothesis in place -
    this reflects new evidence about the same still-current claim, not a
    new claim, so it is not a violation of "never overwrite history": the
    text of every past hypothesis in hypothesis_history remains untouched."""
    entry = _store()[case_id]
    current = entry.get("current_hypothesis")
    if current is not None:
        current["status"] = status
        if note:
            current["note"] = note
        _maybe_save()


def set_language_description(case_id: str, description: str) -> None:
    _store()[case_id]["language_description"] = description
    _maybe_save()


def _kv(rec: dict[str, Any], skip: set) -> str:
    return "; ".join(f"{k}: {v}" for k, v in rec.items() if k not in skip and v not in (None, ""))


def _render_arc15_investigation(inv: dict[str, Any]) -> None:
    """The Arc 15 structured record. Every field of every section renders: a headline for the fields the dossier highlights, then the rest of
    the section's fields as 'key: value' - so no write to the record is ever invisible in the dossier."""
    dc = inv["decision_contract"]
    if dc:
        st.markdown(f"Decision contract: machine {dc.get('machine', '?')} for {dc.get('language', '?')} - "
                    f"{'verified decider' if dc.get('verified_decider') else 'not yet a verified decider'} ({dc.get('tested', 0)} inputs tested)"
                    f"{' - filed' if dc.get('filed') else ''}. {_kv(dc, {'machine', 'language', 'verified_decider', 'tested', 'filed'})}")
    rc = inv["recognizer"]
    if rc:
        st.markdown(f"Recognizer finding: {rc.get('machine', '?')} is {rc.get('classification', '?')}; {rc.get('observation', '')}. {_kv(rc, {'machine', 'classification', 'observation'})}")
    rg = inv["race"]
    if rg:
        st.markdown(f"Dovetailing race: schedule {rg.get('schedule', '?')} - winner {rg.get('winner', 'none')} after {rg.get('ticks', '?')} steps; {rg.get('note', '')}. "
                    f"{_kv(rg, {'schedule', 'winner', 'ticks', 'note'})}")
    orc = inv["oracle"]
    if orc:
        st.markdown(f"Oracle proof: prediction {orc.get('prediction', '?')} / actual {orc.get('actual', '?')} - "
                    f"{'contradiction derived' if orc.get('contradiction') else 'no contradiction yet'}; theorem {'stated' if orc.get('theorem_stated') else 'not yet stated'}. "
                    f"{_kv(orc, {'prediction', 'actual', 'contradiction', 'theorem_stated'})}")
    for r in inv["reductions"]:
        st.markdown(f"Reduction: {r.get('source', '?')} ≤m {r.get('target', '?')} - {r.get('status', '?')}. {_kv(r, {'source', 'target', 'status'})}")
    pc = inv["pcp"]
    if pc:
        st.markdown(f"PCP record: {pc.get('instance', '?')} - {pc.get('status', '?')} (depth bound {pc.get('depth_bound', '?')}, explored {pc.get('explored', '?')}). "
                    f"{_kv(pc, {'instance', 'status', 'depth_bound', 'explored'})}")
    for r in inv["rice"]:
        st.markdown(f"Rice classification: {r.get('property', '?')} - {'Rice applies' if r.get('rice_applies') else 'Rice does not apply'}. {_kv(r, {'property', 'rice_applies'})}")
    bm = inv["boundary"]
    if bm:
        st.markdown("Boundary map: " + "; ".join(f"{k} → {v}" for k, v in bm.items()))
    for c in inv["claims"]:
        st.markdown(f"Claim ({c.get('stage', '?')}): {c.get('claim', '')} [{c.get('status', '?')}]")


def render_summary(case_id: str) -> None:
    """The compact investigative-record view (Arc 1 spec S50) - never a
    scoreboard, never gamified. Renders nothing but plain, honest record
    text: this case's alphabet, examples, and hypothesis timeline."""
    entry = get_case(case_id)
    if entry is None:
        st.info("This case has not been opened yet.")
        return

    st.markdown(f"### 📁 CASE {entry['case_number']} — {entry['title']}")
    alphabet_text = ", ".join(entry["alphabet"])
    st.markdown(f"**Alphabet:** Σ = {{{alphabet_text}}}")

    description = entry["language_description"]
    st.markdown(f"**Language:** {description}" if description else "**Language:** *not yet formalized*")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Positive examples (belong):**")
        st.code(", ".join(entry["positive_examples"]) or "(none recorded yet)", language=None)
    with col2:
        st.markdown("**Negative examples (do not belong):**")
        st.code(", ".join(entry["negative_examples"]) or "(none recorded yet)", language=None)

    st.markdown("**Hypothesis history:**")
    if not entry["hypothesis_history"]:
        st.caption("No hypotheses recorded yet.")
    for i, h in enumerate(entry["hypothesis_history"], start=1):
        marker = "→ " if h is entry["current_hypothesis"] else "  "
        st.markdown(f"{marker}**{i}.** {h['summary']} — `{h['status']}`")
        if h.get("note"):
            st.caption(h["note"])

    if entry.get("arc2_relevant_information") or entry.get("arc2_state_meanings"):
        st.markdown("**Arc 2 — Memory design:**")
        if entry.get("arc2_relevant_information"):
            st.markdown(f"Relevant memory: {entry['arc2_relevant_information']}")
        if entry.get("arc2_memory_size_estimate") is not None:
            st.caption(f"Memory situations: {entry['arc2_memory_size_estimate']}")
        for state_name, meaning in entry.get("arc2_state_meanings", {}).items():
            st.markdown(f"- **{state_name}** — {meaning}")

    if entry.get("arc3_dfa_definition"):
        st.markdown("**Arc 3 — DFA construction:**")
        defn = entry["arc3_dfa_definition"]
        st.markdown(f"States: {{{', '.join(defn.get('Q', []))}}}  ·  Start: {defn.get('q0')}  ·  Accepting: {{{', '.join(defn.get('F', []))}}}")
        if entry.get("arc3_dfa_counterexamples"):
            st.caption(f"Counterexamples found along the way: {', '.join(entry['arc3_dfa_counterexamples'])}")

    if entry.get("arc4_nfa_definition"):
        st.markdown("**Arc 4 — NFA construction:**")
        defn = entry["arc4_nfa_definition"]
        eps_note = " (uses ε-transitions)" if defn.get("has_epsilon") else ""
        st.markdown(f"States: {{{', '.join(defn.get('Q', []))}}}  ·  Start: {defn.get('q0')}  ·  Accepting: {{{', '.join(defn.get('F', []))}}}{eps_note}")
        if entry.get("arc4_nfa_counterexamples"):
            st.caption(f"Counterexamples found along the way: {', '.join(entry['arc4_nfa_counterexamples'])}")

    if entry.get("arc5_regex_expression") or entry.get("arc5_grammar_productions") or entry.get("arc5_moore_states") or entry.get("arc5_mealy_states"):
        st.markdown("**Arc 5 — Alternative representations:**")
        if entry.get("arc5_regex_expression"):
            st.markdown(f"Regex: `{entry['arc5_regex_expression']}`")
        if entry.get("arc5_grammar_productions"):
            prods = ", ".join(f"{lhs} → {''.join(rhs)}" for lhs, rhs in entry["arc5_grammar_productions"])
            st.markdown(f"Grammar: {prods}  ·  Start: `{entry.get('arc5_grammar_nonterminals', [None])[0]}`")
        if entry.get("arc5_moore_states"):
            st.markdown(f"Moore machine: states {{{', '.join(entry['arc5_moore_states'])}}}")
        if entry.get("arc5_mealy_states"):
            st.markdown(f"Mealy machine: states {{{', '.join(entry['arc5_mealy_states'])}}}")
        if entry.get("arc5_representation_notes"):
            st.caption(entry["arc5_representation_notes"])

    if entry.get("arc6_regex_ast_text") or entry.get("arc6_minimized_dfa") or entry.get("arc6_generated_regex"):
        st.markdown("**Arc 6 — Conversion pipeline:**")
        if entry.get("arc6_source_language"):
            st.markdown(f"Investigation brief: `{entry['arc6_source_language']}`")
        if entry.get("arc6_regex_ast_text"):
            st.markdown(f"Source regex: `{entry['arc6_regex_ast_text']}`")
        if entry.get("arc6_thompson_step_count"):
            st.markdown(f"Thompson construction: {entry['arc6_thompson_step_count']} steps")
        if entry.get("arc6_minimized_dfa"):
            st.markdown(f"Minimized DFA: {len(entry['arc6_minimized_dfa']['Q'])} states "
                        f"(removed unreachable: {entry.get('arc6_unreachable_states') or 'none'})")
        if entry.get("arc6_generated_regex"):
            st.markdown(f"Generated regex (via state elimination): `{entry['arc6_generated_regex']}`")
        if entry.get("arc6_counterexamples"):
            st.warning(f"Counterexamples found: {entry['arc6_counterexamples']}")

    if entry.get("arc7_language_hypothesis") or entry.get("arc7_collisions") or entry.get("arc7_final_diagnosis"):
        st.markdown("**Arc 7 — Finite-memory investigation:**")
        if entry.get("arc7_language_hypothesis"):
            st.markdown(f"Hypothesis: {entry['arc7_language_hypothesis']}")
        if entry.get("arc7_required_information"):
            st.markdown(f"Required information: {entry['arc7_required_information']}")
        if entry.get("arc7_memory_scheme"):
            budget_note = f" (budget: {entry['arc7_memory_budget']})" if entry.get("arc7_memory_budget") is not None else ""
            st.markdown(f"Proposed compression: {entry['arc7_memory_scheme']}{budget_note}")
        if entry.get("arc7_collisions"):
            st.markdown(f"Collisions found: {len(entry['arc7_collisions'])}")
            for c in entry["arc7_collisions"][-3:]:
                st.caption(f"- under `{c['summary']}`: {c['histories']}")
        if entry.get("arc7_separating_suffixes"):
            found_count = sum(1 for s in entry["arc7_separating_suffixes"] if s["found"])
            st.markdown(f"Separator searches: {len(entry['arc7_separating_suffixes'])} "
                        f"({found_count} found a real witness, "
                        f"{len(entry['arc7_separating_suffixes']) - found_count} found none within the tested bound)")
        if entry.get("arc7_machine_independent_argument"):
            st.markdown(f"Machine-independent argument: {entry['arc7_machine_independent_argument']}")
        if entry.get("arc7_evidence_vs_proof"):
            evp = entry["arc7_evidence_vs_proof"]
            st.markdown(f"Evidence vs proof — observed: {evp['observed']}; inferred: {evp['inferred']}; "
                        f"still needed: {evp['still_needed']}")
        if entry.get("arc7_final_diagnosis"):
            st.success(f"Final diagnosis: {entry['arc7_final_diagnosis']}")

    if any(entry.get(k) for k in (
        "arc8_claims", "arc8_closure_operation", "arc8_final_case_defense", "arc8_decision_problem",
        "arc8_witness_word", "arc8_evidence_vs_proof", "arc8_pumping_counterexample",
        "arc8_invalid_proof_diagnoses", "arc8_quantifier_plan", "arc8_decision_pipeline",
        "arc8_proof_strategy",
    )):
        st.markdown("**Arc 8 — Proof & Decision Dossier:**")
        if entry.get("arc8_claims"):
            st.markdown(f"Claims made: {len(entry['arc8_claims'])}")
            for c in entry["arc8_claims"][-3:]:
                st.caption(f"- {c}")
        if entry.get("arc8_proof_strategy"):
            theorem_note = f" (theorem: {entry['arc8_theorem_used']})" if entry.get("arc8_theorem_used") else ""
            st.markdown(f"Proof strategy: {entry['arc8_proof_strategy']}{theorem_note}")
        if entry.get("arc8_witness_word") is not None:
            st.markdown(f"Witness word: `{entry['arc8_witness_word']}` (pumping length p = {entry.get('arc8_pumping_length')})")
        if entry.get("arc8_decomposition"):
            d = entry["arc8_decomposition"]
            st.markdown(f"Decomposition: x={d['x']!r}, y={d['y']!r}, z={d['z']!r}")
        if entry.get("arc8_pumping_counterexample"):
            pc = entry["arc8_pumping_counterexample"]
            st.markdown(f"Pumping experiment: i={pc['i']} -> `{pc['pumped_word']}` "
                        f"({'in' if pc['in_language'] else 'NOT in'} language)")
        if entry.get("arc8_invalid_proof_diagnoses"):
            st.markdown(f"Invalid-proof diagnoses caught: {len(entry['arc8_invalid_proof_diagnoses'])}")
        if entry.get("arc8_closure_operation"):
            st.markdown(f"Closure operation: {entry['arc8_closure_operation']} — {entry.get('arc8_closure_construction')}")
        if entry.get("arc8_closure_argument"):
            st.markdown(f"Closure argument: {entry['arc8_closure_argument']}")
        if entry.get("arc8_decision_problem"):
            st.markdown(f"Decision problem: {entry['arc8_decision_problem']} — result: {entry.get('arc8_decision_result')}")
            if entry.get("arc8_decision_witness") is not None:
                st.markdown(f"Decision witness: `{entry['arc8_decision_witness']}`")
        if entry.get("arc8_evidence_vs_proof"):
            evp = entry["arc8_evidence_vs_proof"]
            st.markdown(f"Evidence vs proof — observed: {evp['observed']}; inferred: {evp['inferred']}; "
                        f"still needed: {evp['still_needed']}")
        if entry.get("arc8_final_case_defense"):
            st.success(f"Final case defense: {entry['arc8_final_case_defense']}")

    _ARC9_SUMMARY_KEYS = (
        "arc9_memory_need", "arc9_stack_invariant", "arc9_stack_alphabet", "arc9_pda_definition",
        "arc9_machine", "arc9_transition_rules", "arc9_configuration_trace", "arc9_acceptance_mode",
        "arc9_computation_branches", "arc9_successful_branch", "arc9_finite_control_role",
        "arc9_stack_role", "arc9_nondeterminism_role", "arc9_construction_case", "arc9_debug_findings",
        "arc9_attack_strings", "arc9_final_defense",
    )
    if any(entry.get(k) for k in _ARC9_SUMMARY_KEYS):
        st.markdown("**Arc 9 — Stack Machine Dossier:**")
        if entry.get("arc9_memory_need"):
            st.markdown(f"Memory need identified: {entry['arc9_memory_need']}")
        if entry.get("arc9_stack_alphabet"):
            st.markdown(f"Stack alphabet: {{{', '.join(entry['arc9_stack_alphabet'])}}} "
                        f"(bottom marker: {entry.get('arc9_bottom_marker')})")
        if entry.get("arc9_stack_invariant"):
            si = entry["arc9_stack_invariant"]
            st.markdown(f"Stack invariant ({si['phase']}): each {si['stack_symbol']!r} means {si['meaning']}")
        if entry.get("arc9_pda_definition"):
            pdef = entry["arc9_pda_definition"]
            st.markdown(f"PDA definition: {len(pdef['states'])} states, start={pdef['start']}, "
                        f"accept={pdef['accept']}, acceptance driven by convention")
        if entry.get("arc9_machine"):
            mach = entry["arc9_machine"]
            st.markdown(f"Machine: {mach['description']} ({mach['states_count']} states, {mach['transitions_count']} transitions)")
        if entry.get("arc9_transition_rules"):
            st.markdown(f"Transition rules recorded: {len(entry['arc9_transition_rules'])}")
        if entry.get("arc9_acceptance_mode"):
            st.markdown(f"Acceptance mode: {entry['arc9_acceptance_mode']}")
        if entry.get("arc9_configuration_trace"):
            st.markdown(f"Configuration steps recorded: {len(entry['arc9_configuration_trace'])}")
        if entry.get("arc9_computation_branches"):
            st.markdown(f"Computation-tree searches recorded: {len(entry['arc9_computation_branches'])}")
        if entry.get("arc9_successful_branch"):
            st.markdown(f"Successful branch: {entry['arc9_successful_branch']}")
        if entry.get("arc9_finite_control_role"):
            st.markdown(f"Finite control's role: {entry['arc9_finite_control_role']}")
        if entry.get("arc9_stack_role"):
            st.markdown(f"Stack's role: {entry['arc9_stack_role']}")
        if entry.get("arc9_nondeterminism_role"):
            st.markdown(f"Nondeterminism's role: {entry['arc9_nondeterminism_role']}")
        if entry.get("arc9_construction_case"):
            st.markdown(f"Construction case: {entry['arc9_construction_case']}")
        if entry.get("arc9_debug_findings"):
            st.markdown(f"Debug findings: {len(entry['arc9_debug_findings'])}")
        if entry.get("arc9_attack_strings"):
            st.markdown(f"Attack strings tried: {len(entry['arc9_attack_strings'])}")
        if entry.get("arc9_final_defense"):
            st.success(f"Final defense: {entry['arc9_final_defense']}")

    _ARC10_SUMMARY_KEYS = (
        "arc10_grammar_definition", "arc10_productions", "arc10_generated_examples",
        "arc10_counterexamples", "arc10_derivation_trace", "arc10_parse_tree_summary",
        "arc10_ambiguity_evidence", "arc10_debugging_evidence", "arc10_final_conclusion",
    )
    if any(entry.get(k) for k in _ARC10_SUMMARY_KEYS):
        st.markdown("**Arc 10 — Grammar Dossier:**")
        if entry.get("arc10_grammar_definition"):
            gd = entry["arc10_grammar_definition"]
            st.markdown(f"Grammar: {len(gd['nonterminals'])} nonterminal(s), {len(gd['terminals'])} terminal(s), "
                        f"start={gd['start']}, {gd['production_count']} production(s)")
        if entry.get("arc10_productions"):
            st.markdown(f"Productions recorded: {len(entry['arc10_productions'])}")
        if entry.get("arc10_generated_examples"):
            st.markdown(f"Generated examples: {', '.join(f'`{s}`' for s in entry['arc10_generated_examples'][:8])}")
        if entry.get("arc10_counterexamples"):
            st.markdown(f"Counterexamples found: {len(entry['arc10_counterexamples'])}")
        if entry.get("arc10_derivation_trace"):
            st.markdown(f"Derivation steps recorded: {len(entry['arc10_derivation_trace'])}")
        if entry.get("arc10_parse_tree_summary"):
            pt = entry["arc10_parse_tree_summary"]
            st.markdown(f"Parse tree: yield=`{pt['yield']}`, {pt['node_count']} node(s), depth {pt['depth']}")
        if entry.get("arc10_ambiguity_evidence"):
            ae = entry["arc10_ambiguity_evidence"]
            verdict = "AMBIGUOUS" if ae["is_ambiguous"] else "no ambiguity found (evidence, not proof)"
            st.markdown(f"Ambiguity investigation on `{ae['target_string']}`: {ae['distinct_tree_count']} distinct "
                        f"tree structure(s) found - {verdict}")
        if entry.get("arc10_debugging_evidence"):
            st.markdown(f"Debugging findings: {len(entry['arc10_debugging_evidence'])}")
        if entry.get("arc10_final_conclusion"):
            st.success(f"Final conclusion: {entry['arc10_final_conclusion']}")

    _ARC11_SUMMARY_KEYS = (
        "arc11_original_grammar", "arc11_nullable_set", "arc11_epsilon_removal_result",
        "arc11_unit_production_analysis", "arc11_productive_symbols", "arc11_reachable_symbols",
        "arc11_useless_symbols", "arc11_simplified_grammar", "arc11_cnf_grammar", "arc11_gnf_evidence",
        "arc11_transformation_history", "arc11_language_preservation_tests", "arc11_cyk_input",
        "arc11_cyk_table_summary", "arc11_witnesses", "arc11_parse_tree", "arc11_final_conclusion",
    )
    if any(entry.get(k) for k in _ARC11_SUMMARY_KEYS):
        st.markdown("**Arc 11 — Computable Grammar Dossier:**")
        if entry.get("arc11_original_grammar"):
            og = entry["arc11_original_grammar"]
            st.markdown(f"Original grammar: {len(og['nonterminals'])} nonterminal(s), start={og['start']}, {og['production_count']} production(s)")
        if entry.get("arc11_nullable_set"):
            st.markdown(f"Nullable set: {{{', '.join(entry['arc11_nullable_set'])}}}")
        if entry.get("arc11_epsilon_removal_result"):
            er = entry["arc11_epsilon_removal_result"]
            st.markdown(f"Epsilon removal: {er['before_production_count']} → {er['after_production_count']} production(s)")
        if entry.get("arc11_unit_production_analysis"):
            st.markdown(f"Unit productions found: {len(entry['arc11_unit_production_analysis']['unit_productions'])}")
        if entry.get("arc11_productive_symbols"):
            st.markdown(f"Productive symbols: {{{', '.join(entry['arc11_productive_symbols'])}}}")
        if entry.get("arc11_reachable_symbols"):
            st.markdown(f"Reachable symbols: {{{', '.join(entry['arc11_reachable_symbols'])}}}")
        if entry.get("arc11_useless_symbols"):
            st.markdown(f"Useless symbols removed: {{{', '.join(entry['arc11_useless_symbols'])}}}")
        if entry.get("arc11_simplified_grammar"):
            st.markdown(f"Simplified grammar: {entry['arc11_simplified_grammar']['production_count']} production(s)")
        if entry.get("arc11_cnf_grammar"):
            cg = entry["arc11_cnf_grammar"]
            st.markdown(f"CNF grammar: {cg['nonterminal_count']} nonterminal(s), {cg['production_count']} production(s)")
        if entry.get("arc11_gnf_evidence"):
            ge = entry["arc11_gnf_evidence"]
            st.markdown(f"GNF evidence: {'supported' if ge['supported'] else 'out of scope'} - {ge['note']}")
        if entry.get("arc11_transformation_history"):
            st.markdown(f"Transformation steps recorded: {len(entry['arc11_transformation_history'])}")
        if entry.get("arc11_language_preservation_tests"):
            st.markdown(f"Language-preservation tests recorded: {len(entry['arc11_language_preservation_tests'])} (bounded evidence, not proof)")
        if entry.get("arc11_cyk_input"):
            st.markdown(f"CYK input tested: `{entry['arc11_cyk_input']}`")
        if entry.get("arc11_cyk_table_summary"):
            cs = entry["arc11_cyk_table_summary"]
            st.markdown(f"CYK result: {'ACCEPTED' if cs['accepted'] else 'REJECTED'} ({cs['cell_count']} cell(s) computed)")
        if entry.get("arc11_witnesses"):
            st.markdown(f"Witnesses recorded: {len(entry['arc11_witnesses'])}")
        if entry.get("arc11_parse_tree"):
            pt = entry["arc11_parse_tree"]
            st.markdown(f"Reconstructed parse tree: yield=`{pt['yield']}`, {pt['node_count']} node(s)")
        if entry.get("arc11_final_conclusion"):
            st.success(f"Final conclusion: {entry['arc11_final_conclusion']}")

    _ARC12_SUMMARY_KEYS = (
        "arc12_structural_hypothesis", "arc12_cfg", "arc12_cfg_derivation", "arc12_parse_tree",
        "arc12_cfg_to_npda_construction", "arc12_npda_execution", "arc12_npda_to_cfg_construction",
        "arc12_equivalence_evidence", "arc12_nondeterminism_analysis", "arc12_determinism_analysis",
        "arc12_final_conclusion",
    )
    if any(entry.get(k) for k in _ARC12_SUMMARY_KEYS):
        st.markdown("**Arc 12 — Same Language, Different Machine Dossier:**")
        if entry.get("arc12_structural_hypothesis"):
            st.markdown(f"Structural hypothesis: {entry['arc12_structural_hypothesis']}")
        if entry.get("arc12_cfg"):
            cfg = entry["arc12_cfg"]
            st.markdown(f"CFG: start={cfg['start_symbol']}, {cfg['production_count']} production(s)")
        if entry.get("arc12_cfg_derivation"):
            cd = entry["arc12_cfg_derivation"]
            st.markdown(f"CFG derivation for `{cd['target']}`: {cd['step_count']} step(s)")
        if entry.get("arc12_parse_tree"):
            pt = entry["arc12_parse_tree"]
            st.markdown(f"Parse tree: yield=`{pt['yield']}`, {pt['node_count']} node(s)")
        if entry.get("arc12_cfg_to_npda_construction"):
            c = entry["arc12_cfg_to_npda_construction"]
            st.markdown(f"CFG-to-NPDA construction: {c['state_count']} state(s), {c['transition_count']} transition(s)")
        if entry.get("arc12_npda_execution"):
            ne = entry["arc12_npda_execution"]
            st.markdown(f"NPDA execution on `{ne['target']}`: {'ACCEPTED' if ne['accepted'] else 'REJECTED'}")
        if entry.get("arc12_npda_to_cfg_construction"):
            st.markdown(f"NPDA-to-CFG construction: {entry['arc12_npda_to_cfg_construction']['production_count']} production(s)")
        if entry.get("arc12_equivalence_evidence"):
            st.markdown(f"Equivalence evidence recorded: {len(entry['arc12_equivalence_evidence'])} test string(s) (bounded evidence, not proof)")
        if entry.get("arc12_nondeterminism_analysis"):
            st.markdown(f"Nondeterminism analysis: {entry['arc12_nondeterminism_analysis']}")
        if entry.get("arc12_determinism_analysis"):
            da = entry["arc12_determinism_analysis"]
            st.markdown(f"Determinism analysis: {'DETERMINISTIC' if da['is_deterministic'] else 'NONDETERMINISTIC'} - {da['description']}")
        if entry.get("arc12_final_conclusion"):
            st.success(f"Final conclusion: {entry['arc12_final_conclusion']}")

    _ARC13_SUMMARY_KEYS = (
        "arc13_memory_pressure", "arc13_candidate_language", "arc13_pda_attempt", "arc13_obligation_analysis",
        "arc13_pumping_length", "arc13_witness", "arc13_decomposition_strategy", "arc13_decomposition_classes",
        "arc13_pumping_attack", "arc13_closure_strategy", "arc13_boundary_classification",
        "arc13_proof_defense", "arc13_final_conclusion",
    )
    if any(entry.get(k) for k in _ARC13_SUMMARY_KEYS):
        st.markdown("**Arc 13 — When a Stack Isn't Enough Dossier:**")
        if entry.get("arc13_candidate_language"):
            st.markdown(f"Candidate language: {entry['arc13_candidate_language']}")
        if entry.get("arc13_memory_pressure"):
            st.markdown(f"Memory pressure observed: {entry['arc13_memory_pressure']}")
        if entry.get("arc13_pda_attempt"):
            st.markdown(f"PDA attempt: {entry['arc13_pda_attempt']}")
        if entry.get("arc13_obligation_analysis"):
            st.markdown(f"Obligation analysis: {entry['arc13_obligation_analysis']}")
        if entry.get("arc13_witness"):
            st.markdown(f"Witness: `{entry['arc13_witness']}`" +
                        (f" (p={entry['arc13_pumping_length']})" if entry.get("arc13_pumping_length") is not None else ""))
        if entry.get("arc13_decomposition_strategy"):
            st.markdown(f"Decomposition strategy: {entry['arc13_decomposition_strategy']}")
        if entry.get("arc13_decomposition_classes"):
            discharged = sum(1 for c in entry["arc13_decomposition_classes"] if c.get("discharged"))
            st.markdown(f"Decomposition classes recorded: {len(entry['arc13_decomposition_classes'])} "
                        f"({discharged} discharged)")
        if entry.get("arc13_pumping_attack"):
            st.markdown(f"Pumping attack: {entry['arc13_pumping_attack']}")
        if entry.get("arc13_closure_strategy"):
            st.markdown(f"Closure strategy: {entry['arc13_closure_strategy']}")
        if entry.get("arc13_boundary_classification"):
            bc = entry["arc13_boundary_classification"]
            st.markdown(f"Boundary classification: `{bc['language']}` → **{bc['classification']}**")
        if entry.get("arc13_proof_defense"):
            st.markdown(f"Proof defense: {entry['arc13_proof_defense']}")
        if entry.get("arc13_final_conclusion"):
            st.success(f"Final conclusion: {entry['arc13_final_conclusion']}")

    _ARC14_SUMMARY_KEYS = (
        "arc14_machine_design", "arc14_tape_model", "arc14_marking_strategy", "arc14_transformation_program",
        "arc14_variant", "arc14_machine_encoding", "arc14_input_encoding", "arc14_simulation_trace",
        "arc14_universal_machine", "arc14_final_conclusion",
    )
    if any(entry.get(k) for k in _ARC14_SUMMARY_KEYS):
        st.markdown("**Arc 14 — Give It a Tape Dossier:**")
        if entry.get("arc14_machine_design"):
            st.markdown(f"Machine design: {entry['arc14_machine_design']}")
        if entry.get("arc14_tape_model"):
            st.markdown(f"Tape model: {entry['arc14_tape_model']}")
        if entry.get("arc14_marking_strategy"):
            st.markdown(f"Marking strategy: {entry['arc14_marking_strategy']}")
        if entry.get("arc14_transformation_program"):
            st.markdown(f"Transformation program: {entry['arc14_transformation_program']}")
        if entry.get("arc14_variant"):
            st.markdown(f"Variant exploration: {entry['arc14_variant']}")
        if entry.get("arc14_machine_encoding"):
            st.markdown(f"Machine encoding: `{entry['arc14_machine_encoding'][:60]}…`")
        if entry.get("arc14_input_encoding"):
            st.markdown(f"Input encoding: {entry['arc14_input_encoding']}")
        if entry.get("arc14_simulation_trace"):
            st.markdown(f"Simulation trace: {entry['arc14_simulation_trace']}")
        if entry.get("arc14_universal_machine"):
            st.markdown(f"Universal machine: {entry['arc14_universal_machine']}")
        if entry.get("arc14_final_conclusion"):
            st.success(f"Final conclusion: {entry['arc14_final_conclusion']}")

    _ARC15_SUMMARY_KEYS = (
        "arc15_decision_status", "arc15_recognizability_status", "arc15_diagonal_argument",
        "arc15_reduction_source", "arc15_reduction_target", "arc15_reduction_equivalence",
        "arc15_pcp_instance", "arc15_pcp_match", "arc15_rice_property",
        "arc15_boundary_classification", "arc15_proof_strategy", "arc15_final_conclusion",
    )
    _inv15 = _copy_investigation(entry.get("arc15_investigation"))
    _inv15_has = any(_inv15[k] for k in ARC15_DICT_SECTIONS + ARC15_LIST_SECTIONS)
    if any(entry.get(k) for k in _ARC15_SUMMARY_KEYS) or _inv15_has:
        st.markdown("**Arc 15 — Can Any Program Answer This? Dossier:**")
        if entry.get("arc15_decision_status"):
            st.markdown(f"Decision status: {entry['arc15_decision_status']}")
        if entry.get("arc15_recognizability_status"):
            st.markdown(f"Recognizability status: {entry['arc15_recognizability_status']}")
        if entry.get("arc15_diagonal_argument"):
            st.markdown(f"Diagonal argument: {entry['arc15_diagonal_argument']}")
        if entry.get("arc15_reduction_source") or entry.get("arc15_reduction_target"):
            st.markdown(f"Reduction: {entry.get('arc15_reduction_source')} ≤m {entry.get('arc15_reduction_target')} "
                        f"— {entry.get('arc15_reduction_equivalence') or 'in progress'}")
        if entry.get("arc15_pcp_instance"):
            st.markdown(f"PCP instance: {entry['arc15_pcp_instance']}")
        if entry.get("arc15_pcp_match"):
            st.markdown(f"PCP match: {entry['arc15_pcp_match']}")
        if entry.get("arc15_rice_property"):
            st.markdown(f"Rice property analysis: {entry['arc15_rice_property']}")
        if entry.get("arc15_boundary_classification"):
            st.markdown(f"Boundary classification: {entry['arc15_boundary_classification']}")
        if entry.get("arc15_proof_strategy"):
            st.markdown(f"Proof strategy chosen: {entry['arc15_proof_strategy']}")
        if entry.get("arc15_final_conclusion"):
            st.success(f"Final conclusion: {entry['arc15_final_conclusion']}")
        _render_arc15_investigation(_inv15)

    _ARC16_SUMMARY_KEYS = (
        "arc16_case_id", "arc16_problem_statement", "arc16_hypothesis", "arc16_selected_model",
        "arc16_evidence", "arc16_counterexample", "arc16_construction", "arc16_proof_method",
        "arc16_final_classification", "arc16_final_defense",
    )
    if any(entry.get(k) for k in _ARC16_SUMMARY_KEYS):
        st.markdown("**Arc 16 — The Case You Haven't Seen Dossier:**")
        if entry.get("arc16_case_id"):
            st.markdown(f"Case: {entry['arc16_case_id']} — {entry.get('arc16_problem_statement') or ''}")
        if entry.get("arc16_hypothesis"):
            st.markdown(f"Hypothesis history: {entry['arc16_hypothesis']}")
        if entry.get("arc16_selected_model"):
            st.markdown(f"Selected model: {entry['arc16_selected_model']}")
        if entry.get("arc16_evidence"):
            st.markdown(f"Evidence: {entry['arc16_evidence']}")
        if entry.get("arc16_counterexample"):
            st.markdown(f"Counterexample: {entry['arc16_counterexample']}")
        if entry.get("arc16_construction"):
            st.markdown(f"Construction: {entry['arc16_construction']}")
        if entry.get("arc16_proof_method"):
            st.markdown(f"Proof method: {entry['arc16_proof_method']}")
        if entry.get("arc16_final_classification"):
            st.markdown(f"Final classification: {entry['arc16_final_classification']}")
        if entry.get("arc16_final_defense"):
            st.success(f"Final defense: {entry['arc16_final_defense']}")

    st.caption(f"Last touched: {entry['arc_last_touched']}")


def all_case_ids() -> list[str]:
    return list(_store().keys())


def render(config: dict[str, Any] | None = None) -> None:
    """Visualization-registry entry point: a read-only Case File summary
    for the mission's current case. No notion of "complete" - it is a
    display, not a gated interaction, so it is never registered in
    visualization_registry's _COMPLETION_CHECKS."""
    config = config or {}
    render_summary(config["case_id"])
