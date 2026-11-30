"""Content tests for Compiler Construction Arc 2 (Part 32): exact mission
IDs/order, required stage counts, no broken visualization references,
and Arc 2's scope boundary (no later-arc concepts leaking in).

Run via:
    python -m components.compiler_construction.cc_arc2_content_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from core.course_loader import load_course
from core.mission_loader import load_mission, KNOWN_STAGE_TYPES
from components.visualization_registry import _REGISTRY, _COMPLETION_CHECKS
from components.compiler_construction import (
    cc_arc2_blind_reader, cc_arc2_regex_builder, cc_arc2_automata_builder,
    cc_arc2_rule_table, cc_arc2_arbitration, cc_arc2_lexer_build, cc_arc2_incident_room,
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


_EXPECTED_ARC2_MISSION_IDS = ["CC-2.1", "CC-2.2", "CC-2.3", "CC-2.4", "CC-2.5", "CC-2.6", "CC-2.7", "CC-2.8"]
_EXPECTED_FULL_ORDER = [
    "CC-0.1", "CC-0.2", "CC-0.3", "CC-0.4", "CC-0.5", "CC-0.6",
    "CC-1.1", "CC-1.2", "CC-1.3", "CC-1.4", "CC-1.5", "CC-1.6", "CC-1.7",
    "CC-2.1", "CC-2.2", "CC-2.3", "CC-2.4", "CC-2.5", "CC-2.6", "CC-2.7", "CC-2.8",
]

_COMPONENT_MODE_DISPATCH = {
    "cc_arc2_blind_reader": {"unreadable_tape", "where_does_it_end", "false_start", "character_by_character",
                              "what_is_a_lexical_rule", "recognition_before_naming", "recognizers_job",
                              "three_jobs", "formalize", "completion_check"},
    "cc_arc2_regex_builder": {"english_to_pattern", "literal_characters", "character_classes", "character_ranges",
                               "concatenation", "alternation", "repetition", "grouping_precedence",
                               "escaping_negated", "pattern_workshop"},
    "cc_arc2_automata_builder": {"first_tiny_machine", "multiple_paths", "why_or_needs_branching", "epsilon_appears",
                                  "building_choice", "building_repetition", "thompson_workshop", "run_the_nfa",
                                  "epsilon_closure_stage", "repair_broken_nfa", "many_paths_problem", "state_as_a_set",
                                  "first_subset_construction", "move_then_closure", "dfa_state_table",
                                  "discovering_new_states", "accepting_subsets", "dfa_runner", "trap_state",
                                  "determinization_repair"},
    "cc_arc2_rule_table": {"one_pattern_problem", "rule_board", "many_recognizers_one_start",
                            "rule_labeled_accepting", "candidate_match_panel", "parallel_reading",
                            "accepting_not_winning", "skip_rules", "build_forgelang_rule_table",
                            "inspect_combined_scanner"},
    "cc_arc2_arbitration": {"naive_scanner", "match_length_table", "longest_match", "keyword_trap", "print2_case",
                             "int_vs_int2", "prefix_conflict_generalization", "first_vs_longest_simulator",
                             "repair_priority_table", "arbitration_contract"},
    "cc_arc2_lexer_build": {"load_the_contract", "convert_rules_to_patterns", "configure_actions", "source_scanner",
                             "token_trace", "whitespace_comment_removal", "source_position_accounting",
                             "lexical_error", "lexer_test_bench", "save_lexer_blueprint"},
    "cc_arc2_incident_room": {"incident_intake", "incident_broken_pattern", "incident_broken_nfa",
                               "incident_broken_dfa", "incident_wrong_match_policy",
                               "incident_keyword_misclassification", "incident_skip_position_bug",
                               "transfer_case", "final_forgelang_build", "foundry_handoff"},
}

_MODULE_BY_COMPONENT = {
    "cc_arc2_blind_reader": cc_arc2_blind_reader, "cc_arc2_regex_builder": cc_arc2_regex_builder,
    "cc_arc2_automata_builder": cc_arc2_automata_builder, "cc_arc2_rule_table": cc_arc2_rule_table,
    "cc_arc2_arbitration": cc_arc2_arbitration, "cc_arc2_lexer_build": cc_arc2_lexer_build,
    "cc_arc2_incident_room": cc_arc2_incident_room,
}

# Scope boundary (Part 3): terms that must NEVER appear in Arc 2 mission
# titles/content - later-arc parser/semantic/codegen machinery.
_FORBIDDEN_LATER_ARC_TERMS = (
    "parse tree", "LL parsing", "LR parsing", "shift/reduce", "recursive descent",
    "symbol table", "type checking", "register allocation", "garbage collection",
    "activation record", "FIRST set", "FOLLOW set", "control-flow graph",
)


def _run() -> None:
    course = load_course("compiler_construction")
    check("course mission_order contains the full 21-mission Arc 0+1+2 sequence, in order "
          "(the full list may now also include later arcs - see cc_arc3_content_tests.py)",
          [m for m in course.mission_order if m in _EXPECTED_FULL_ORDER] == _EXPECTED_FULL_ORDER, str(course.mission_order))
    check("Arc 2 missions appear strictly after all Arc 1 missions",
          course.mission_order.index("CC-2.1") > course.mission_order.index("CC-1.7"))

    all_mission_text = []
    for mid in _EXPECTED_ARC2_MISSION_IDS:
        try:
            mission = load_mission("compiler_construction", mid)
        except Exception as e:
            check(f"{mid} loads without raising", False, str(e))
            continue
        check(f"{mid} loads without raising", True)
        check(f"{mid} has a substantial stage count (>= 10)", len(mission.stages) >= 10, str(len(mission.stages)))
        check(f"{mid} ends with a completion stage", mission.stages[-1].get("type") == "completion")
        check(f"{mid} arc field says 'Arc 2'", mission.raw.get("arc", "").startswith("Arc 2"), str(mission.raw.get("arc")))

        titles = [s.get("title") for s in mission.stages if s.get("title")]
        check(f"{mid} has no duplicate stage titles", len(titles) == len(set(titles)), str(titles))
        all_mission_text.append(str(mission.raw))

        stage_types_seen = set()
        for i, stage in enumerate(mission.stages):
            stage_type = stage.get("type")
            check(f"{mid} stage {i} has a known stage type", stage_type in KNOWN_STAGE_TYPES, str(stage_type))
            stage_types_seen.add(stage_type)
            if stage_type == "visualization":
                component_name = stage.get("component")
                check(f"{mid} stage {i} references a registered component", component_name in _REGISTRY, str(component_name))
                check(f"{mid} stage {i} references a component with a registered completion check",
                      component_name in _COMPLETION_CHECKS, str(component_name))
                check(f"{mid} stage {i} requires completion", stage.get("require_completion") is True)
                mode = stage.get("config", {}).get("mode")
                if component_name in _COMPONENT_MODE_DISPATCH:
                    check(f"{mid} stage {i}'s mode '{mode}' is a real mode {component_name} dispatches",
                          mode in _COMPONENT_MODE_DISPATCH[component_name], f"component={component_name}")
        check(f"{mid} mixes more than one stage type", len(stage_types_seen) >= 2, str(stage_types_seen))

    # Scope boundary: no forbidden later-arc terminology anywhere in Arc 2 content.
    combined_text = " ".join(all_mission_text).lower()
    for term in _FORBIDDEN_LATER_ARC_TERMS:
        check(f"Arc 2 content does not mention forbidden later-arc term '{term}'", term.lower() not in combined_text)

    # Cross-check declared dispatch tables against each component's real render() source.
    import inspect
    for component_id, expected_modes in _COMPONENT_MODE_DISPATCH.items():
        module = _MODULE_BY_COMPONENT[component_id]
        source = inspect.getsource(module.render)
        for mode in expected_modes:
            check(f"{component_id}.render's source actually mentions mode string '{mode}'",
                  f'"{mode}"' in source, "mode not found in render() source")

    # Every declared mode is used by at least one Arc 2 mission stage.
    used_modes: dict[str, set[str]] = {c: set() for c in _COMPONENT_MODE_DISPATCH}
    for mid in _EXPECTED_ARC2_MISSION_IDS:
        mission = load_mission("compiler_construction", mid)
        for stage in mission.stages:
            if stage.get("type") == "visualization":
                comp = stage.get("component")
                mode = stage.get("config", {}).get("mode")
                if comp in used_modes:
                    used_modes[comp].add(mode)
    for component_id, expected_modes in _COMPONENT_MODE_DISPATCH.items():
        unused = expected_modes - used_modes[component_id]
        check(f"{component_id}: every declared mode is used by at least one mission stage",
              not unused, f"unused modes: {unused}")

    print(f"\n{passed}/{passed + len(failed)} checks passed.")
    if failed:
        print(f"\n{len(failed)} FAILURES:")
        for f in failed:
            print("  ", f)
        sys.exit(1)


_run()
