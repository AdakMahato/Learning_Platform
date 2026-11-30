"""Arc 9 traceability: misconception -> where it is attacked (stage), the concept that explains it, and what verifies it;
mission -> component, required concepts, visuals and incidents. Pure data; the content tests check that every referenced stage,
concept, component, visual and incident really exists."""

from __future__ import annotations

# (id, misconception, stage ids "9.m.s", concept id, how the stage verifies it)
MISCONCEPTIONS: tuple[tuple[str, str, tuple[str, ...], str, str], ...] = (
    ("M1", "The AST already says what to do step by step.", ("9.1.1", "9.1.2", "9.2.12"), "cc9_ir_vs_ast", "learner finds work the tree leaves implicit"),
    ("M2", "IR is just a shorter or optimized form of the program.", ("9.1.12", "9.7.10"), "cc9_lowering_invariant", "lowering is judged by unchanged meaning, not by length"),
    ("M3", "ForgeIR is machine code with registers and addresses.", ("9.1.5", "9.4.10"), "cc9_abstract_storage", "storage is asked about and stays abstract"),
    ("M4", "Precedence and parentheses appear as instructions.", ("9.2.4", "9.2.5"), "cc9_precedence_in_ir", "same tree built with different grouping gives different wiring"),
    ("M5", "Operand order does not matter.", ("9.2.10", "9.2.11"), "cc9_operand_order", "a swapped subtraction is repaired and the source comparison confirms it"),
    ("M6", "A temporary is a variable.", ("9.3.1", "9.3.10"), "cc9_temporary", "learner separates single-value temporaries from symbols"),
    ("M7", "A name that is no longer needed can be reused for a new value.", ("9.3.7", "9.3.8"), "cc9_temporary_reuse", "a reused temporary is diagnosed and repaired"),
    ("M8", "Any temporary that exists is the right operand.", ("9.3.6", "9.3.11", "9.7.12"), "cc9_definition_use", "wrong-temporary and undefined-temporary faults are repaired"),
    ("M9", "Two variables with the same spelling are the same symbol.", ("9.4.1", "9.4.7", "9.4.9"), "cc9_symbol_identity", "each identifier use is mapped to its declaring symbol"),
    ("M10", "Lowering must decide what a name means.", ("9.1.10", "9.4.11"), "cc9_semantic_gate", "invalid programs are blocked before lowering"),
    ("M11", "Logical operators skip their right operand in ForgeIR.", ("9.2.9",), "cc9_value_logic", "both operands are lowered and evaluated"),
    ("M12", "A label stops execution.", ("9.5.2", "9.5.6", "9.5.11"), "cc9_labels", "a missing join jump lets control run through a label"),
    ("M13", "A CJUMP's first label is the false branch.", ("9.5.5", "9.5.10"), "cc9_branch_targets", "swapped targets are structurally valid and repaired via the source comparison"),
    ("M14", "An if/else needs no jump after the then-region.", ("9.5.7", "9.5.11"), "cc9_join_point", "removing the join jump changes the printed output"),
    ("M15", "Every block ends in a jump.", ("9.6.4", "9.6.5", "9.6.12"), "cc9_terminator", "fall-through edges are built and classified"),
    ("M16", "Every instruction after a label starts a new block.", ("9.6.2", "9.6.3"), "cc9_leader", "leaders are chosen and the blocks they produce are derived"),
    ("M17", "An unreachable block makes IR invalid.", ("9.6.9",), "cc9_unreachable_block", "validator verdict for an unreachable block is predicted"),
    ("M18", "A CFG is a grammar.", ("9.6.1", "9.6.12"), "cc9_control_flow_graph", "learner classifies the CFG's edges as control transfers"),
    ("M19", "ForgeLang has loops because the IR can loop.", ("9.6.10",), "cc9_cyclic_cfg", "a cyclic transfer example is labelled as not a ForgeLang feature"),
    ("M20", "Matching output proves the IR is correct.", ("9.7.10", "9.7.11", "9.8.12"), "cc9_semantic_preservation", "learner states agreement is evidence for one program only"),
    ("M21", "A valid IR unit is a correct IR unit.", ("9.5.10", "9.5.11", "9.7.11"), "cc9_structural_vs_semantic_fault", "swapped targets are valid but wrong"),
    ("M22", "Names come from a global counter.", ("9.7.6",), "cc9_fresh_temporary", "learner predicts names of independently lowered programs"),
    ("M24", "Any rearrangement of instructions that prints the same thing is an equivalent program.", ("9.5.10", "9.5.11", "9.8.12"), "cc9_structural_vs_semantic_fault", "deleting the faulty branch reconciles on this input but does not complete the repair"),
    ("M25", "Only one instruction order can ever be correct.", ("9.8.5", "9.8.6", "9.8.7", "9.8.8"), "cc9_definition_use", "independent declarations and reads may be ordered differently; dependent ones may not"),
    ("M23", "The capstone's answer is generated for the learner.", ("9.8.9", "9.8.10", "9.8.11"), "cc9_ir_review", "leaders, blocks and edges are derived from the learner's own unit"),
)

# mission -> (component id, required concept ids, visuals reachable from its stages)
MISSIONS = {
    "CC-9.1": ("cc_arc9_m1_gap", ("cc9_forgeir", "cc9_semantic_gate", "cc9_instruction_provenance"), ("instruction_inspector", "expression_lowering_tree", "pipeline_lens")),
    "CC-9.2": ("cc_arc9_m2_expressions", ("cc9_expression_lowering", "cc9_post_order_emission", "cc9_operand_order"), ("expression_lowering_tree",)),
    "CC-9.3": ("cc_arc9_m3_temporaries", ("cc9_temporary", "cc9_temporary_ledger", "cc9_definition_use"), ("temporary_ledger", "value_provenance_map")),
    "CC-9.4": ("cc_arc9_m4_symbols", ("cc9_symbol_identity", "cc9_abstract_storage", "cc9_read_write"), ("symbol_operand_lens",)),
    "CC-9.5": ("cc_arc9_m5_control", ("cc9_labels", "cc9_conditional_branch", "cc9_join_point"), ("branch_lowering_view", "label_jump_map")),
    "CC-9.6": ("cc_arc9_m6_flow", ("cc9_basic_block", "cc9_leader", "cc9_control_flow_graph"), ("basic_block_builder", "cfg_explorer")),
    "CC-9.7": ("cc_arc9_m7_pipeline", ("cc9_verification_ladder", "cc9_ir_validator", "cc9_semantic_preservation"), ("value_provenance_map", "trace_dossier")),
    "CC-9.8": ("cc_arc9_m8_capstone", ("cc9_ir_contract", "cc9_ir_review", "cc9_semantic_preservation"), ()),
}

# the eleven signature visuals (module function names in cc_arc9_ir_visuals)
VISUALS = ("pipeline_lens", "expression_lowering_tree", "temporary_ledger", "instruction_inspector", "symbol_operand_lens", "value_provenance_map",
           "branch_lowering_view", "label_jump_map", "basic_block_builder", "cfg_explorer", "trace_dossier")

# keyed incidents filed from learner repairs: key -> category
INCIDENTS = {
    "cc9_operand_order": "IR_RULE_ERROR", "cc9_expr_undefined": "VALIDATION_ERROR", "cc9_temp_reuse": "TEMPORARY_ERROR", "cc9_undefined_print": "TEMPORARY_ERROR",
    "cc9_wrong_symbol": "OPERAND_ERROR", "cc9_swapped_targets": "CONTROL_FLOW_ERROR", "cc9_missing_join": "SEMANTIC_DRIFT", "cc9_wrong_temp": "TEMPORARY_ERROR",
    "cc9_cfg_edges": "CFG_ERROR", "cc9_capstone_review": "CAPSTONE_IR_REVIEW",
}

SANDBOX_TOOLS = ("cc_forgeir_construction_bench", "cc_expression_lowering_lab", "cc_branch_label_studio", "cc_cfg_workshop")
