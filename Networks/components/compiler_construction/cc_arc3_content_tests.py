"""Content tests for Compiler Construction Arc 3 (Part 54): exact mission
IDs/order, required stage counts, no broken visualization references, no
duplicate stage titles, and Arc 3's scope boundary (no Arc 4 parser/
semantic-analysis machinery leaking in).

Run via:
    python -m components.compiler_construction.cc_arc3_content_tests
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
    cc_arc3_token_pile, cc_arc3_grammar_workbench, cc_arc3_derivation_builder, cc_arc3_tree_explorer,
    cc_arc3_expression_wars, cc_arc3_grammar_repair, cc_arc3_ast_workshop, cc_arc3_structure_incidents,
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


_EXPECTED_ARC3_MISSION_IDS = ["CC-3.1", "CC-3.2", "CC-3.3", "CC-3.4", "CC-3.5", "CC-3.6", "CC-3.7", "CC-3.8"]
_EXPECTED_FULL_ORDER = [
    "CC-0.1", "CC-0.2", "CC-0.3", "CC-0.4", "CC-0.5", "CC-0.6",
    "CC-1.1", "CC-1.2", "CC-1.3", "CC-1.4", "CC-1.5", "CC-1.6", "CC-1.7",
    "CC-2.1", "CC-2.2", "CC-2.3", "CC-2.4", "CC-2.5", "CC-2.6", "CC-2.7", "CC-2.8",
    "CC-3.1", "CC-3.2", "CC-3.3", "CC-3.4", "CC-3.5", "CC-3.6", "CC-3.7", "CC-3.8",
]

_COMPONENT_MODE_DISPATCH = {
    "cc_arc3_token_pile": {"token_stream", "find_groups", "different_structure", "nesting_problem",
                            "why_lexer_stops", "flat_to_nested", "syntax_rule_intro", "terminal_or_structure",
                            "formalize_layer", "investigation_summary"},
    "cc_arc3_grammar_workbench": {"first_production", "terminal_vs_nonterminal", "production_anatomy",
                                   "alternatives", "start_symbol", "lists_and_recursion", "ebnf_repetition",
                                   "expression_layers", "grammar_test_bench", "freeze_draft", "grammar_studio"},
    "cc_arc3_derivation_builder": {"start_from_program", "first_expansion", "expand_statement",
                                     "build_print_skeleton", "expand_expression", "sentential_forms",
                                     "leftmost_derivation", "rightmost_derivation", "invalid_expansion",
                                     "sentence_factory_challenge", "derivation_workshop"},
    "cc_arc3_tree_explorer": {"tree_appears", "parent_child", "internal_nodes_leaves", "tree_yield",
                               "validate_tree", "break_tree", "token_tree_sync", "nested_tree", "tree_explorer",
                               "tree_construction_challenge"},
    "cc_arc3_expression_wars": {"innocent_expression", "flat_expression_grammar", "construct_tree_a",
                                 "construct_tree_b", "same_leaves_diff_trees", "name_ambiguity",
                                 "why_compiler_cares", "repair_with_precedence", "parentheses", "associativity",
                                 "expression_lab"},
    "cc_arc3_grammar_repair": {"missing_alternative", "wrong_terminal", "broken_nesting", "broken_repetition",
                                "under_generation", "over_generation", "precedence_defect", "associativity_defect",
                                "repair_and_test_loop", "syntax_contract_review"},
    "cc_arc3_ast_workshop": {"concrete_tree_explosion", "what_matters", "introduce_ast", "what_disappeared",
                              "ast_node_types", "binary_expression", "ast_construction_workshop", "source_spans",
                              "ast_inspector", "ast_construction_challenge", "ast_explorer"},
    "cc_arc3_structure_incidents": {"incident_intake", "incident_missing_structure", "incident_undergeneration",
                                      "incident_ambiguous", "incident_wrong_associativity", "incident_wrong_ast",
                                      "incident_semantic_boundary", "transfer_language",
                                      "complete_forgelang_structure", "forge_handoff"},
}

_MODULE_BY_COMPONENT = {
    "cc_arc3_token_pile": cc_arc3_token_pile, "cc_arc3_grammar_workbench": cc_arc3_grammar_workbench,
    "cc_arc3_derivation_builder": cc_arc3_derivation_builder, "cc_arc3_tree_explorer": cc_arc3_tree_explorer,
    "cc_arc3_expression_wars": cc_arc3_expression_wars, "cc_arc3_grammar_repair": cc_arc3_grammar_repair,
    "cc_arc3_ast_workshop": cc_arc3_ast_workshop, "cc_arc3_structure_incidents": cc_arc3_structure_incidents,
}

# Scope boundary (Part 3): Arc 4 parser-algorithm / semantic-analysis terms
# that must NEVER appear in Arc 3 mission content.
_FORBIDDEN_LATER_ARC_TERMS = (
    "FIRST set", "FOLLOW set", "LL(1)", "predictive parsing", "recursive descent",
    "parser stack", "LR item", "shift/reduce", "reduce/reduce", "parser generator",
    "panic mode", "symbol table", "type checking", "control-flow graph", "register allocation",
    "activation record", "name resolution",
)

_REQUIRED_SANDBOX_IDS = {"cc_grammar_studio", "cc_derivation_parse_tree_workshop", "cc_expression_structure_lab", "cc_ast_explorer"}


def _run() -> None:
    course = load_course("compiler_construction")
    check("course mission_order contains the full 29-mission Arc 0+1+2+3 sequence, in order",
          [m for m in course.mission_order if m in _EXPECTED_FULL_ORDER] == _EXPECTED_FULL_ORDER, str(course.mission_order))
    check("Arc 3 missions appear strictly after all Arc 2 missions",
          course.mission_order.index("CC-3.1") > course.mission_order.index("CC-2.8"))
    check("exactly 8 Arc 3 mission IDs exist in mission_order", sum(1 for m in course.mission_order if m in _EXPECTED_ARC3_MISSION_IDS) == 8)

    all_mission_text: list[str] = []
    for mid in _EXPECTED_ARC3_MISSION_IDS:
        try:
            mission = load_mission("compiler_construction", mid)
        except Exception as e:
            check(f"{mid} loads without raising", False, str(e))
            continue
        check(f"{mid} loads without raising", True)
        check(f"{mid} has a substantial stage count (>= 10)", len(mission.stages) >= 10, str(len(mission.stages)))
        check(f"{mid} ends with a completion stage", mission.stages[-1].get("type") == "completion", str(mission.stages[-1].get("type")))
        check(f"{mid} arc field says 'Arc 3'", mission.raw.get("arc", "").startswith("Arc 3"), str(mission.raw.get("arc")))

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

    # Every mode across all 8 modules is used by at least one Arc 3 mission stage
    # (sandbox-only modes are explicitly exempted below).
    _sandbox_only_modes = {"grammar_studio", "derivation_workshop", "expression_lab", "ast_explorer"}
    used_modes: dict[str, set[str]] = {c: set() for c in _COMPONENT_MODE_DISPATCH}
    for mid in _EXPECTED_ARC3_MISSION_IDS:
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

    # Scope boundary: no Arc 4 parser-algorithm/semantic-analysis terms.
    joined_text = " ".join(all_mission_text).lower()
    for term in _FORBIDDEN_LATER_ARC_TERMS:
        check(f"Arc 3 content never mentions the forbidden Arc-4/semantic term '{term}'", term.lower() not in joined_text)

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
