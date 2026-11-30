"""Compiler Construction's two durable, learner-owned artifacts: the
Compiler Forge Project and the Compiler Incident Log (Part 27-28).

PERSISTENCE: mirrors Theory of Computation's case_file.py precedent
exactly - live state is plain st.session_state (course-scoped keys), and
every mutation durably saves through core.persistence's generic
save_course_artifact()/load_course_artifact() primitive, hydrated once
per session. This is NOT a new persistence subsystem (Part 27's explicit
instruction) - it is the same generic pair Theory of Computation's Case
File already proved out, applied to a single project record instead of a
per-case dict (Course 5 has one Forge Project per learner, not many
independent investigations).

Only durable, learner-owned data lives here (language/version, the
architecture map the learner actually built, discovered-concept
checkpoints, and recorded compiler decisions/incidents) - never volatile
widget state (Part 27's explicit instruction), which stays in each
component's own session-state dict instead.
"""

from __future__ import annotations

import json
from typing import Any

import streamlit as st

_PROJECT_STORE_KEY = "cc_forge_project"
_PROJECT_ARTIFACT_KEY = "forge_project"
_PROJECT_HYDRATED_KEY = "_cc_forge_project_hydrated"
_PROJECT_SNAPSHOT_KEY = "_cc_forge_project_snapshot"

_LOG_STORE_KEY = "cc_incident_log"
_LOG_ARTIFACT_KEY = "incident_log"
_LOG_HYDRATED_KEY = "_cc_incident_log_hydrated"
_LOG_SNAPSHOT_KEY = "_cc_incident_log_snapshot"


# --- generic hydrate-once / save-on-change plumbing, one instance per artifact ---


def _hydrate(store_key: str, hydrated_key: str, artifact_key: str) -> None:
    if st.session_state.get(hydrated_key, False):
        return
    st.session_state[hydrated_key] = True
    try:
        from core.course_context import get_active_course_id
        from core import persistence as p
        course_id = get_active_course_id()
        backend, _ = p.get_session_backend()
        restored = p.load_course_artifact(backend, course_id, artifact_key)
        if restored is not None:
            st.session_state[store_key] = restored
    except Exception:
        pass


def _save(store_key: str, snapshot_key: str, artifact_key: str) -> None:
    try:
        from core.course_context import get_active_course_id
        from core import persistence as p
        course_id = get_active_course_id()
        data = st.session_state.get(store_key, {})
        snapshot = json.dumps(data, sort_keys=True)
        if snapshot == st.session_state.get(snapshot_key):
            return
        st.session_state[snapshot_key] = snapshot
        backend, is_durable = p.get_session_backend()
        if is_durable:
            p.save_course_artifact(backend, course_id, artifact_key, data)
    except Exception:
        pass


# --- Compiler Forge Project -------------------------------------------------


def _default_project() -> dict[str, Any]:
    return {
        "language": {"name": "ForgeLang", "version": "FL-0", "case_sensitivity": None},
        "architecture": {"pipeline": [], "front_end": [], "middle_end": [], "back_end": []},
        "learning": {"discovered_concepts": [], "checkpoints": []},
        "project": {"compiler_decisions": []},
        "arc_status": "Arc 0 in progress",
        # Arc 1 fields (added this arc; a pre-Arc-1 restored artifact is
        # backfilled with these defaults below, mirroring case_file.py's
        # per-arc backfill precedent - Arc 0 data is never touched).
        "language_contract": {
            "keywords": [], "identifier_rule": None, "literal_rules": [],
            "operators": [], "delimiters": [], "comment_rule": None,
            "whitespace_rule": None, "status": "not started",
        },
        "examples": {"valid": [], "invalid": [], "boundary": []},
        "design_decisions": [],
        "specification_tests": [],
        # Arc 2 fields (added this arc; a pre-Arc-2 restored artifact is
        # backfilled with these defaults below - Arc 0/Arc 1 data is
        # never touched). Canonical, learner-facing data only - derived
        # structures (NFAs, DFAs) are never persisted here; they are
        # cheaply rebuilt from these canonical rule definitions on every
        # load (Part 28's explicit instruction).
        "lexical_spec": {
            "token_rules": [],       # [{name, category, pattern, action, priority}, ...]
            "arbitration_policy": None,
            "error_policy": None,
            "source_tracking": None,
            "test_suite": [],        # [{id, source, expected_categories, note}, ...]
            "status": "not started",
        },
        # Arc 3 fields (added this arc; a pre-Arc-3 restored artifact is
        # backfilled with these defaults below - Arc 0/1/2 data is never
        # touched). Only the LEARNER-FACING EBNF form is canonical here;
        # the normalized BNF (with statement_list/expression_tail/term_tail
        # helper nonterminals), derivation traces, and tree layouts are all
        # cheaply rebuilt on demand from cc_arc3_grammar_model - never
        # persisted (Part 8's canonical-vs-derived split).
        "syntax_contract": {
            "version": None,
            "terminals": [], "nonterminals": [],
            "start_symbol": None,
            "productions": [],          # learner-facing EBNF, [{lhs, alternatives: [str, ...]}, ...]
            "precedence": None, "associativity": None,
            "valid_examples": [], "invalid_examples": [], "ambiguity_cases": [],
            "grammar_tests": [],        # [{id, source, expected, actual, correct}, ...]
            "parse_tree_fixtures": [],  # [{id, source, description}, ...]
            "ast_schema": [],           # node type names
            "ast_mappings": [],         # [{id, source, ast_shape_repr}, ...]
            "status": "not started",
        },
        # Arc 4 fields (added this arc; a pre-Arc-4 restored artifact is
        # backfilled with these defaults below - Arc 0/1/2/3 data is never
        # touched). Only CANONICAL DECISIONS are persisted here: which
        # strategy was chosen, which grammar transformations were applied
        # (and to which nonterminal), any conflicts the learner diagnosed,
        # and their own decision-prediction test results. The derived
        # computations - nullable sets, FIRST, FOLLOW, prediction sets, and
        # the predictive table itself - are NEVER stored: they are cheaply
        # recomputed on every load from cc_arc4_grammar_model's
        # PARSER_READY_GRAMMAR (== Arc 3's own FORGELANG_GRAMMAR) with
        # `transformations_applied` replayed on top, so a fresh session
        # reconstructs an identical prediction model from canonical data
        # alone (Part 37's explicit requirement).
        "prediction_spec": {
            "strategy": None,                 # e.g. "LL(1) predictive parsing (one-token lookahead)"
            "normalized_grammar_reference": None,  # label only, e.g. "Arc 3 syntax_contract (frozen)"
            "transformations_applied": [],    # [{id, kind: "left_factor"|"left_recursion_elimination", nonterminal, note}]
            "parser_ready_grammar_status": None,   # e.g. "identical to Arc 3 grammar - already LL(1)"
            "conflicts_diagnosed": [],        # [{id, nonterminal, lookahead, productions: [str,...], resolution}]
            "decision_tests": [],             # [{id, nonterminal, lookahead, expected_status, actual_status, correct}]
            "status": "not started",
        },
        # Arc 5 fields (added this arc; a pre-Arc-5 restored artifact is
        # backfilled with these defaults below - Arc 0/1/2/3/4 data is
        # never touched). Only DURABLE, CANONICAL decisions are persisted
        # here: which parser mode was verified, which example programs were
        # actually run to acceptance, a COMPACT summary of each run (never
        # the full step-by-step trace), and contract/status fields. Never
        # persisted: the current stack, current browser/replay step, or any
        # other transient stepper state - a fresh session re-derives all of
        # that by re-running the real engine on the same canonical
        # verified_examples, from Arc 4's own PARSER_READY_GRAMMAR/TABLE
        # (never a second, independently-stored table).
        "parser_spec": {
            "parser_version": "1.0",
            "parser_mode": None,                 # e.g. "table-driven LL(1)"
            "grammar_source": "Arc 4 parser-ready grammar (== Arc 3 syntax_contract)",
            "start_symbol": None,
            "eof_symbol": None,
            "parser_ready_status": None,          # e.g. "verified via capstone transfer run"
            "verified_examples": [],              # [{id, source, accepted}]
            "last_verified_program": None,
            "last_run_summary": None,             # compact dict: token_count/total_steps/expand/match/epsilon/status
            "parser_contract_status": "not started",
        },
        # Arc 6 fields (added this arc; a pre-Arc-6 restored artifact is
        # backfilled with these defaults below - Arc 0/1/2/3/4/5 data is
        # never touched). Only DURABLE, CANONICAL diagnostic/recovery
        # POLICY and a compact verified-incident summary are persisted -
        # never a transient failure cursor, current recovery-trace
        # selection, current token-runway selection, or the full recovery
        # trace itself (Part 84's explicit exclusions). A fresh session
        # re-derives everything by re-running the real diagnostic/recovery
        # engines on the same canonical verified_incidents' source text.
        "diagnostic_spec": {
            "diagnostic_version": "1.0",
            "recovery_mode": None,                 # e.g. "panic-mode with FOLLOW-derived synchronization"
            "synchronization_policy": None,        # label only, e.g. "FOLLOW(A) union EOF"
            "phrase_repair_policy": None,           # label only, e.g. "insert/delete/replace, real-parser validated"
            "diagnostic_grammar_version": None,     # label only, e.g. "4 rules: missing_rparen, extra_rparen, missing_semicolon_eof, overreaching_lparen"
            "verified_incidents": [],               # [{id, source, strategy, final_status, native_accepted}]
            "last_incident_summary": None,          # compact dict: incident_count/discarded_count/virtual_count/final_status
            "diagnostic_contract_status": "not started",
        },
        # Arc 7 fields (added this arc; a pre-Arc-7 restored artifact is
        # backfilled with these defaults below - Arc 0-6 data is never
        # touched). Only DURABLE, CANONICAL semantic-contract labels and
        # COMPACT verified summaries are persisted - never a transient
        # selection (selected symbol/scope/diagnostic), a semantic trace, or
        # the SemanticProgram itself: a fresh session re-derives all of that
        # by re-running the real analyzer on the stored source text. The
        # materialized V1 language view is likewise derived on demand from
        # the frozen V0 contract + the V1 delta - never stored.
        "semantic_contract": {
            "semantic_version": "1.0",
            "language_version": None,            # e.g. "FL-1" once the V1 extension is adopted
            "extends": None,                     # e.g. "FL-0"
            "type_rules": None,                  # label only
            "scope_rules": None,
            "name_visibility_rules": None,
            "diagnostic_rules": None,
            "status": "not started",             # -> "semantic_ready"
            "verified_examples": [],             # [{id, source, semantic_status, diagnostic_count}]
            "last_semantic_audit": None,         # compact dict
            "last_review": None,                 # compact dict (see record_semantic_review)
        },
        # Arc 8 fields (added this arc; a pre-Arc-8 restored artifact is backfilled with these
        # defaults - Arc 0-7 data is never touched). Only DURABLE, COMPACT facts about the
        # information-flow machinery are persisted: the attribute catalog, the fingerprint of a
        # VERIFIED canonical rule set, the supported S/L profile, verified program sources with
        # compact summaries, and a compact last-run summary. Never persisted: a dependency graph,
        # an evaluation trace, a queue, a selection, or any unsaved Sandbox draft - a fresh session
        # re-derives all of that by re-running the real engine on the stored source.
        "attribute_flow_contract": {
            "version": "1.0",
            "language_version": None,          # e.g. "FL-1" (Arc 8 consumes Arc 7's language; it defines none)
            "attribute_catalog": [],           # [[name, direction], ...]
            "rule_sets": [],                   # [{fingerprint, rule_count, profile}]
            "supported_profile": None,         # label only, e.g. "L-attributed (not S-attributed)"
            "evaluation_strategy": None,       # label only
            "verified_blueprints": [],         # [{id, source, summary}]
            "last_verified_program": None,     # compact dict
            "last_flow_summary": None,         # compact dict
            "status": "not started",           # -> "information_flow_ready"
        },
        # Arc 9 fields (added this arc; a pre-Arc-9 restored artifact is backfilled with these defaults - Arc 0-8 data is never
        # touched). COMPACT and durable only: the IR version / instruction vocabulary, the policies the lowering engine follows,
        # the principles the learner confirmed, verified example SOURCES with compact summaries, and the capstone evidence
        # summary. Never persisted: IR text, a trace, a CFG, a draft, a selection - a fresh session re-derives all of that by
        # re-running the real engine on the stored source.
        "ir_contract": {
            "version": "1.0",
            "ir_version": None,                # e.g. "ForgeIR V1"
            "instruction_set": [],             # instruction kind names
            "lowering_policy": None,           # label only
            "temporary_policy": None,
            "label_policy": None,
            "symbol_operand_policy": None,
            "control_flow_policy": None,
            "cfg_conventions": None,
            "principles": [],                  # [{id, text}] idempotent by id
            "verified_examples": [],           # [{id, source, summary}] idempotent by id
            "last_verified_program": None,     # compact dict
            "capstone_evidence": None,         # compact dict
            "status": "not started",           # -> "ir_ready"
        },
        # Arc 10 fields (added this arc; a pre-Arc-10 restored artifact is backfilled with these defaults - Arc 0-9 data is never touched). COMPACT and
        # durable only: the runtime model version, region / frame / location / lifetime / shadowing policies (labels), the frame model, VERIFIED storage maps
        # (the source and a compact summary, never a trace) and the capstone dossier summary. Never persisted: traces, drafts, widget state - a fresh session
        # re-derives everything by re-running the real engine on the stored source.
        "runtime_storage_contract": {
            "version": "1.0",
            "runtime_model_version": None,       # e.g. "ForgeRuntime V1 (program frame F0)"
            "storage_regions": [],               # region names the learner confirmed
            "canonical_frame_policy": None,      # label only
            "symbol_location_policy": None,
            "temporary_location_policy": None,
            "scope_lifetime_policy": None,
            "shadowing_policy": None,
            "frame_model": None,                 # compact dict
            "verified_storage_maps": [],         # [{id, source, summary}] idempotent by id
            "principles": [],                    # [{id, text}] idempotent by id
            "capstone_dossier": None,            # compact dict
            "status": "not started",             # -> "runtime_storage_ready"
        },
        # Arc 11 fields (added this arc; a pre-Arc-11 restored artifact is backfilled with these defaults - Arc 0-10 data is never touched). COMPACT and durable only:
        # the machine / semantics versions, the execution policy label, the fingerprints of the program, IR and storage map a verification covered, the last verified
        # execution's status / output / trace SUMMARY, VERIFIED executions (source + compact summary, never a trace) and the capstone dossier summary. Never persisted:
        # traces, machine states, session action logs, drafts, widget state - a fresh session re-derives everything by re-running the real machine on the stored source.
        "execution_contract": {
            "version": "1.0",
            "model_version": None,                  # e.g. "ForgeMachine V1"
            "execution_semantics_version": None,
            "machine_policy": None,                 # label only, e.g. "max_steps 1000"
            "verified_program_fingerprint": None,
            "verified_ir_fingerprint": None,
            "storage_map_fingerprint": None,
            "last_verified_execution": None,        # compact dict (id, status, steps)
            "last_execution_output": [],
            "last_execution_status": None,
            "last_execution_trace_summary": None,   # compact dict (steps, path fingerprint, branches) - never the trace
            "verified_executions": [],              # [{id, source, summary}] idempotent by id
            "principles": [],                       # [{id, text}] idempotent by id
            "capstone_dossier": None,               # compact dict
            "status": "not started",                # -> "execution_ready"
        },
        # Arc 12 fields (added this arc; a pre-Arc-12 restored artifact is backfilled with these defaults - Arc 0-11 data is never touched). COMPACT and durable only: the optimizer /
        # model versions, the fingerprints a verification covered (source, baseline IR, candidate IR, baseline execution), the rules applied and the candidates rejected, the abstract costs,
        # the behavior / equivalence results, VERIFIED optimizations (source + the candidate's instruction text + a compact record, never a trace or an execution state) and the capstone
        # dossier. Never persisted: traces, machine states, workbench action lists, drafts, widget state - a fresh session re-derives everything by re-running the real pipeline.
        "optimization_contract": {
            "version": "1.0",
            "model_version": None,                  # e.g. "ForgeOptimizer model 1.0"
            "optimizer_version": None,              # e.g. "ForgeOptimizer V1"
            "verified_source_fingerprint": None,
            "verified_ir_fingerprint": None,        # the BASELINE IR fingerprint
            "baseline_execution_fingerprint": None,
            "candidate_fingerprint": None,          # the CANDIDATE IR fingerprint
            "applied_rules": [],                    # rule ids, idempotent
            "rejected_candidates": [],              # [{id, rule, verdict}] idempotent by id
            "baseline_cost": None,                  # compact dict {static, dynamic}
            "candidate_cost": None,
            "behavior_result": None,                # EQUIVALENT | DIFFERENT
            "equivalence_result": None,             # the verdict text of the last verification
            "last_verified_optimization": None,     # compact dict (id, verdict)
            "verified_optimizations": [],           # [{id, source, candidate:{lines, scopes}, record, summary}] idempotent by id
            "principles": [],                       # [{id, text}] idempotent by id
            "capstone_dossier": None,               # compact dict
            "optimization_ready": False,            # set ONLY by the filed capstone review, and only meaningful while the verification is CURRENT
            "status": "not started",                # -> "optimization_ready"
        },
        # Arc 13 fields (added this arc; a pre-Arc-13 restored artifact is backfilled with these defaults - Arc 0-12 data is never touched). COMPACT and durable only: the analysis / model versions,
        # the fingerprints a verification covered (program, control-flow graph, analysis), the analysis kinds the learner verified, the latest compact reaching-definitions and liveness records, a
        # convergence summary, VERIFIED analyses (the program's source or IR lines + a compact record - never a worklist, a step history or a widget state) and the capstone dossier. Never persisted:
        # solver sessions, drafts, hypothetical edits, selected facts - a fresh session re-derives everything by re-running the real analysis.
        "program_analysis_contract": {
            "version": "1.0",
            "model_version": None,                  # e.g. "ForgeAnalysis model 1.0"
            "analysis_version": None,               # e.g. "ForgeAnalysis V1"
            "verified_program_fingerprint": None,
            "verified_cfg_fingerprint": None,
            "analysis_kinds": [],                   # e.g. ["REACHING_DEFINITIONS", "LIVENESS"], idempotent
            "latest_reaching_definitions": None,    # compact record dict (see cc_arc13_analysis.record_of)
            "latest_liveness": None,
            "convergence_summary": None,            # compact dict {kind, status, steps}
            "analysis_fingerprint": None,
            "last_verified_analysis": None,         # compact dict (id, kind, decision)
            "verified_analyses": [],                # [{id, source, lines, record, summary}] idempotent by id
            "principles": [],                       # [{id, text}] idempotent by id
            "capstone_dossier": None,               # compact dict
            "analysis_ready": False,                # set ONLY by the filed capstone review, and only meaningful while the verification is CURRENT
            "status": "not started",                # -> "analysis_ready"
        },
        # Arc 14 fields (added this arc; a pre-Arc-14 restored artifact is backfilled with these defaults - Arc 0-13 data is never touched). COMPACT and durable only: the target / ISA / backend / allocator
        # versions, the backend policy the learner chose (allocation, branch shape, register count), the fingerprints a translation covered (IR, storage map, target listing), VERIFIED translations (the program's
        # source or IR text + a compact record - never a trace, a machine state or a draft listing), the six rescue cases' compact status records and the capstone dossier. Never persisted: machine sessions,
        # hand-assembled drafts, selected instructions, widget state - a fresh session re-derives everything by re-running the real backend.
        "backend_contract": {
            "version": "1.0",
            "target_version": None,                 # e.g. "ForgeCPU-1"
            "isa_version": None,
            "backend_version": None,                # the code generator
            "allocator_version": None,
            "policy": None,                         # compact dict {allocation, branch_shape, num_registers}
            "verified_ir_fingerprint": None,
            "verified_storage_fingerprint": None,
            "verified_target_fingerprint": None,
            "last_verified_translation": None,      # compact dict (id, status)
            "verified_translations": [],            # [{id, source, lines, policy, summary}] idempotent by id
            "principles": [],                       # [{id, text}] idempotent by id
            "rescue_cases": {},                     # {case id: {status, boundary, repair, verification_fp, regression}}
            "capstone_dossier": None,               # compact dict
            "backend_ready": False,                 # set ONLY by the filed capstone, and only meaningful while the verification is CURRENT
            "status": "not started",                # -> "backend_ready"
        },
        # The compiler release manifest: the fingerprints of every artifact in the chain of one release candidate, the fifteen criteria and the incident trail. Compact and durable; recomputed, never trusted.
        "compiler_release_manifest": {
            "version": "1.0",
            "program": None,                        # compact dict {source, lines}
            "fingerprints": {},                     # {source, ir, optimized_ir, analysis, storage, backend, target}
            "criteria": [],                         # [{n, name, ok}]
            "incident_trail": [],                   # [{case, title, boundary, repair, regression}] idempotent by case
            "reproducible": None,
            "release_candidate": False,             # set ONLY by the filed release review, and only meaningful while the fingerprints are CURRENT
            "status": "not started",                # -> "release_candidate"
        },
    }


def ensure_project() -> dict[str, Any]:
    """Return the learner's Compiler Forge Project, creating it (with
    defaults) on first touch. Never resets an existing project - re-
    entering later in the same arc, a later arc, or a later browser
    session, continues the same record."""
    _hydrate(_PROJECT_STORE_KEY, _PROJECT_HYDRATED_KEY, _PROJECT_ARTIFACT_KEY)
    if _PROJECT_STORE_KEY not in st.session_state:
        st.session_state[_PROJECT_STORE_KEY] = _default_project()
    else:
        # Backfill: tolerate a partially-shaped restored artifact (e.g. an
        # Arc-0-only save missing every Arc 1 key) without ever touching
        # keys/nested-keys that already exist.
        project = st.session_state[_PROJECT_STORE_KEY]
        defaults = _default_project()
        for key, default in defaults.items():
            if key not in project:
                project[key] = default
            elif isinstance(default, dict) and isinstance(project[key], dict):
                for nested_key, nested_default in default.items():
                    project[key].setdefault(nested_key, nested_default)
    return st.session_state[_PROJECT_STORE_KEY]


def set_conceptual_map(pipeline_ids: list[str]) -> None:
    project = ensure_project()
    project["architecture"]["pipeline"] = list(pipeline_ids)
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_architecture_grouping(front: list[str], middle: list[str], back: list[str]) -> None:
    project = ensure_project()
    project["architecture"]["front_end"] = list(front)
    project["architecture"]["middle_end"] = list(middle)
    project["architecture"]["back_end"] = list(back)
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def record_checkpoint(checkpoint_id: str, note: str) -> None:
    """Append-only, mirroring case_file.py's history-field convention: a
    checkpoint records a moment of demonstrated understanding and is
    never overwritten by a later one."""
    project = ensure_project()
    existing_ids = {c["id"] for c in project["learning"]["checkpoints"]}
    if checkpoint_id not in existing_ids:
        project["learning"]["checkpoints"].append({"id": checkpoint_id, "note": note})
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def record_discovered_concept(concept_id: str) -> None:
    project = ensure_project()
    if concept_id not in project["learning"]["discovered_concepts"]:
        project["learning"]["discovered_concepts"].append(concept_id)
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def record_compiler_decision(decision_id: str, summary: str) -> None:
    project = ensure_project()
    existing_ids = {d["id"] for d in project["project"]["compiler_decisions"]}
    if decision_id not in existing_ids:
        project["project"]["compiler_decisions"].append({"id": decision_id, "summary": summary})
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_arc_status(status: str) -> None:
    project = ensure_project()
    project["arc_status"] = status
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


# --- Arc 1: language contract, examples, design decisions, spec tests -------


def set_case_sensitivity(is_case_sensitive: bool) -> None:
    project = ensure_project()
    project["language"]["case_sensitivity"] = is_case_sensitive
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def update_language_contract(**fields: Any) -> None:
    """Merge `fields` into the language_contract dict (e.g.
    keywords=[...], identifier_rule="...") - never replaces the whole
    dict, so partial updates from different stages accumulate safely."""
    project = ensure_project()
    project["language_contract"].update(fields)
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def add_example(kind: str, text: str, note: str = "") -> None:
    """kind is one of 'valid'/'invalid'/'boundary'. Idempotent by text
    within its kind, mirroring the checkpoint/decision idempotency
    pattern already established for Arc 0's setters."""
    project = ensure_project()
    bucket = project["examples"].setdefault(kind, [])
    if not any(e["text"] == text for e in bucket):
        bucket.append({"text": text, "note": note})
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def record_design_decision(decision_id: str, summary: str) -> None:
    project = ensure_project()
    if not any(d["id"] == decision_id for d in project["design_decisions"]):
        project["design_decisions"].append({"id": decision_id, "summary": summary})
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def add_specification_test(test_id: str, fragment: str, expected: str, actual: str, passed: bool) -> None:
    project = ensure_project()
    existing_ids = {t["id"] for t in project["specification_tests"]}
    if test_id not in existing_ids:
        project["specification_tests"].append({
            "id": test_id, "fragment": fragment, "expected": expected, "actual": actual, "passed": passed,
        })
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def freeze_language_contract() -> None:
    project = ensure_project()
    project["language_contract"]["status"] = "frozen-for-lexical-analysis"
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def is_language_contract_frozen() -> bool:
    return ensure_project()["language_contract"]["status"] == "frozen-for-lexical-analysis"


# --- Arc 2: lexical specification --------------------------------------------


def set_token_rules(rules: list[dict[str, Any]]) -> None:
    """Persist the canonical rule definitions (name/category/pattern/
    action/priority) - the derived NFA/DFA objects are never stored,
    only cheaply rebuilt from this on load."""
    project = ensure_project()
    project["lexical_spec"]["token_rules"] = rules
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_arbitration_policy(policy: str) -> None:
    project = ensure_project()
    project["lexical_spec"]["arbitration_policy"] = policy
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_error_policy(policy: str) -> None:
    project = ensure_project()
    project["lexical_spec"]["error_policy"] = policy
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_source_tracking_policy(policy: str) -> None:
    project = ensure_project()
    project["lexical_spec"]["source_tracking"] = policy
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def add_lexer_test(test_id: str, source: str, expected_categories: list[str], note: str = "") -> None:
    project = ensure_project()
    suite = project["lexical_spec"]["test_suite"]
    if not any(t["id"] == test_id for t in suite):
        suite.append({"id": test_id, "source": source, "expected_categories": expected_categories, "note": note})
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_lexical_spec_status(status: str) -> None:
    project = ensure_project()
    project["lexical_spec"]["status"] = status
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


# --- Arc 3: syntax contract ---------------------------------------------------


def set_syntax_grammar(version: str, terminals: list[str], nonterminals: list[str],
                        start_symbol: str, productions: list[dict[str, Any]]) -> None:
    """Persist the canonical learner-facing EBNF only - the normalized BNF
    is always rebuilt from cc_arc3_grammar_model, never stored here."""
    project = ensure_project()
    sc = project["syntax_contract"]
    sc["version"] = version
    sc["terminals"] = list(terminals)
    sc["nonterminals"] = list(nonterminals)
    sc["start_symbol"] = start_symbol
    sc["productions"] = productions
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_precedence_policy(policy: str) -> None:
    project = ensure_project()
    project["syntax_contract"]["precedence"] = policy
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_associativity_policy(policy: str) -> None:
    project = ensure_project()
    project["syntax_contract"]["associativity"] = policy
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def add_syntax_example(kind: str, text: str) -> None:
    """kind is one of 'valid_examples'/'invalid_examples'/'ambiguity_cases'."""
    project = ensure_project()
    bucket = project["syntax_contract"].setdefault(kind, [])
    if text not in bucket:
        bucket.append(text)
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def add_grammar_test(test_id: str, source: str, expected: str, actual: str, correct: bool) -> None:
    project = ensure_project()
    suite = project["syntax_contract"]["grammar_tests"]
    if not any(t["id"] == test_id for t in suite):
        suite.append({"id": test_id, "source": source, "expected": expected, "actual": actual, "correct": correct})
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def add_parse_tree_fixture(fixture_id: str, source: str, description: str) -> None:
    project = ensure_project()
    fixtures = project["syntax_contract"]["parse_tree_fixtures"]
    if not any(f["id"] == fixture_id for f in fixtures):
        fixtures.append({"id": fixture_id, "source": source, "description": description})
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_ast_schema(node_types: list[str]) -> None:
    project = ensure_project()
    project["syntax_contract"]["ast_schema"] = list(node_types)
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def add_ast_mapping(mapping_id: str, source: str, ast_shape_repr: str) -> None:
    project = ensure_project()
    mappings = project["syntax_contract"]["ast_mappings"]
    if not any(m["id"] == mapping_id for m in mappings):
        mappings.append({"id": mapping_id, "source": source, "ast_shape_repr": ast_shape_repr})
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_syntax_contract_status(status: str) -> None:
    project = ensure_project()
    project["syntax_contract"]["status"] = status
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def is_syntax_contract_frozen() -> bool:
    return ensure_project()["syntax_contract"]["status"] == "frozen_for_parser_development"


# --- Arc 4: parser prediction specification -----------------------------------


def set_prediction_strategy(strategy: str) -> None:
    project = ensure_project()
    project["prediction_spec"]["strategy"] = strategy
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_normalized_grammar_reference(reference: str) -> None:
    project = ensure_project()
    project["prediction_spec"]["normalized_grammar_reference"] = reference
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def add_transformation(transformation_id: str, kind: str, nonterminal: str, note: str = "") -> None:
    """kind is one of 'left_factor'/'left_recursion_elimination'. Idempotent
    by id, matching every other Arc's append-only decision log."""
    project = ensure_project()
    applied = project["prediction_spec"]["transformations_applied"]
    if not any(t["id"] == transformation_id for t in applied):
        applied.append({"id": transformation_id, "kind": kind, "nonterminal": nonterminal, "note": note})
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_parser_ready_grammar_status(status: str) -> None:
    project = ensure_project()
    project["prediction_spec"]["parser_ready_grammar_status"] = status
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def add_conflict_diagnosis(conflict_id: str, nonterminal: str, lookahead: str,
                            productions: list[str], resolution: str) -> None:
    project = ensure_project()
    diagnosed = project["prediction_spec"]["conflicts_diagnosed"]
    if not any(c["id"] == conflict_id for c in diagnosed):
        diagnosed.append({
            "id": conflict_id, "nonterminal": nonterminal, "lookahead": lookahead,
            "productions": productions, "resolution": resolution,
        })
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def add_decision_test(test_id: str, nonterminal: str, lookahead: str,
                       expected_status: str, actual_status: str, correct: bool) -> None:
    project = ensure_project()
    tests = project["prediction_spec"]["decision_tests"]
    if not any(t["id"] == test_id for t in tests):
        tests.append({
            "id": test_id, "nonterminal": nonterminal, "lookahead": lookahead,
            "expected_status": expected_status, "actual_status": actual_status, "correct": correct,
        })
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_prediction_spec_status(status: str) -> None:
    project = ensure_project()
    project["prediction_spec"]["status"] = status
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def is_prediction_spec_frozen() -> bool:
    return ensure_project()["prediction_spec"]["status"] == "frozen_for_parser_execution"


# --- Arc 5: parser execution specification -------------------------------------


def set_parser_mode(mode: str) -> None:
    project = ensure_project()
    project["parser_spec"]["parser_mode"] = mode
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_parser_symbols(start_symbol: str, eof_symbol: str) -> None:
    project = ensure_project()
    project["parser_spec"]["start_symbol"] = start_symbol
    project["parser_spec"]["eof_symbol"] = eof_symbol
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def add_verified_example(example_id: str, source: str, accepted: bool) -> None:
    """Idempotent by id, matching every other Arc's append-only decision
    log. Only the source text and accepted/rejected outcome are persisted -
    never the full trace (Part 28's explicit exclusion of volatile stepper
    state)."""
    project = ensure_project()
    examples = project["parser_spec"]["verified_examples"]
    if not any(e["id"] == example_id for e in examples):
        examples.append({"id": example_id, "source": source, "accepted": accepted})
    project["parser_spec"]["last_verified_program"] = source
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_last_run_summary(summary: dict[str, Any]) -> None:
    """`summary` must be a COMPACT dict (token/step/action counts and
    status) - never the full step-by-step trace, which is always cheaply
    re-derivable by re-running the real engine on `last_verified_program`."""
    project = ensure_project()
    project["parser_spec"]["last_run_summary"] = dict(summary)
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_parser_ready_status(status: str) -> None:
    project = ensure_project()
    project["parser_spec"]["parser_ready_status"] = status
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_parser_contract_status(status: str) -> None:
    project = ensure_project()
    project["parser_spec"]["parser_contract_status"] = status
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def is_parser_contract_frozen() -> bool:
    return ensure_project()["parser_spec"]["parser_contract_status"] == "frozen_for_arc6"


# --- Arc 6: diagnostic/recovery specification -----------------------------------


def set_recovery_mode(mode: str) -> None:
    project = ensure_project()
    project["diagnostic_spec"]["recovery_mode"] = mode
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_synchronization_policy(policy: str) -> None:
    project = ensure_project()
    project["diagnostic_spec"]["synchronization_policy"] = policy
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_phrase_repair_policy(policy: str) -> None:
    project = ensure_project()
    project["diagnostic_spec"]["phrase_repair_policy"] = policy
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_diagnostic_grammar_version(version: str) -> None:
    project = ensure_project()
    project["diagnostic_spec"]["diagnostic_grammar_version"] = version
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def add_verified_incident(incident_id: str, source: str, strategy: str, final_status: str,
                          native_accepted: bool, log_incident_id: str | None = None) -> None:
    """A compact VERIFICATION LEDGER entry (which source was run under which
    strategy, with what final status) - NOT a second incident history. The
    canonical, learner-owned incident narrative lives ONLY in the Compiler
    Incident Log (`record_incident`); `log_incident_id` links this ledger row
    to its canonical log entry. Idempotent by id; never stores the full
    recovery trace (Part 84's explicit exclusion)."""
    project = ensure_project()
    incidents = project["diagnostic_spec"]["verified_incidents"]
    if not any(i["id"] == incident_id for i in incidents):
        row = {"id": incident_id, "source": source, "strategy": strategy, "final_status": final_status, "native_accepted": native_accepted}
        if log_incident_id is not None:
            row["log_incident_id"] = log_incident_id
        incidents.append(row)
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_last_incident_summary(summary: dict[str, Any]) -> None:
    """`summary` must be a COMPACT dict (incident/discarded/virtual counts
    and final status) - never the full recovery trace, which is always
    cheaply re-derivable by re-running the real engines on the persisted
    verified incident's source."""
    project = ensure_project()
    project["diagnostic_spec"]["last_incident_summary"] = dict(summary)
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_diagnostic_contract_status(status: str) -> None:
    project = ensure_project()
    project["diagnostic_spec"]["diagnostic_contract_status"] = status
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def is_diagnostic_contract_frozen() -> bool:
    return ensure_project()["diagnostic_spec"]["diagnostic_contract_status"] == "frozen_for_arc7"


# --- Arc 7: semantic contract ------------------------------------------------

_SEMANTIC_READY = "semantic_ready"


def _save_project() -> None:
    _save(_PROJECT_STORE_KEY, _PROJECT_SNAPSHOT_KEY, _PROJECT_ARTIFACT_KEY)


def set_semantic_language_version(language_version: str, extends: str) -> None:
    sc = ensure_project()["semantic_contract"]
    sc["language_version"] = language_version
    sc["extends"] = extends
    _save_project()


def set_semantic_rules(type_rules: str | None = None, scope_rules: str | None = None,
                       name_visibility_rules: str | None = None, diagnostic_rules: str | None = None) -> None:
    sc = ensure_project()["semantic_contract"]
    for key, value in (("type_rules", type_rules), ("scope_rules", scope_rules),
                       ("name_visibility_rules", name_visibility_rules), ("diagnostic_rules", diagnostic_rules)):
        if value is not None:
            sc[key] = value
    _save_project()


def add_semantic_verified_example(example_id: str, source: str, semantic_status: str, diagnostic_count: int) -> None:
    """Idempotent by id. Stores the SOURCE and two compact facts only."""
    sc = ensure_project()["semantic_contract"]
    if not any(e["id"] == example_id for e in sc["verified_examples"]):
        sc["verified_examples"].append({"id": example_id, "source": source, "semantic_status": semantic_status,
                                        "diagnostic_count": diagnostic_count})
    _save_project()


def set_last_semantic_audit(summary: dict[str, Any]) -> None:
    ensure_project()["semantic_contract"]["last_semantic_audit"] = dict(summary)
    _save_project()


def record_semantic_review(summary: dict[str, Any]) -> None:
    """Compact review metadata: case id, source fingerprint, rules
    fingerprint, statuses and counts, verified case ids. Never a trace."""
    ensure_project()["semantic_contract"]["last_review"] = dict(summary)
    _save_project()


def set_semantic_contract_status(status: str) -> None:
    ensure_project()["semantic_contract"]["status"] = status
    _save_project()


def is_semantic_ready() -> bool:
    return ensure_project()["semantic_contract"]["status"] == _SEMANTIC_READY


# --- Arc 9: IR contract --------------------------------------------------------------------------------------


_IR_READY = "ir_ready"


def set_ir_version(ir_version: str, instruction_set: list[str]) -> None:
    ic = ensure_project()["ir_contract"]
    ic["ir_version"], ic["instruction_set"] = ir_version, list(instruction_set)
    _save_project()


def set_ir_policies(**policies: str) -> None:
    """lowering_policy / temporary_policy / label_policy / symbol_operand_policy / control_flow_policy / cfg_conventions (labels only)."""
    ic = ensure_project()["ir_contract"]
    for k, v in policies.items():
        if k in ("lowering_policy", "temporary_policy", "label_policy", "symbol_operand_policy", "control_flow_policy", "cfg_conventions"):
            ic[k] = v
    _save_project()


def add_ir_principle(principle_id: str, text: str) -> None:
    """Idempotent by id."""
    ic = ensure_project()["ir_contract"]
    if not any(p["id"] == principle_id for p in ic["principles"]):
        ic["principles"].append({"id": principle_id, "text": text})
    _save_project()


def add_ir_verified_example(example_id: str, source: str, summary: dict[str, Any]) -> None:
    """Idempotent by id. Stores the SOURCE and a COMPACT summary - never IR text, a trace or a graph."""
    ic = ensure_project()["ir_contract"]
    if not any(e["id"] == example_id for e in ic["verified_examples"]):
        ic["verified_examples"].append({"id": example_id, "source": source, "summary": dict(summary)})
    _save_project()


def set_last_ir_program(info: dict[str, Any]) -> None:
    ensure_project()["ir_contract"]["last_verified_program"] = dict(info)
    _save_project()


def set_ir_capstone_evidence(evidence: dict[str, Any]) -> None:
    ensure_project()["ir_contract"]["capstone_evidence"] = dict(evidence)
    _save_project()


def set_ir_status(status: str) -> None:
    ensure_project()["ir_contract"]["status"] = status
    _save_project()


def is_ir_ready() -> bool:
    return ensure_project()["ir_contract"]["status"] == _IR_READY


# --- Arc 8: attribute-flow contract ------------------------------------------------------------------------


_FLOW_READY = "information_flow_ready"


def set_attribute_flow_language(language_version: str) -> None:
    ensure_project()["attribute_flow_contract"]["language_version"] = language_version
    _save_project()


def set_attribute_catalog(catalog: list[list[str]]) -> None:
    ensure_project()["attribute_flow_contract"]["attribute_catalog"] = [list(x) for x in catalog]
    _save_project()


def add_verified_rule_set(fingerprint: str, rule_count: int, profile: str) -> None:
    """Idempotent by fingerprint."""
    af = ensure_project()["attribute_flow_contract"]
    if not any(r["fingerprint"] == fingerprint for r in af["rule_sets"]):
        af["rule_sets"].append({"fingerprint": fingerprint, "rule_count": rule_count, "profile": profile})
    _save_project()


def set_attribute_flow_labels(supported_profile: str | None = None, evaluation_strategy: str | None = None) -> None:
    af = ensure_project()["attribute_flow_contract"]
    if supported_profile is not None:
        af["supported_profile"] = supported_profile
    if evaluation_strategy is not None:
        af["evaluation_strategy"] = evaluation_strategy
    _save_project()


def add_verified_blueprint(blueprint_id: str, source: str, summary: dict[str, Any]) -> None:
    """Idempotent by id. Stores the SOURCE and a COMPACT summary - never the graph or trace."""
    af = ensure_project()["attribute_flow_contract"]
    if not any(b["id"] == blueprint_id for b in af["verified_blueprints"]):
        af["verified_blueprints"].append({"id": blueprint_id, "source": source, "summary": dict(summary)})
    _save_project()


def set_last_verified_program(info: dict[str, Any]) -> None:
    ensure_project()["attribute_flow_contract"]["last_verified_program"] = dict(info)
    _save_project()


def set_last_flow_summary(summary: dict[str, Any]) -> None:
    ensure_project()["attribute_flow_contract"]["last_flow_summary"] = dict(summary)
    _save_project()


def set_attribute_flow_status(status: str) -> None:
    ensure_project()["attribute_flow_contract"]["status"] = status
    _save_project()


def is_information_flow_ready() -> bool:
    return ensure_project()["attribute_flow_contract"]["status"] == _FLOW_READY


def semantic_review_is_current(source_fingerprint: str, rules_fingerprint: str) -> bool:
    """A stored review may be shown as current only if it was computed for
    THIS source under THIS rule set (Part 49) - otherwise it is stale."""
    review = ensure_project()["semantic_contract"].get("last_review")
    return bool(review) and review.get("source_fingerprint") == source_fingerprint and review.get("rules_fingerprint") == rules_fingerprint


# --- Compiler Incident Log ---------------------------------------------------


def ensure_log() -> dict[str, Any]:
    _hydrate(_LOG_STORE_KEY, _LOG_HYDRATED_KEY, _LOG_ARTIFACT_KEY)
    if _LOG_STORE_KEY not in st.session_state:
        st.session_state[_LOG_STORE_KEY] = {"incidents": []}
    return st.session_state[_LOG_STORE_KEY]


def record_incident(incident_id: str, title: str, initial_assumption: str,
                     observed_evidence: str, diagnosis: str, learning_takeaway: str,
                     details: dict[str, Any] | None = None) -> None:
    log = ensure_log()
    existing_ids = {i["id"] for i in log["incidents"]}
    if incident_id not in existing_ids:
        log["incidents"].append({
            "id": incident_id, "title": title,
            "initial_assumption": initial_assumption,
            "observed_evidence": observed_evidence,
            "diagnosis": diagnosis,
            "learning_takeaway": learning_takeaway,
            **({"details": dict(details)} if details else {}),
        })
    _save(_LOG_STORE_KEY, _LOG_SNAPSHOT_KEY, _LOG_ARTIFACT_KEY)


def has_incident(incident_id: str) -> bool:
    log = ensure_log()
    return any(i["id"] == incident_id for i in log["incidents"])


ARC7_FIRST_INCIDENT_NUMBER = 34   # 001-033 are owned by Arcs 0-6's fixed ids


def _numeric_incident_ids(log: dict[str, Any]) -> list[int]:
    out = []
    for i in log["incidents"]:
        if str(i["id"]).isdigit():
            out.append(int(i["id"]))
    return out


def incident_id_for_key(key: str) -> str | None:
    """The canonical log id already allocated to `key`, if any."""
    for i in ensure_log()["incidents"]:
        if (i.get("details") or {}).get("key") == key:
            return i["id"]
    return None


def record_incident_keyed(key: str, title: str, initial_assumption: str, observed_evidence: str,
                          diagnosis: str, learning_takeaway: str, details: dict[str, Any] | None = None) -> str:
    """Allocate-or-reuse a canonical Incident Log id for a stable `key`
    (Arc 7's ID mechanism: never a hard-coded id that could collide with a
    log another learner's history already extended). Idempotent by key:
    the same key always returns the same id and never appends twice. New
    ids continue the single canonical numeric sequence (>= 034)."""
    existing = incident_id_for_key(key)
    if existing is not None:
        return existing
    log = ensure_log()
    numbers = _numeric_incident_ids(log)
    incident_id = f"{max([ARC7_FIRST_INCIDENT_NUMBER - 1, *numbers]) + 1:03d}"
    record_incident(incident_id, title, initial_assumption, observed_evidence, diagnosis, learning_takeaway,
                    details={**(details or {}), "key": key})
    return incident_id


# --- Arc 10: runtime storage contract --------------------------------------------------------------------------


_RUNTIME_READY = "runtime_storage_ready"


def set_runtime_model(version: str, regions: list[str]) -> None:
    rc = ensure_project()["runtime_storage_contract"]
    rc["runtime_model_version"], rc["storage_regions"] = version, list(regions)
    _save_project()


def set_runtime_policies(**policies: str) -> None:
    """canonical_frame_policy / symbol_location_policy / temporary_location_policy / scope_lifetime_policy / shadowing_policy (labels only)."""
    rc = ensure_project()["runtime_storage_contract"]
    for k, v in policies.items():
        if k in ("canonical_frame_policy", "symbol_location_policy", "temporary_location_policy", "scope_lifetime_policy", "shadowing_policy"):
            rc[k] = v
    _save_project()


def set_frame_model(info: dict[str, Any]) -> None:
    ensure_project()["runtime_storage_contract"]["frame_model"] = dict(info)
    _save_project()


def add_runtime_principle(principle_id: str, text: str) -> None:
    """Idempotent by id."""
    rc = ensure_project()["runtime_storage_contract"]
    if not any(p["id"] == principle_id for p in rc["principles"]):
        rc["principles"].append({"id": principle_id, "text": text})
    _save_project()


def add_verified_storage_map(map_id: str, source: str, summary: dict[str, Any]) -> None:
    """Idempotent by id. Stores the SOURCE and a COMPACT summary - never a trace or the full map."""
    rc = ensure_project()["runtime_storage_contract"]
    if not any(e["id"] == map_id for e in rc["verified_storage_maps"]):
        rc["verified_storage_maps"].append({"id": map_id, "source": source, "summary": dict(summary)})
    _save_project()


def set_runtime_capstone_dossier(info: dict[str, Any]) -> None:
    ensure_project()["runtime_storage_contract"]["capstone_dossier"] = dict(info)
    _save_project()


def set_runtime_status(status: str) -> None:
    ensure_project()["runtime_storage_contract"]["status"] = status
    _save_project()


def is_runtime_storage_ready() -> bool:
    return ensure_project()["runtime_storage_contract"]["status"] == _RUNTIME_READY


# --- Arc 11: execution contract --------------------------------------------------------------------------------


_EXECUTION_READY = "execution_ready"


def set_execution_model(model_version: str, semantics_version: str, machine_policy: str) -> None:
    ec = ensure_project()["execution_contract"]
    ec["model_version"], ec["execution_semantics_version"], ec["machine_policy"] = model_version, semantics_version, machine_policy
    _save_project()


def add_execution_principle(principle_id: str, text: str) -> None:
    """Idempotent by id."""
    ec = ensure_project()["execution_contract"]
    if not any(p["id"] == principle_id for p in ec["principles"]):
        ec["principles"].append({"id": principle_id, "text": text})
    _save_project()


def add_verified_execution(execution_id: str, source: str, summary: dict[str, Any]) -> None:
    """Idempotent by id. Stores the SOURCE and a COMPACT summary - never a trace or a machine state."""
    ec = ensure_project()["execution_contract"]
    if not any(e["id"] == execution_id for e in ec["verified_executions"]):
        ec["verified_executions"].append({"id": execution_id, "source": source, "summary": dict(summary)})
    _save_project()


def set_last_execution(execution_id: str, status: str, output: list, fingerprints: dict[str, str], trace_summary: dict[str, Any]) -> None:
    """Record the most recent VERIFIED execution: its status and output, the program / IR / storage fingerprints it covered, and a compact trace summary."""
    ec = ensure_project()["execution_contract"]
    ec["last_verified_execution"] = {"id": execution_id, "status": status}
    ec["last_execution_status"] = status
    ec["last_execution_output"] = list(output)
    ec["verified_program_fingerprint"] = fingerprints.get("source")
    ec["verified_ir_fingerprint"] = fingerprints.get("ir")
    ec["storage_map_fingerprint"] = fingerprints.get("storage")
    ec["last_execution_trace_summary"] = dict(trace_summary)
    _save_project()


def set_execution_capstone_dossier(info: dict[str, Any]) -> None:
    ensure_project()["execution_contract"]["capstone_dossier"] = dict(info)
    _save_project()


def set_execution_status(status: str) -> None:
    ensure_project()["execution_contract"]["status"] = status
    _save_project()


def is_execution_ready() -> bool:
    return ensure_project()["execution_contract"]["status"] == _EXECUTION_READY


# --- Arc 12: optimization contract -----------------------------------------------------------------------------


_OPTIMIZATION_READY = "optimization_ready"


def set_optimization_model(model_version: str, optimizer_version: str) -> None:
    oc = ensure_project()["optimization_contract"]
    oc["model_version"], oc["optimizer_version"] = model_version, optimizer_version
    _save_project()


def add_optimization_principle(principle_id: str, text: str) -> None:
    """Idempotent by id."""
    oc = ensure_project()["optimization_contract"]
    if not any(p["id"] == principle_id for p in oc["principles"]):
        oc["principles"].append({"id": principle_id, "text": text})
    _save_project()


def record_applied_rule(rule_id: str) -> None:
    """Idempotent: the set of rules the learner has verified in use."""
    oc = ensure_project()["optimization_contract"]
    if rule_id not in oc["applied_rules"]:
        oc["applied_rules"].append(rule_id)
    _save_project()


def record_rejected_candidate(candidate_id: str, rule_id: str | None, verdict: str) -> None:
    """Idempotent by id: a candidate the learner (or the optimizer's own check) rejected, with the verdict that rejected it."""
    oc = ensure_project()["optimization_contract"]
    if not any(r["id"] == candidate_id for r in oc["rejected_candidates"]):
        oc["rejected_candidates"].append({"id": candidate_id, "rule": rule_id, "verdict": verdict})
    _save_project()


def add_verified_optimization(optimization_id: str, source: str, candidate: dict[str, Any], record: dict[str, Any], summary: dict[str, Any]) -> None:
    """Idempotent by id. Stores the SOURCE, the candidate's instruction TEXT (and scopes) and compact records - never a trace or a machine state."""
    oc = ensure_project()["optimization_contract"]
    if not any(e["id"] == optimization_id for e in oc["verified_optimizations"]):
        oc["verified_optimizations"].append({"id": optimization_id, "source": source, "candidate": dict(candidate), "record": dict(record), "summary": dict(summary)})
    _save_project()


def set_last_optimization(optimization_id: str, verdict: str, record: dict[str, Any], baseline_cost: dict[str, Any], candidate_cost: dict[str, Any], behavior: str) -> None:
    """Record the most recent VERIFIED optimization: the fingerprints it covered, both abstract costs and the behavior result."""
    oc = ensure_project()["optimization_contract"]
    oc["last_verified_optimization"] = {"id": optimization_id, "verdict": verdict}
    oc["verified_source_fingerprint"] = record.get("source")
    oc["verified_ir_fingerprint"] = record.get("baseline_ir")
    oc["candidate_fingerprint"] = record.get("candidate_ir")
    oc["baseline_execution_fingerprint"] = record.get("baseline_trace")
    oc["baseline_cost"], oc["candidate_cost"] = dict(baseline_cost), dict(candidate_cost)
    oc["behavior_result"], oc["equivalence_result"] = behavior, verdict
    _save_project()


def set_optimization_capstone_dossier(info: dict[str, Any]) -> None:
    ensure_project()["optimization_contract"]["capstone_dossier"] = dict(info)
    _save_project()


def set_optimization_status(status: str) -> None:
    oc = ensure_project()["optimization_contract"]
    oc["status"] = status
    oc["optimization_ready"] = status == _OPTIMIZATION_READY
    _save_project()


def is_optimization_ready() -> bool:
    """The stored flag only. Whether the verification behind it is still CURRENT is judged by the Arc 12 UI helper, which can re-run the real pipeline."""
    oc = ensure_project()["optimization_contract"]
    return oc["status"] == _OPTIMIZATION_READY and bool(oc["optimization_ready"])


# --- Arc 13: program analysis contract -------------------------------------------------------------------------


_ANALYSIS_READY = "analysis_ready"


def set_analysis_model(model_version: str, analysis_version: str) -> None:
    ac = ensure_project()["program_analysis_contract"]
    ac["model_version"], ac["analysis_version"] = model_version, analysis_version
    _save_project()


def add_analysis_principle(principle_id: str, text: str) -> None:
    """Idempotent by id."""
    ac = ensure_project()["program_analysis_contract"]
    if not any(p["id"] == principle_id for p in ac["principles"]):
        ac["principles"].append({"id": principle_id, "text": text})
    _save_project()


def record_analysis_kind(kind: str) -> None:
    """Idempotent: the set of analyses the learner has verified."""
    ac = ensure_project()["program_analysis_contract"]
    if kind not in ac["analysis_kinds"]:
        ac["analysis_kinds"].append(kind)
    _save_project()


def add_verified_analysis(analysis_id: str, source: str | None, lines: list[str], record: dict[str, Any], summary: dict[str, Any]) -> None:
    """Idempotent by id. Stores the program's SOURCE (None for an IR-level program) and its instruction TEXT, plus a compact record - never a solver history or a worklist."""
    ac = ensure_project()["program_analysis_contract"]
    if not any(e["id"] == analysis_id for e in ac["verified_analyses"]):
        ac["verified_analyses"].append({"id": analysis_id, "source": source, "lines": list(lines), "record": dict(record), "summary": dict(summary)})
    _save_project()


def set_latest_analysis(kind: str, record: dict[str, Any]) -> None:
    ac = ensure_project()["program_analysis_contract"]
    ac["latest_reaching_definitions" if kind == "REACHING_DEFINITIONS" else "latest_liveness"] = dict(record)
    ac["convergence_summary"] = {"kind": kind, "status": record.get("status"), "steps": record.get("steps")}
    _save_project()


def set_last_verified_analysis(analysis_id: str, kind: str, record: dict[str, Any], decision: str | None = None) -> None:
    """Record the most recent VERIFIED analysis: the fingerprints it covered."""
    ac = ensure_project()["program_analysis_contract"]
    ac["last_verified_analysis"] = {"id": analysis_id, "kind": kind, "decision": decision}
    ac["verified_program_fingerprint"] = record.get("program")
    ac["verified_cfg_fingerprint"] = record.get("cfg")
    ac["analysis_fingerprint"] = record.get("analysis")
    _save_project()


def set_analysis_capstone_dossier(info: dict[str, Any]) -> None:
    ensure_project()["program_analysis_contract"]["capstone_dossier"] = dict(info)
    _save_project()


def set_analysis_status(status: str) -> None:
    ac = ensure_project()["program_analysis_contract"]
    ac["status"] = status
    ac["analysis_ready"] = status == _ANALYSIS_READY
    _save_project()


def is_analysis_ready() -> bool:
    """The stored flag only. Whether the verification behind it is still CURRENT is judged by the Arc 13 UI helper, which can re-run the real analysis."""
    ac = ensure_project()["program_analysis_contract"]
    return ac["status"] == _ANALYSIS_READY and bool(ac["analysis_ready"])


# --- Arc 14: backend contract and compiler release manifest ----------------------------------------------------


_BACKEND_READY = "backend_ready"
_RELEASE_CANDIDATE = "release_candidate"


def set_backend_model(target_version: str, isa_version: str, backend_version: str, allocator_version: str) -> None:
    bc = ensure_project()["backend_contract"]
    bc["target_version"], bc["isa_version"], bc["backend_version"], bc["allocator_version"] = target_version, isa_version, backend_version, allocator_version
    _save_project()


def set_backend_policy(allocation: str, branch_shape: str, num_registers: int) -> None:
    bc = ensure_project()["backend_contract"]
    bc["policy"] = {"allocation": allocation, "branch_shape": branch_shape, "num_registers": int(num_registers)}
    _save_project()


def add_backend_principle(principle_id: str, text: str) -> None:
    """Idempotent by id."""
    bc = ensure_project()["backend_contract"]
    if not any(p["id"] == principle_id for p in bc["principles"]):
        bc["principles"].append({"id": principle_id, "text": text})
    _save_project()


def add_verified_translation(translation_id: str, source: str | None, lines: list[str], policy: dict[str, Any], summary: dict[str, Any]) -> None:
    """Idempotent by id. Stores the program's SOURCE (None for an IR-level program) and its IR instruction TEXT, the policy and a compact summary - never a listing trace or a machine state."""
    bc = ensure_project()["backend_contract"]
    if not any(e["id"] == translation_id for e in bc["verified_translations"]):
        bc["verified_translations"].append({"id": translation_id, "source": source, "lines": list(lines), "policy": dict(policy), "summary": dict(summary)})
    _save_project()


def set_last_verified_translation(translation_id: str, status: str, ir_fp: str, storage_fp: str, target_fp: str) -> None:
    bc = ensure_project()["backend_contract"]
    bc["last_verified_translation"] = {"id": translation_id, "status": status}
    bc["verified_ir_fingerprint"], bc["verified_storage_fingerprint"], bc["verified_target_fingerprint"] = ir_fp, storage_fp, target_fp
    _save_project()


def record_rescue_case(case_id: str, status: str, boundary: str | None = None, repair: str | None = None, verification_fp: str | None = None, regression: str | None = None) -> None:
    """Idempotent by case id: the latest compact status record of one rescue case (a status never moves backwards to a lower stage once RESOLVED)."""
    bc = ensure_project()["backend_contract"]
    cur = bc["rescue_cases"].get(case_id)
    if cur is not None and cur.get("status") == "RESOLVED" and status != "RESOLVED":
        return
    bc["rescue_cases"][case_id] = {"status": status, "boundary": boundary, "repair": repair, "verification_fp": verification_fp, "regression": regression}
    _save_project()


def set_backend_capstone_dossier(info: dict[str, Any]) -> None:
    ensure_project()["backend_contract"]["capstone_dossier"] = dict(info)
    _save_project()


def set_backend_status(status: str) -> None:
    bc = ensure_project()["backend_contract"]
    bc["status"] = status
    bc["backend_ready"] = status == _BACKEND_READY
    _save_project()


def is_backend_ready() -> bool:
    """The stored flag only. Whether the verification behind it is still CURRENT is judged by the Arc 14 UI helper, which can re-run the real backend."""
    bc = ensure_project()["backend_contract"]
    return bc["status"] == _BACKEND_READY and bool(bc["backend_ready"])


def set_release_program(source: str | None, lines: list[str]) -> None:
    ensure_project()["compiler_release_manifest"]["program"] = {"source": source, "lines": list(lines)}
    _save_project()


def set_release_manifest(fingerprints: dict[str, str], criteria: list[dict[str, Any]], reproducible: bool | None) -> None:
    rm = ensure_project()["compiler_release_manifest"]
    rm["fingerprints"], rm["criteria"], rm["reproducible"] = dict(fingerprints), [dict(c) for c in criteria], reproducible
    _save_project()


def add_incident_trail_entry(case_id: str, title: str, boundary: str, repair: str, regression: str) -> None:
    """Idempotent by case id."""
    rm = ensure_project()["compiler_release_manifest"]
    if not any(e["case"] == case_id for e in rm["incident_trail"]):
        rm["incident_trail"].append({"case": case_id, "title": title, "boundary": boundary, "repair": repair, "regression": regression})
    _save_project()


def set_release_status(status: str) -> None:
    rm = ensure_project()["compiler_release_manifest"]
    rm["status"] = status
    rm["release_candidate"] = status == _RELEASE_CANDIDATE
    _save_project()


def is_release_candidate() -> bool:
    rm = ensure_project()["compiler_release_manifest"]
    return rm["status"] == _RELEASE_CANDIDATE and bool(rm["release_candidate"])
