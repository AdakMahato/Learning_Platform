"""Arc 7 traceability (Part 91): course-scoped METADATA mapping each
syllabus requirement and each misconception to the concrete mission stage,
concept and visual that address it. Pure data - `cc_arc7_content_tests.py`
verifies every reference resolves against the real mission YAML, the real
concept registry and the real visualization registry, so this table can
never silently drift from the implementation.

Stage references are `(mission id, stage mode)`; the mode names are the
`config.mode` values in `courses/compiler_construction/missions/CC-7.*.yaml`.
"""

from __future__ import annotations

KIND_PREDICTION = "prediction"
KIND_BREAK_REPAIR = "break/repair"
KIND_DIAGNOSTIC = "diagnostic comparison"
KIND_TRANSFER = "transfer case"

# (id, misconception, [(kind, mission, mode), ...])
MISCONCEPTIONS: tuple[tuple[int, str, tuple[tuple[str, str, str], ...]], ...] = (
    (1, "Same spelling means the same variable.",
     ((KIND_PREDICTION, "CC-7.1", "suspicious_program"), (KIND_PREDICTION, "CC-7.2", "stable_identity"))),
    (2, "An inner scope destroys the outer declaration.",
     ((KIND_PREDICTION, "CC-7.1", "shadowing_experiment"), (KIND_PREDICTION, "CC-7.3", "shadow_outer"))),
    (3, "A symbol table is merely a dictionary.",
     ((KIND_DIAGNOSTIC, "CC-7.2", "what_belongs"), (KIND_DIAGNOSTIC, "CC-7.2", "what_went_wrong"))),
    (4, "Parsing means semantic correctness.",
     ((KIND_DIAGNOSTIC, "CC-7.5", "syntax_or_semantics"), (KIND_PREDICTION, "CC-7.4", "same_shape"), (KIND_DIAGNOSTIC, "CC-7.8", "briefing"))),
    (5, "All operations can implicitly convert types.",
     ((KIND_DIAGNOSTIC, "CC-7.5", "initializer_mismatch"), (KIND_PREDICTION, "CC-7.4", "condition_test"), (KIND_DIAGNOSTIC, "CC-7.5", "invalid_condition"))),
    (6, "Expression types exist only for variables.",
     ((KIND_DIAGNOSTIC, "CC-7.4", "type_the_literals"), (KIND_DIAGNOSTIC, "CC-7.4", "complete_derivation"))),
    (7, "Equality and ordering are interchangeable.",
     ((KIND_DIAGNOSTIC, "CC-7.4", "equality_test"), (KIND_DIAGNOSTIC, "CC-7.4", "relational_test"))),
    (8, "The same name always means the same symbol.",
     ((KIND_PREDICTION, "CC-7.1", "who_owns_this_x"), (KIND_DIAGNOSTIC, "CC-7.6", "resolve_shadowed"))),
    (9, "The analyzer should invent a likely intended type.",
     ((KIND_DIAGNOSTIC, "CC-7.5", "unresolved_identifier"), (KIND_DIAGNOSTIC, "CC-7.5", "fact_vs_suggestion"), (KIND_DIAGNOSTIC, "CC-7.7", "whole_audit"))),
    (10, "Every downstream consequence deserves its own primary error.",
     ((KIND_DIAGNOSTIC, "CC-7.5", "mixed_error_case"), (KIND_DIAGNOSTIC, "CC-7.7", "inspect_dependencies"), (KIND_TRANSFER, "CC-7.8", "locate_violations"))),
    (11, "Duplicate declaration and shadowing are the same thing.",
     ((KIND_DIAGNOSTIC, "CC-7.2", "what_went_wrong"), (KIND_PREDICTION, "CC-7.2", "duplicate_detection"), (KIND_DIAGNOSTIC, "CC-7.5", "duplicate_declaration"))),
    (12, "Scope is only a syntactic block, not a semantic boundary.",
     ((KIND_DIAGNOSTIC, "CC-7.3", "tree_and_stack"), (KIND_PREDICTION, "CC-7.3", "leave_inner_scope"), (KIND_BREAK_REPAIR, "CC-7.3", "scope_leak_challenge"))),
    (13, "Declaration visibility is independent of source order.",
     ((KIND_PREDICTION, "CC-7.3", "shadow_outer"), (KIND_PREDICTION, "CC-7.6", "source_order"), (KIND_DIAGNOSTIC, "CC-7.2", "visibility"))),
    (14, "The AST itself is the final meaning.",
     ((KIND_PREDICTION, "CC-7.7", "meaning_is_missing"), (KIND_DIAGNOSTIC, "CC-7.1", "see_the_ast"), (KIND_DIAGNOSTIC, "CC-7.8", "briefing"))),
)

# (syllabus requirement, [(mission, mode)], [concept slugs], visual)
REQUIREMENTS: tuple[tuple[str, tuple[tuple[str, str], ...], tuple[str, ...], str], ...] = (
    ("syntax versus semantics", (("CC-7.5", "syntax_or_semantics"), ("CC-7.8", "briefing")), ("syntax_vs_semantics", "semantic_error"), "semantic_pass_timeline"),
    ("name occurrences, declarations, uses", (("CC-7.1", "find_every_name"), ("CC-7.1", "declaration_or_use")), ("name_occurrence", "declaration", "use_site", "identifier"), "binding_lens"),
    ("symbols and symbol identity", (("CC-7.1", "make_first_symbol"), ("CC-7.2", "stable_identity")), ("symbol", "symbol_identity"), "symbol_table"),
    ("bindings", (("CC-7.1", "bind_a_use"), ("CC-7.6", "reconstruct_edges")), ("binding",), "binding_lens"),
    ("symbol tables", (("CC-7.2", "multiple_names"), ("CC-7.2", "ledger_checkpoint")), ("symbol_table", "symbol_table_entry"), "symbol_table"),
    ("lexical scope, scope stack, scope tree, parent scope", (("CC-7.3", "nested_blocks"), ("CC-7.3", "tree_and_stack")), ("scope", "lexical_scope", "scope_stack", "scope_tree", "parent_scope"), "scope_tree"),
    ("shadowing and duplicate declarations", (("CC-7.1", "shadowing_experiment"), ("CC-7.2", "duplicate_detection")), ("shadowing", "duplicate_declaration"), "shadowing_chamber"),
    ("declaration visibility and declaration-before-use", (("CC-7.2", "visibility"), ("CC-7.6", "source_order")), ("declaration_visibility", "source_order_visibility"), "scope_stack"),
    ("name lookup", (("CC-7.1", "nearest_visible"), ("CC-7.2", "lookup")), ("lookup",), "scope_stack"),
    ("static typing: int and bool", (("CC-7.4", "meet_int"), ("CC-7.4", "meet_bool")), ("type", "primitive_type", "int_type", "bool_type"), "type_rule_matrix"),
    ("expression types and operator signatures", (("CC-7.4", "complete_derivation"), ("CC-7.4", "build_rule_matrix")), ("expression_type", "operator_signature"), "expression_type_inspector"),
    ("arithmetic / relational / equality / Boolean typing", (("CC-7.4", "arithmetic_test"), ("CC-7.4", "relational_test"), ("CC-7.4", "equality_test"), ("CC-7.4", "boolean_test")),
     ("arithmetic_typing", "relational_typing", "equality_typing", "boolean_typing"), "type_rule_matrix"),
    ("assignment compatibility and contextual constraints", (("CC-7.5", "initializer_mismatch"), ("CC-7.4", "condition_test")), ("type_compatibility", "contextual_typing"), "diagnostic_radar"),
    ("semantic diagnostics, source spans, expected vs actual", (("CC-7.5", "find_the_span"), ("CC-7.5", "expected_vs_actual")),
     ("expected_type", "actual_type", "source_span_diagnostic", "diagnostic_evidence"), "diagnostic_radar"),
    ("controlled cascade behavior", (("CC-7.5", "mixed_error_case"), ("CC-7.7", "inspect_dependencies")), ("cascading_error",), "diagnostic_radar"),
    ("semantic passes and the semantic model", (("CC-7.7", "meaning_is_missing"), ("CC-7.7", "build_scopes"), ("CC-7.7", "collect_diagnostics")), ("semantic_pass", "semantic_model", "name_resolution"), "semantic_pass_timeline"),
    ("cross-reference / whole-program resolution", (("CC-7.6", "open_graph"), ("CC-7.6", "verified_binding_map")), ("name_resolution", "binding"), "cross_reference_graph"),
    ("semantic debugging and repair", (("CC-7.3", "scope_leak_challenge"), ("CC-7.7", "repair_one"), ("CC-7.8", "repair_one")), ("diagnostic_evidence",), "meaning_map"),
    ("semantic review (capstone)", (("CC-7.8", "final_review"),), ("semantic_model", "diagnostic_evidence"), "meaning_map"),
)

VISUALS: tuple[str, ...] = (
    "binding_lens", "symbol_table", "scope_tree", "scope_stack", "shadowing_chamber", "type_rule_matrix",
    "expression_type_inspector", "diagnostic_radar", "cross_reference_graph", "semantic_pass_timeline", "meaning_map",
)
