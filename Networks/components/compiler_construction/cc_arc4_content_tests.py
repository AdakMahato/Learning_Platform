"""Content tests for Compiler Construction Arc 4: exact mission IDs/order,
required stage counts, no broken visualization references, no duplicate
stage titles, and Arc 4's scope boundary (no Arc 5 parser-execution
material leaking in).

Run via:
    python -m components.compiler_construction.cc_arc4_content_tests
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
    cc_arc4_one_token_decision, cc_arc4_first_radar, cc_arc4_vanishing_symbol,
    cc_arc4_follow_breadcrumbs, cc_arc4_grammar_predictable, cc_arc4_prediction_table,
    cc_arc4_one_decision_lab, cc_arc4_prediction_incidents,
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


_EXPECTED_ARC4_MISSION_IDS = ["CC-4.1", "CC-4.2", "CC-4.3", "CC-4.4", "CC-4.5", "CC-4.6", "CC-4.7", "CC-4.8"]
_EXPECTED_FULL_ORDER = [
    "CC-0.1", "CC-0.2", "CC-0.3", "CC-0.4", "CC-0.5", "CC-0.6",
    "CC-1.1", "CC-1.2", "CC-1.3", "CC-1.4", "CC-1.5", "CC-1.6", "CC-1.7",
    "CC-2.1", "CC-2.2", "CC-2.3", "CC-2.4", "CC-2.5", "CC-2.6", "CC-2.7", "CC-2.8",
    "CC-3.1", "CC-3.2", "CC-3.3", "CC-3.4", "CC-3.5", "CC-3.6", "CC-3.7", "CC-3.8",
    "CC-4.1", "CC-4.2", "CC-4.3", "CC-4.4", "CC-4.5", "CC-4.6", "CC-4.7", "CC-4.8",
]

_COMPONENT_MODE_DISPATCH = {
    "cc_arc4_one_token_decision": {
        "decision_desk", "change_lookahead", "three_doors", "problem_child", "vanishing_choice",
        "one_lookahead_not_char", "prediction_machine", "when_prediction_fails", "introduce_lookahead",
        "introduce_ll1", "mission_synthesis",
    },
    "cc_arc4_first_radar": {
        "first_of_terminal", "first_of_nonterminal", "build_first_manually", "first_of_production_body",
        "first_of_sequence", "nullable_changes_first", "multiple_nullable", "first_and_epsilon",
        "forgelang_observatory", "first_challenge", "first_debugging", "first_nullable_observatory",
    },
    "cc_arc4_vanishing_symbol": {
        "empty_production", "define_nullable", "direct_nullability", "indirect_nullability",
        "sequence_nullability", "one_blocker", "dependency_graph", "fixed_point", "why_nullable_matters",
        "nullable_test_bench", "break_the_analysis",
    },
    "cc_arc4_follow_breadcrumbs": {
        "vanishing_expression_tail", "discovering_context", "introduce_follow", "first_of_following",
        "follow_propagation", "start_symbol_eof", "first_vs_follow", "breadcrumb_map",
        "forgelang_follow_observatory", "missing_eof_incident", "follow_challenge", "follow_explorer",
    },
    "cc_arc4_grammar_predictable": {
        "two_productions_one_lookahead", "first_first_conflict", "conflict_evidence",
        "left_factoring_motivation", "left_factoring_transformation", "left_factoring_workshop",
        "left_recursion_appears", "direct_left_recursion", "eliminate_direct_left_recursion",
        "indirect_left_recursion", "ll1_readiness", "ll1_workshop",
    },
    "cc_arc4_prediction_table": {
        "prediction_sets_intro", "worked_example_integer", "worked_example_paren", "worked_example_epsilon",
        "one_table_cell", "build_forgelang_table", "empty_cells", "conflict_cell", "cell_evidence_inspector",
        "repair_the_grammar", "parser_ready_blueprint", "table_lab",
    },
    "cc_arc4_one_decision_lab": {
        "prediction_lens", "make_a_prediction", "inspect_evidence", "nullable_decision", "wrong_prediction",
        "prediction_trace", "expression_trace", "prediction_vs_parsing", "prediction_stress_test",
        "empty_prediction", "lab_completion",
    },
    "cc_arc4_prediction_incidents": {
        "incident_intake", "incident_missing_first", "incident_phantom_nullable", "incident_missing_follow",
        "incident_first_first", "incident_first_follow", "incident_left_recursion", "incident_left_factoring",
        "transfer_grammar", "forgelang_review", "freeze_prediction_spec",
    },
}

_MODULE_BY_COMPONENT = {
    "cc_arc4_one_token_decision": cc_arc4_one_token_decision, "cc_arc4_first_radar": cc_arc4_first_radar,
    "cc_arc4_vanishing_symbol": cc_arc4_vanishing_symbol, "cc_arc4_follow_breadcrumbs": cc_arc4_follow_breadcrumbs,
    "cc_arc4_grammar_predictable": cc_arc4_grammar_predictable, "cc_arc4_prediction_table": cc_arc4_prediction_table,
    "cc_arc4_one_decision_lab": cc_arc4_one_decision_lab, "cc_arc4_prediction_incidents": cc_arc4_prediction_incidents,
}

# Scope boundary (Part 2/74): Arc 5 parser-EXECUTION terms that must NEVER
# appear as something being TAUGHT in Arc 4 mission content. "parser" alone
# is allowed (e.g. "predictive parser", "the full parser comes later"), and
# explicit boundary-setting mentions like "without a parser stack" or "no
# parser stack" are explicitly REQUIRED by Part 3 - so a bare substring scan
# for "parser stack" would produce exactly the false positive Part 74 warns
# against. Instead this list only contains phrases that could only appear
# if the mechanism were actually being taught/implemented, never as a
# negation ("no push instruction", "pop() call", etc. never legitimately
# appear in a boundary-setting sentence).
_FORBIDDEN_LATER_ARC_TERMS = (
    "push onto the stack", "pop from the stack", "push the token", "pop the token",
    "recursive-descent parser", "recursive descent parser", "parse stack contains",
    "top of stack", "ll parser execution", "parser loop consumes", "consume the next token and",
    "shift/reduce", "reduce/reduce", "lr item", "panic mode", "synchronization token",
    "error recovery",
)

_REQUIRED_SANDBOX_IDS = {
    "cc_first_nullable_observatory", "cc_follow_explorer", "cc_ll1_grammar_workshop", "cc_predictive_table_lab",
}


def _run() -> None:
    course = load_course("compiler_construction")
    check("course mission_order contains the full 37-mission Arc 0+1+2+3+4 sequence, in order",
          [m for m in course.mission_order if m in _EXPECTED_FULL_ORDER] == _EXPECTED_FULL_ORDER, str(course.mission_order))
    check("Arc 4 missions appear strictly after all Arc 3 missions",
          course.mission_order.index("CC-4.1") > course.mission_order.index("CC-3.8"))
    check("exactly 8 Arc 4 mission IDs exist in mission_order", sum(1 for m in course.mission_order if m in _EXPECTED_ARC4_MISSION_IDS) == 8)

    all_mission_text: list[str] = []
    for mid in _EXPECTED_ARC4_MISSION_IDS:
        try:
            mission = load_mission("compiler_construction", mid)
        except Exception as e:
            check(f"{mid} loads without raising", False, str(e))
            continue
        check(f"{mid} loads without raising", True)
        check(f"{mid} has a substantial stage count (>= 11 content stages + completion)", len(mission.stages) >= 12, str(len(mission.stages)))
        check(f"{mid} ends with a completion stage", mission.stages[-1].get("type") == "completion", str(mission.stages[-1].get("type")))
        check(f"{mid} arc field says 'Arc 4'", mission.raw.get("arc", "").startswith("Arc 4"), str(mission.raw.get("arc")))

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

    # Cross-check declared dispatch tables against each component's real render() source.
    import inspect
    for component_id, expected_modes in _COMPONENT_MODE_DISPATCH.items():
        module = _MODULE_BY_COMPONENT[component_id]
        source = inspect.getsource(module.render)
        for mode in expected_modes:
            check(f"{component_id}.render's source actually mentions mode string '{mode}'",
                  f'"{mode}"' in source, "mode not found in render() source")

    # Every mode across all 8 modules is used by at least one Arc 4 mission stage
    # (sandbox-only modes are explicitly exempted below).
    _sandbox_only_modes = {"first_nullable_observatory", "follow_explorer", "ll1_workshop", "table_lab"}
    used_modes: dict[str, set[str]] = {c: set() for c in _COMPONENT_MODE_DISPATCH}
    for mid in _EXPECTED_ARC4_MISSION_IDS:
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

    # Scope boundary: no Arc 5 parser-execution terms.
    joined_text = " ".join(all_mission_text).lower()
    for term in _FORBIDDEN_LATER_ARC_TERMS:
        check(f"Arc 4 content never mentions the forbidden Arc-5 term '{term}'", term.lower() not in joined_text)

    # Required Sandbox tools registered.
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
