"""Mission-content and configuration tests for Compiler Construction
Arc 1 (Part 40): all seven missions load, expected stage shape, no
broken visualization references, no duplicate stage titles within a
mission, and every visualization stage's mode is one its own component
actually dispatches - checked against each component module's real
dispatch table, never assumed from the YAML alone.

Run via:
    python -m components.compiler_construction.cc_arc1_mission_content_tests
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
    cc_language_detective, cc_string_lab, cc_lexeme_lens, cc_language_design,
    cc_rule_conflict, cc_contract, cc_language_review,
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


_EXPECTED_ARC1_MISSION_IDS = ["CC-1.1", "CC-1.2", "CC-1.3", "CC-1.4", "CC-1.5", "CC-1.6", "CC-1.7"]
_EXPECTED_FULL_ORDER = [
    "CC-0.1", "CC-0.2", "CC-0.3", "CC-0.4", "CC-0.5", "CC-0.6",
    "CC-1.1", "CC-1.2", "CC-1.3", "CC-1.4", "CC-1.5", "CC-1.6", "CC-1.7",
]

_COMPONENT_MODE_DISPATCH = {
    "cc_language_detective": {"foundry_assignment", "language_or_random", "formal_intro", "membership_game",
                               "change_the_rule", "apply_to_forgelang", "know_dont_know", "detective_case", "artifact_update"},
    "cc_string_lab": {"character_microscope", "character_vs_symbol", "alphabet_builder", "string_length",
                       "empty_string", "concatenation", "prefix_suffix_substring", "string_surgery",
                       "programming_connection", "checkpoint"},
    "cc_lexeme_lens": {"raw_source", "boundary_marker", "introduce_lexeme", "introduce_token_category",
                        "lexeme_token_lens", "token_detective", "keyword_vs_identifier", "word_factory",
                        "lexer_preview", "construction_assessment"},
    "cc_language_design": {"design_brief", "vocabulary_builder", "identifier_workshop", "keyword_design",
                            "operator_design", "delimiter_design", "comments_whitespace", "case_trap",
                            "build_language_card", "specification_testing", "artifact_update"},
    "cc_rule_conflict": {"foundry_complaint", "keyword_boundary", "identifier_trap", "operator_collision",
                          "comment_collision", "whitespace_experiment", "repair_game", "spec_debugger",
                          "self_review", "transfer_case", "incident_log"},
    "cc_contract": {"informal_vs_precise", "contract_anatomy", "token_inventory_builder", "example_builder",
                     "consistency_checker", "spec_diff", "engineering_review", "contract_freeze",
                     "handoff_package", "artifact_save"},
    "cc_language_review": {"review_brief", "spec_reconstruction", "classification_challenge",
                            "rule_conflict_investigation", "repair_broken_language", "mini_language_design",
                            "concept_explanation", "integrated_review", "artifact_finalization", "incident_and_handoff"},
}

_MODULE_BY_COMPONENT = {
    "cc_language_detective": cc_language_detective, "cc_string_lab": cc_string_lab,
    "cc_lexeme_lens": cc_lexeme_lens, "cc_language_design": cc_language_design,
    "cc_rule_conflict": cc_rule_conflict, "cc_contract": cc_contract, "cc_language_review": cc_language_review,
}


def _run() -> None:
    course = load_course("compiler_construction")
    check("course mission_order contains the full Arc 0 + Arc 1 sequence, in order "
          "(the full list may now also include later arcs - see cc_arc2_content_tests.py)",
          [m for m in course.mission_order if m in _EXPECTED_FULL_ORDER] == _EXPECTED_FULL_ORDER,
          str(course.mission_order))
    check("Arc 1 missions appear strictly after all Arc 0 missions",
          course.mission_order.index("CC-1.1") > course.mission_order.index("CC-0.6"))

    for mid in _EXPECTED_ARC1_MISSION_IDS:
        try:
            mission = load_mission("compiler_construction", mid)
        except Exception as e:
            check(f"{mid} loads without raising", False, str(e))
            continue
        check(f"{mid} loads without raising", True)
        check(f"{mid} has a substantial stage count (>= 9)", len(mission.stages) >= 9, str(len(mission.stages)))
        check(f"{mid} ends with a completion stage", mission.stages[-1].get("type") == "completion",
              str(mission.stages[-1].get("type")))
        check(f"{mid} arc field says 'Arc 1'", mission.raw.get("arc", "").startswith("Arc 1"), str(mission.raw.get("arc")))

        titles = [s.get("title") for s in mission.stages if s.get("title")]
        check(f"{mid} has no duplicate stage titles", len(titles) == len(set(titles)), str(titles))

        stage_types_seen = set()
        for i, stage in enumerate(mission.stages):
            stage_type = stage.get("type")
            check(f"{mid} stage {i} has a known stage type", stage_type in KNOWN_STAGE_TYPES, str(stage_type))
            stage_types_seen.add(stage_type)

            if stage_type == "visualization":
                component_name = stage.get("component")
                check(f"{mid} stage {i} references a registered component",
                      component_name in _REGISTRY, str(component_name))
                check(f"{mid} stage {i} references a component with a registered completion check",
                      component_name in _COMPLETION_CHECKS, str(component_name))
                check(f"{mid} stage {i} requires completion", stage.get("require_completion") is True, str(stage))

                mode = stage.get("config", {}).get("mode")
                if component_name in _COMPONENT_MODE_DISPATCH:
                    check(f"{mid} stage {i}'s mode '{mode}' is a real mode {component_name} dispatches",
                          mode in _COMPONENT_MODE_DISPATCH[component_name], f"component={component_name}")

        check(f"{mid} mixes more than one stage type", len(stage_types_seen) >= 2, str(stage_types_seen))

    # Cross-check declared dispatch tables against each component's real
    # render() source (catches drift between this test and a future edit).
    import inspect
    for component_id, expected_modes in _COMPONENT_MODE_DISPATCH.items():
        module = _MODULE_BY_COMPONENT[component_id]
        source = inspect.getsource(module.render)
        for mode in expected_modes:
            check(f"{component_id}.render's source actually mentions mode string '{mode}'",
                  f'"{mode}"' in source, "mode not found in render() source")

    # Every mode across all 7 modules is used by at least one Arc 1 mission
    # stage (no orphaned/never-reached mode).
    used_modes: dict[str, set[str]] = {c: set() for c in _COMPONENT_MODE_DISPATCH}
    for mid in _EXPECTED_ARC1_MISSION_IDS:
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
