"""Arc 10 traceability: requirement -> mission/stage -> concept -> visual -> Sandbox -> model -> test; misconception -> where it is attacked; mission -> component,
concepts, visuals. Pure data; the content tests check that every referenced stage, concept, component, visual, Sandbox tool, model module and test module exists."""

from __future__ import annotations

# (id, requirement, stage ids "10.m.s", concept id, visual, sandbox tool, model module, test module)
REQUIREMENTS: tuple[tuple[str, str, tuple[str, ...], str, str, str, str, str], ...] = (
    ("R01", "why runtime storage exists", ("10.1.1", "10.1.3"), "cc10_runtime_storage", "value_location_lens", "cc_storage_mapping_bench", "cc_arc10_handoff", "cc_arc10_content_tests"),
    ("R02", "location vs value", ("10.1.2", "10.2.1", "10.2.9"), "cc10_location", "value_location_lens", "cc_storage_mapping_bench", "cc_arc10_model", "cc_arc10_answer_key_tests"),
    ("R03", "l-value and r-value", ("10.2.2", "10.2.3"), "cc10_l_value", "ir_storage_binding_map", "cc_storage_mapping_bench", "cc_arc10_resolver", "cc_arc10_answer_key_tests"),
    ("R04", "READ / WRITE resolution", ("10.1.7", "10.1.8", "10.2.4", "10.2.5"), "cc10_load_resolution", "ir_storage_binding_map", "cc_storage_mapping_bench", "cc_arc10_resolver", "cc_arc10_oracle_tests"),
    ("R05", "symbol-to-location mapping", ("10.1.5", "10.3.4", "10.8.3"), "cc10_symbol_to_location", "frame_blueprint", "cc_storage_mapping_bench", "cc_arc10_allocator", "cc_arc10_oracle_tests"),
    ("R06", "temporary-to-location mapping", ("10.1.6", "10.3.5", "10.8.4"), "cc10_temporary_storage", "frame_blueprint", "cc_frame_layout_studio", "cc_arc10_allocator", "cc_arc10_oracle_tests"),
    ("R07", "allocation policy", ("10.3.3", "10.3.9"), "cc10_canonical_layout", "slot_allocation_inspector", "cc_storage_mapping_bench", "cc_arc10_allocator", "cc_arc10_engine_tests"),
    ("R08", "frame", ("10.6.2", "10.6.5"), "cc10_program_frame", "frame_blueprint", "cc_frame_layout_studio", "cc_arc10_model", "cc_arc10_visual_tests"),
    ("R09", "scope activation", ("10.4.2", "10.4.3"), "cc10_activation", "runtime_scope_stack", "cc_scope_lifetime_lab", "cc_arc10_lifetime", "cc_arc10_oracle_tests"),
    ("R10", "lifetime", ("10.4.6", "10.4.8", "10.8.7"), "cc10_runtime_lifetime", "lifetime_timeline", "cc_scope_lifetime_lab", "cc_arc10_lifetime", "cc_arc10_oracle_tests"),
    ("R11", "shadowing", ("10.5.1", "10.5.4", "10.5.8"), "cc10_shadowing_storage", "shadowing_chamber", "cc_scope_lifetime_lab", "cc_arc10_validator", "cc_arc10_oracle_tests"),
    ("R12", "scope vs frame", ("10.4.9", "10.6.6"), "cc10_frame_vs_scope", "runtime_scope_stack", "cc_frame_layout_studio", "cc_arc10_handoff", "cc_arc10_answer_key_tests"),
    ("R13", "activation records (transfer)", ("10.6.7", "10.6.8", "10.6.9"), "cc10_activation_record", "activation_record_explorer", "cc_memory_model_workshop", "cc_arc10_fixtures", "cc_arc10_content_tests"),
    ("R14", "stack, heap, static", ("10.7.2", "10.7.3", "10.7.4"), "cc10_stack_region", "memory_region_explorer", "cc_memory_model_workshop", "cc_arc10_fixtures", "cc_arc10_answer_key_tests"),
    ("R15", "region classification", ("10.7.10", "10.7.11"), "cc10_lifetime_discipline", "memory_region_explorer", "cc_memory_model_workshop", "cc_arc10_fixtures", "cc_arc10_answer_key_tests"),
    ("R16", "storage validation", ("10.3.7", "10.5.9", "10.6.11"), "cc10_storage_invariant", "slot_allocation_inspector", "cc_storage_mapping_bench", "cc_arc10_validator", "cc_arc10_oracle_tests"),
    ("R17", "IR / storage reconciliation", ("10.8.9", "10.8.12"), "cc10_storage_verification", "storage_effect_trace", "cc_storage_mapping_bench", "cc_arc10_profile", "cc_arc10_oracle_tests"),
    ("R18", "repair", ("10.2.11", "10.3.8", "10.4.11", "10.5.10", "10.6.11", "10.7.11", "10.8.11"), "cc10_slot_collision", "slot_allocation_inspector", "cc_storage_mapping_bench", "cc_arc10_faults", "cc_arc10_assessment_integrity_tests"),
    ("R19", "persistence", ("10.1.12", "10.8.12"), "cc10_memory_layout_contract", "runtime_handoff_dossier", "cc_storage_mapping_bench", "cc_forge_state", "cc_arc10_persistence_tests"),
    ("R20", "capstone", ("10.8.1", "10.8.12"), "cc10_runtime_handoff", "runtime_handoff_dossier", "cc_storage_mapping_bench", "cc_arc10_m8_capstone", "cc_arc10_integration_tests"),
    ("R21", "Arc 11 handoff", ("10.1.1", "10.8.12"), "cc10_runtime_handoff", "runtime_handoff_dossier", "cc_storage_mapping_bench", "cc_arc10_m8_capstone", "cc_arc10_content_tests"),
    ("R22", "canonical vs valid layout", ("10.3.10", "10.2.12"), "cc10_valid_equivalent_layout", "frame_blueprint", "cc_frame_layout_studio", "cc_arc10_equivalence", "cc_arc10_equivalence_tests"),
)

# (id, misconception, stage ids, concept id, how the stage verifies it)
MISCONCEPTIONS: tuple[tuple[str, str, tuple[str, ...], str, str], ...] = (
    ("M1", "The IR already says where variables live.", ("10.1.1", "10.1.4"), "cc10_runtime_storage", "learner finds what the READ instruction does not say"),
    ("M2", "A variable is the same thing as its value.", ("10.1.2", "10.2.1", "10.2.9"), "cc10_value", "name, symbol, object, location and value are classified separately"),
    ("M3", "A location is a physical memory address.", ("10.1.4",), "cc10_address_abstraction", "F0.slot0 is identified as a logical cell"),
    ("M4", "A temporary is a variable.", ("10.3.2", "10.6.4"), "cc10_temporary_storage", "owners are sorted by kind; temporaries never occupy slots"),
    ("M5", "A label needs storage.", ("10.1.9",), "cc10_storage_object", "operands are sorted into storage and code positions"),
    ("M6", "Having a home means having a value.", ("10.2.10", "10.2.11"), "cc10_initialization_state", "a read of allocated-but-uninitialized storage is diagnosed and repaired"),
    ("M7", "Two variables can share a cell as long as the program seems to work.", ("10.1.11", "10.3.7", "10.3.8"), "cc10_slot_collision", "the replay shows the overwritten value; the collision is repaired"),
    ("M8", "A different slot number is always wrong.", ("10.3.10", "10.5.2", "10.8.3"), "cc10_valid_equivalent_layout", "renamed layouts are accepted where the contract allows and rejected when invalid"),
    ("M9", "Cells can be reused as soon as a value looks finished.", ("10.3.12",), "cc10_lifetime_discipline", "liveness is named as a deferred topic"),
    ("M10", "Scope and lifetime are the same.", ("10.4.12",), "cc10_scope_vs_lifetime", "the two are separated and their coincidence in V1 blocks is stated"),
    ("M11", "Leaving a block erases its variable.", ("10.4.7",), "cc10_inactive_storage", "inactive is distinguished from erased"),
    ("M12", "Entering a block creates a frame.", ("10.4.9", "10.6.6"), "cc10_frame_vs_scope", "frame counts are read from the model"),
    ("M13", "Shadowing overwrites the outer variable.", ("10.5.8", "10.5.9"), "cc10_shadowing_storage", "outer value is verified unchanged; the shared-cell bug shows the contrast"),
    ("M14", "Variables with one spelling are one variable.", ("10.5.1", "10.5.11"), "cc10_storage_identity", "two symbols are distinguished"),
    ("M15", "ForgeLang V1 has call frames.", ("10.6.10",), "cc10_activation_record", "V1's frame count is read from the model and calls are labelled transfer"),
    ("M16", "The stack is fast and the heap is slow.", ("10.7.9",), "cc10_stack_region", "regions are described by lifetime discipline"),
    ("M17", "ForgeLang V1 has heap allocation.", ("10.7.6", "10.7.7"), "cc10_heap_region", "V1 scenarios and transfer examples are separated"),
    ("M18", "Matching output on one run verifies a layout for every program.", ("10.8.12",), "cc10_storage_verification", "learner states the review is evidence for one program"),
    ("M19", "A read changes the variable.", ("10.2.7", "10.2.12"), "cc10_load_resolution", "loads and stores are traced"),
    ("M20", "The capstone's map is generated for the learner.", ("10.8.3", "10.8.5", "10.8.9", "10.8.10"), "cc10_runtime_handoff", "blueprint, resolutions and the seeded fault derive from the learner's own map"),
)

# mission -> (component id, required concept ids, visuals reachable from its stages)
MISSIONS = {
    "CC-10.1": ("cc_arc10_m1_home", ("cc10_runtime_storage", "cc10_storage_object", "cc10_location"), ("value_location_lens", "frame_blueprint", "ir_storage_binding_map")),
    "CC-10.2": ("cc_arc10_m2_values", ("cc10_l_value", "cc10_r_value", "cc10_load_resolution"), ("storage_effect_trace",)),
    "CC-10.3": ("cc_arc10_m3_map", ("cc10_temporary_storage", "cc10_symbol_to_location", "cc10_canonical_layout"), ("frame_blueprint", "slot_allocation_inspector")),
    "CC-10.4": ("cc_arc10_m4_scope", ("cc10_runtime_lifetime", "cc10_activation", "cc10_logical_scope_stack"), ("runtime_scope_stack",)),
    "CC-10.5": ("cc_arc10_m5_shadow", ("cc10_shadowing_storage", "cc10_storage_identity", "cc10_lifetime_interval"), ("shadowing_chamber",)),
    "CC-10.6": ("cc_arc10_m6_frame", ("cc10_program_frame", "cc10_frame_layout", "cc10_activation_record"), ("frame_blueprint", "activation_record_explorer")),
    "CC-10.7": ("cc_arc10_m7_regions", ("cc10_stack_region", "cc10_heap_region", "cc10_static_storage"), ("memory_region_explorer",)),
    "CC-10.8": ("cc_arc10_m8_capstone", ("cc10_runtime_handoff", "cc10_storage_verification", "cc10_memory_layout_contract"), ("frame_blueprint", "lifetime_timeline")),
}

VISUALS = ("value_location_lens", "ir_storage_binding_map", "frame_blueprint", "runtime_scope_stack", "lifetime_timeline", "shadowing_chamber", "slot_allocation_inspector",
           "memory_region_explorer", "activation_record_explorer", "storage_effect_trace", "runtime_handoff_dossier")

# keyed incidents filed from learner repairs: key -> category
INCIDENTS = {
    "cc10_uninitialized": "UNINITIALIZED_ACCESS", "cc10_slot_collision": "SLOT_COLLISION", "cc10_lifetime": "LIFETIME_ERROR", "cc10_shadow_collision": "SHADOWING_STORAGE_ERROR",
    "cc10_frame_layout": "FRAME_LAYOUT_ERROR", "cc10_region": "REGION_CLASSIFICATION_ERROR", "cc10_capstone_review": "CAPSTONE_RUNTIME_REVIEW",
}

SANDBOX_TOOLS = ("cc_storage_mapping_bench", "cc_scope_lifetime_lab", "cc_frame_layout_studio", "cc_memory_model_workshop")
