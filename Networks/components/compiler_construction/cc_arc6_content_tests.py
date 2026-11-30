"""Content tests for Compiler Construction Arc 6: exact mission IDs/order,
required stage counts, no broken visualization references, no duplicate
stage titles, and Arc 6's scope boundary (no semantic-analysis/IR/codegen/
LR material leaking in).

Run via:
    python -m components.compiler_construction.cc_arc6_content_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from core.course_loader import load_course
from core.mission_loader import load_mission, KNOWN_STAGE_TYPES
from components.visualization_registry import _REGISTRY, _COMPLETION_CHECKS, SANDBOX_CATALOG
from components.compiler_construction import (
    cc_arc6_first_crash, cc_arc6_crash_site, cc_arc6_expectation, cc_arc6_synchronization,
    cc_arc6_phrase_repair, cc_arc6_diagnostic_grammar, cc_arc6_cascade, cc_arc6_capstone,
)

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


_EXPECTED_ARC6_MISSION_IDS = ["CC-6.1", "CC-6.2", "CC-6.3", "CC-6.4", "CC-6.5", "CC-6.6", "CC-6.7", "CC-6.8"]

_COMPONENT_MODE_DISPATCH = {
    "cc_arc6_first_crash": {
        "a_program_that_works", "something_changed", "freeze_the_crash", "not_the_program_is_wrong",
        "what_did_parser_see", "the_incident_record", "locate_the_failure", "last_known_good_state",
        "evidence_before_interpretation", "can_we_continue", "why_failure_is_not_the_end", "incident_room_sandbox",
    },
    "cc_arc6_crash_site": {
        "unexpected_token", "expected_set", "context_matters", "where_did_it_happen", "stack_tells_story",
        "evidence_panel", "facts_vs_guesses", "diagnose_three_incidents", "find_the_real_failure",
        "diagnostic_wording_workshop", "compare_good_vs_misleading",
    },
    "cc_arc6_expectation": {
        "one_row_many_expectations", "expected_from_table", "why_expected_anything_useless", "nonterminal_context",
        "expected_set_generator", "read_prediction_backward", "expected_token_vs_construct", "build_the_message",
        "honest_uncertainty", "diagnostic_comparison_lab", "transfer_case",
    },
    "cc_arc6_synchronization": {
        "why_just_continue", "cascade_explosion", "what_is_sync_token", "follow_returns", "build_sync_set",
        "watch_token_runway", "stop_at_boundary", "resume", "did_we_lose_valid_input", "sync_tradeoff",
        "safe_not_perfect", "sync_workshop_sandbox",
    },
    "cc_arc6_phrase_repair": {
        "damage_is_small", "delete_one_token", "insert_one_token", "replace_one_token", "compare_candidates",
        "repair_preserves_grammar", "repair_evidence", "dont_pretend_intent", "repair_vs_recovery",
        "local_repair_bench", "unfamiliar_repair", "repair_bench_sandbox",
    },
    "cc_arc6_diagnostic_grammar": {
        "some_errors_repeat", "generic_not_enough", "meet_error_production", "canonical_vs_diagnostic",
        "add_recovery_pattern", "trigger_the_pattern", "diagnostic_improvement", "recovery_provenance",
        "dont_accept_valid_syntax", "error_production_debugger", "generalize",
    },
    "cc_arc6_cascade": {
        "one_error_many_messages", "which_one_is_real", "root_vs_consequence", "recovery_provenance",
        "compare_strategies", "count_what_matters", "avoid_double_reporting", "preserve_good_regions",
        "multi_incident_timeline", "strategy_selection", "incident_reconstruction", "strategy_lab_sandbox",
    },
    "cc_arc6_capstone": {
        "incident_brief", "identify_first_failure", "build_evidence_record", "diagnose_without_guessing",
        "select_recovery_strategy", "execute_recovery", "verify_resumption", "find_next_independent_error",
        "recover_again", "produce_dossier", "explain_strategy",
    },
}

_MODULE_BY_COMPONENT = {
    "cc_arc6_first_crash": cc_arc6_first_crash, "cc_arc6_crash_site": cc_arc6_crash_site,
    "cc_arc6_expectation": cc_arc6_expectation, "cc_arc6_synchronization": cc_arc6_synchronization,
    "cc_arc6_phrase_repair": cc_arc6_phrase_repair, "cc_arc6_diagnostic_grammar": cc_arc6_diagnostic_grammar,
    "cc_arc6_cascade": cc_arc6_cascade, "cc_arc6_capstone": cc_arc6_capstone,
}

# Scope boundary (Parts 4/110/161): later-arc terms that must NEVER appear
# as something being TAUGHT in Arc 6. Phrases specific to the mechanism,
# never bare generic words like "error"/"code"/"state"/"analysis" that
# legitimately appear throughout Arc 6's own real content.
_FORBIDDEN_LATER_ARC_TERMS = (
    "symbol table", "type checking", "attribute grammar", "three-address code",
    "intermediate representation", "control-flow graph", "register allocation",
    "code generation", "garbage collection", "shift/reduce", "reduce/reduce",
    "bottom-up parsing", "lr parsing", "lr item", "slr parsing", "lalr parsing",
    "liveness analysis", "semantic analysis", "scope resolution",
)

_REQUIRED_SANDBOX_IDS = {
    "cc_parser_incident_room", "cc_synchronization_workshop", "cc_local_repair_bench", "cc_recovery_strategy_lab",
}


def _run() -> None:
    course = load_course("compiler_construction")
    check("course mission_order contains all 8 Arc 6 mission IDs",
          all(m in course.mission_order for m in _EXPECTED_ARC6_MISSION_IDS))
    check("Arc 6 missions appear strictly after all Arc 5 missions",
          course.mission_order.index("CC-6.1") > course.mission_order.index("CC-5.8"))
    arc6_start = course.mission_order.index("CC-6.1")
    check("Arc 6 missions are contiguous and in order",
          course.mission_order[arc6_start:arc6_start + 8] == _EXPECTED_ARC6_MISSION_IDS)

    all_mission_text: list[str] = []
    for mid in _EXPECTED_ARC6_MISSION_IDS:
        try:
            mission = load_mission("compiler_construction", mid)
        except Exception as e:
            check(f"{mid} loads without raising", False, str(e))
            continue
        check(f"{mid} loads without raising", True)
        check(f"{mid} has a substantial stage count (>= 11 content stages + completion)", len(mission.stages) >= 12, str(len(mission.stages)))
        check(f"{mid} ends with a completion stage", mission.stages[-1].get("type") == "completion", str(mission.stages[-1].get("type")))
        check(f"{mid} arc field says 'Arc 6'", mission.raw.get("arc", "").startswith("Arc 6"), str(mission.raw.get("arc")))

        titles = [s.get("title") for s in mission.stages if s.get("title")]
        check(f"{mid} has no duplicate stage titles", len(titles) == len(set(titles)), str(titles))
        all_mission_text.append(str(mission.raw))

        for i, stage in enumerate(mission.stages):
            stage_type = stage.get("type")
            check(f"{mid} stage {i} has a known stage type", stage_type in KNOWN_STAGE_TYPES, str(stage_type))
            if stage_type == "visualization":
                component_name = stage.get("component")
                check(f"{mid} stage {i} references a registered component", component_name in _REGISTRY, str(component_name))
                check(f"{mid} stage {i} references a component with a registered completion check",
                      component_name in _COMPLETION_CHECKS, str(component_name))
                check(f"{mid} stage {i} requires completion", stage.get("require_completion") is True, str(stage))
                mode = stage.get("config", {}).get("mode")
                if component_name in _COMPONENT_MODE_DISPATCH:
                    check(f"{mid} stage {i}'s mode '{mode}' is a real mode {component_name} dispatches",
                          mode in _COMPONENT_MODE_DISPATCH[component_name], f"component={component_name}")

    import inspect
    for component_id, expected_modes in _COMPONENT_MODE_DISPATCH.items():
        module = _MODULE_BY_COMPONENT[component_id]
        source = inspect.getsource(module.render)
        for mode in expected_modes:
            check(f"{component_id}.render's source actually mentions mode string '{mode}'",
                  f'"{mode}"' in source, "mode not found in render() source")

    _sandbox_only_modes = {
        "incident_room_sandbox", "sync_workshop_sandbox", "repair_bench_sandbox", "strategy_lab_sandbox",
    }
    used_modes: dict[str, set[str]] = {c: set() for c in _COMPONENT_MODE_DISPATCH}
    for mid in _EXPECTED_ARC6_MISSION_IDS:
        mission = load_mission("compiler_construction", mid)
        for stage in mission.stages:
            if stage.get("type") == "visualization":
                comp = stage.get("component")
                mode = stage.get("config", {}).get("mode")
                if comp in used_modes:
                    used_modes[comp].add(mode)
    for component_id, expected_modes in _COMPONENT_MODE_DISPATCH.items():
        unused = expected_modes - used_modes[component_id] - _sandbox_only_modes
        check(f"{component_id}: every non-sandbox declared mode is used by at least one mission stage",
              not unused, f"unused modes: {unused}")

    joined_text = " ".join(all_mission_text).lower()
    for term in _FORBIDDEN_LATER_ARC_TERMS:
        check(f"Arc 6 content never mentions the forbidden later-arc term '{term}'", term.lower() not in joined_text)

    catalog_ids = {entry["id"] for entry in SANDBOX_CATALOG if entry.get("course_id") == "compiler_construction"}
    for sandbox_id in _REQUIRED_SANDBOX_IDS:
        check(f"Sandbox tool '{sandbox_id}' is registered for compiler_construction", sandbox_id in catalog_ids)

    print(f"\n{passed}/{passed + len(failed)} checks passed.")
    if failed:
        print(f"\n{len(failed)} FAILURES:")
        for f in failed:
            print("  ", f)
        sys.exit(1)


_run()
