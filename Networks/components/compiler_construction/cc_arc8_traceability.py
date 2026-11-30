"""Arc 8 traceability: misconception -> where it is attacked (stage), the concept that explains it, and what
verifies it. Pure data; the content tests check that every referenced stage, concept and mode really exists."""

from __future__ import annotations

# (id, misconception, stage ids "8.m.s", concept id, how the stage verifies it)
MISCONCEPTIONS: tuple[tuple[str, str, tuple[str, ...], str, str], ...] = (
    ("M1", "The AST already contains the semantic facts.", ("8.1.1", "8.1.5", "8.2.1"), "cc8_ast_vs_attribute", "learner separates written syntax from derived facts"),
    ("M2", "An attribute definition and an attribute instance are the same thing.", ("8.1.4", "8.2.2", "8.2.8"), "cc8_attribute_instance", "instance counts derived from the tree"),
    ("M3", "An AST node is an attribute instance.", ("8.2.6", "8.5.1", "8.5.2"), "cc8_ast_vs_attribute", "learner selects which node.attribute pairs exist"),
    ("M4", "Information only flows from children to parents.", ("8.1.9", "8.4.1", "8.4.2"), "cc8_inherited_attribute", "edge directions classified from real edges"),
    ("M5", "Information only flows from parents to children.", ("8.1.9", "8.3.1", "8.3.5"), "cc8_synthesized_attribute", "child-to-parent dependency graph built"),
    ("M6", "expected_type is the actual type of the expression.", ("8.4.10", "8.5.7"), "cc8_expected_type", "prediction: expected vs actual type on an ill-typed assignment"),
    ("M7", "Dependency edges are the same as AST edges.", ("8.5.1", "8.5.10"), "cc8_ast_vs_dependency_graph", "edges classified as following or not following the tree"),
    ("M8", "A rule says when it is evaluated.", ("8.6.10", "8.7.3"), "cc8_declarative_rule", "count of valid schedules; any valid order accepted"),
    ("M9", "There is exactly one correct evaluation order.", ("8.3.7", "8.7.3", "8.8.8"), "cc8_evaluation_order_not_unique", "alternate valid topological orders are accepted by the engine's validator"),
    ("M10", "Blocked means cyclic.", ("8.5.8", "8.7.6", "8.7.7"), "cc8_blocked_vs_cyclic", "a missing edge blocks without a cycle; the learner says which"),
    ("M11", "A missing dependency and a cycle are the same failure.", ("8.7.7", "8.7.9"), "cc8_missing_dependency", "cycle count reported by the engine for each damaged graph"),
    ("M12", "An S-attributed definition cannot have a cycle.", ("8.3.10", "8.6.11"), "cc8_class_vs_acyclicity", "six toy rule sets cover every class/cyclicity combination"),
    ("M13", "An acyclic dependency graph is automatically L-attributed.", ("8.3.10", "8.6.11"), "cc8_l_attributed", "classifier evidence names the violating rule"),
    ("M14", "Inner declarations are still visible after a block.", ("8.4.3", "8.4.8"), "cc8_block_exit", "environments at block end and after the block compared"),
    ("M15", "Declaration order does not matter for lookup.", ("8.4.6", "8.4.7"), "cc8_source_order_flow", "swapped-source re-analysis"),
    ("M16", "Shadowing overwrites the outer variable.", ("8.4.9",), "cc8_environment_attribute", "binding of each use predicted from the flowing environment"),
    ("M17", "Changing one rule only affects the attribute it defines.", ("8.7.11",), "cc8_staleness", "stale set compared with the engine's transitive closure"),
    ("M18", "If evaluation finishes, the rules are correct.", ("8.7.12", "8.8.10", "8.8.11"), "cc8_arc7_crosscheck", "damaged rule set completes yet disagrees with Arc 7"),
    ("M19", "Arc 8 simply copies Arc 7's answers.", ("8.8.1", "8.8.10"), "cc8_arc7_crosscheck", "learner states Arc 7 is only a comparison oracle"),
    ("M20", "A rule is code the learner has to write.", ("8.6.3", "8.6.4", "8.6.9"), "cc8_semantic_rule", "rules are assembled from structured choices and judged by behaviour"),
)

# mission -> (component id, required concept ids)
MISSIONS = {
    "CC-8.1": ("cc_arc8_m1_missing_context", ("cc8_attribute", "cc8_attribute_instance", "cc8_information_flow")),
    "CC-8.2": ("cc_arc8_m2_attributes", ("cc8_attribute_definition", "cc8_provenance", "cc8_attribute_status")),
    "CC-8.3": ("cc_arc8_m3_facts_up", ("cc8_synthesized_attribute", "cc8_s_attributed", "cc8_topological_order")),
    "CC-8.4": ("cc_arc8_m4_facts_down", ("cc8_inherited_attribute", "cc8_env_in", "cc8_expected_type")),
    "CC-8.5": ("cc_arc8_m5_dependency_graph", ("cc8_dependency_graph", "cc8_dependency_edge", "cc8_missing_dependency")),
    "CC-8.6": ("cc8_unused", ("cc8_semantic_rule", "cc8_rule_set", "cc8_l_attributed")),
    "CC-8.7": ("cc_arc8_m7_run_repair", ("cc8_evaluation_queue", "cc8_dependency_cycle", "cc8_staleness")),
    "CC-8.8": ("cc_arc8_m8_capstone", ("cc8_information_flow_blueprint", "cc8_arc7_crosscheck", "cc8_rule_repair")),
}
MISSIONS["CC-8.6"] = ("cc_arc8_m6_rules", MISSIONS["CC-8.6"][1])
