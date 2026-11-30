"""Content tests for Compiler Construction Arc 5: exact mission IDs/order,
required stage counts, no broken visualization references, no duplicate
stage titles, and Arc 5's scope boundary (no Arc 6 recovery/semantic/LR
material leaking in).

Run via:
    python -m components.compiler_construction.cc_arc5_content_tests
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
    cc_arc5_waiting_machine, cc_arc5_stack_reading, cc_arc5_table_to_action, cc_arc5_action_vocabulary,
    cc_arc5_one_trace, cc_arc5_tree_growth, cc_arc5_two_faces, cc_arc5_capstone,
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


_EXPECTED_ARC5_MISSION_IDS = ["CC-5.1", "CC-5.2", "CC-5.3", "CC-5.4", "CC-5.5", "CC-5.6", "CC-5.7", "CC-5.8"]

_COMPONENT_MODE_DISPATCH = {
    "cc_arc5_waiting_machine": {
        "frozen_table", "meet_operator", "unfinished_work", "find_lookahead", "build_configuration",
        "freeze_machine", "predict_next_action", "execute_one_move", "why_no_move", "mini_parser",
        "formalize_machine", "control_room_sandbox",
    },
    "cc_arc5_stack_reading": {
        "stack_anatomy", "read_the_top", "three_kinds", "terminal_at_top", "nonterminal_at_top",
        "reverse_push_puzzle", "empty_production", "watch_stack_depth", "stack_surgery",
        "catch_wrong_stack", "stack_invariant", "stack_surgery_sandbox",
    },
    "cc_arc5_table_to_action": {
        "reopen_table", "row_from_top", "column_from_lookahead", "find_the_cell", "cell_into_action",
        "same_lookahead_diff_top", "same_nt_diff_lookahead", "prediction_lens", "undefined_cell",
        "action_construction", "explain_decision", "prediction_to_action_sandbox",
    },
    "cc_arc5_action_vocabulary": {
        "meet_vocabulary", "expand_nonterminal", "watch_stack_mutate", "match_terminal",
        "watch_cursor_move", "epsilon_appears", "why_token_stayed", "chain_three",
        "parse_declaration", "parse_expression", "accept_gate",
    },
    "cc_arc5_one_trace": {
        "first_full_run", "freeze_the_trace", "predict_before_reveal", "missing_step",
        "stack_input_sync", "count_what_changes", "find_first_epsilon", "explain_table_lookup",
        "impossible_trace", "run_report", "transfer_run",
    },
    "cc_arc5_tree_growth": {
        "tree_meets_execution", "expansion_creates", "child_order_matters", "match_becomes_leaf",
        "epsilon_no_token", "frontier_follows", "source_spans", "yield_test",
        "compare_arc3_tree", "reconstruct_branch", "prove_consistent",
    },
    "cc_arc5_two_faces": {
        "meet_second_face", "nt_becomes_call", "lookahead_branch", "match_routine", "epsilon_return",
        "watch_call_stack", "table_vs_callstack", "find_divergence", "map_cell_to_branch",
        "run_both_views", "explain_equivalence", "faces_observatory_sandbox",
    },
    "cc_arc5_capstone": {
        "run_brief", "choose_input", "inspect_tokens", "predict_opening", "run_to_checkpoint",
        "reconstruct_checkpoint", "explain_epsilon", "complete_run", "inspect_tree",
        "run_sheet", "transfer_run",
    },
}

_MODULE_BY_COMPONENT = {
    "cc_arc5_waiting_machine": cc_arc5_waiting_machine, "cc_arc5_stack_reading": cc_arc5_stack_reading,
    "cc_arc5_table_to_action": cc_arc5_table_to_action, "cc_arc5_action_vocabulary": cc_arc5_action_vocabulary,
    "cc_arc5_one_trace": cc_arc5_one_trace, "cc_arc5_tree_growth": cc_arc5_tree_growth,
    "cc_arc5_two_faces": cc_arc5_two_faces, "cc_arc5_capstone": cc_arc5_capstone,
}

# Scope boundary (Parts 4/40): Arc 6+ terms that must NEVER appear as
# something being TAUGHT in Arc 5. "parser" and even "error"/"stack" alone
# are allowed (Arc 5 legitimately discusses ERROR states and stacks) - this
# list only contains phrases specific to LATER-arc mechanisms that could
# only appear if that mechanism were actually being taught.
_FORBIDDEN_LATER_ARC_TERMS = (
    "panic-mode", "panic mode recovery", "synchronization set", "phrase-level recovery",
    "symbol table", "type checking", "attribute evaluation", "three-address code",
    "intermediate representation", "control-flow graph", "register allocation",
    "code generation", "garbage collection", "shift/reduce", "reduce/reduce",
    "bottom-up parsing", "lr parsing", "lr item", "slr", "lalr",
    "liveness analysis", "semantic analysis",
)

_REQUIRED_SANDBOX_IDS = {
    "cc_parser_control_room", "cc_stack_surgery_lab", "cc_prediction_to_action_studio", "cc_parser_faces_observatory",
}


def _run() -> None:
    course = load_course("compiler_construction")
    check("course mission_order contains all 8 Arc 5 mission IDs",
          all(m in course.mission_order for m in _EXPECTED_ARC5_MISSION_IDS))
    check("Arc 5 missions appear strictly after all Arc 4 missions",
          course.mission_order.index("CC-5.1") > course.mission_order.index("CC-4.8"))
    arc5_start = course.mission_order.index("CC-5.1")
    check("Arc 5 missions are contiguous and in order",
          course.mission_order[arc5_start:arc5_start + 8] == _EXPECTED_ARC5_MISSION_IDS)

    all_mission_text: list[str] = []
    for mid in _EXPECTED_ARC5_MISSION_IDS:
        try:
            mission = load_mission("compiler_construction", mid)
        except Exception as e:
            check(f"{mid} loads without raising", False, str(e))
            continue
        check(f"{mid} loads without raising", True)
        check(f"{mid} has a substantial stage count (>= 11 content stages + completion)", len(mission.stages) >= 12, str(len(mission.stages)))
        check(f"{mid} ends with a completion stage", mission.stages[-1].get("type") == "completion", str(mission.stages[-1].get("type")))
        check(f"{mid} arc field says 'Arc 5'", mission.raw.get("arc", "").startswith("Arc 5"), str(mission.raw.get("arc")))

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

    # Every mode across all 8 modules is used by at least one Arc 5 mission stage
    # (sandbox-only modes are explicitly exempted below).
    _sandbox_only_modes = {
        "control_room_sandbox", "stack_surgery_sandbox", "prediction_to_action_sandbox", "faces_observatory_sandbox",
    }
    used_modes: dict[str, set[str]] = {c: set() for c in _COMPONENT_MODE_DISPATCH}
    for mid in _EXPECTED_ARC5_MISSION_IDS:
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

    # Scope boundary: no Arc 6+ terms.
    joined_text = " ".join(all_mission_text).lower()
    for term in _FORBIDDEN_LATER_ARC_TERMS:
        check(f"Arc 5 content never mentions the forbidden later-arc term '{term}'", term.lower() not in joined_text)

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
