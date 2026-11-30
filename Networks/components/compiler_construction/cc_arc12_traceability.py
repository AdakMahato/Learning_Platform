"""Arc 12 traceability: syllabus requirement -> mission -> stages -> concepts -> visual -> assessment -> misconception targeted. Metadata only; the content tests check every reference
against the real missions, concepts, visuals and incident keys."""

from __future__ import annotations

SANDBOX_TOOLS = ("cc_optimization_workbench", "cc_rule_lab", "cc_equivalence_cost_lab", "cc_optimization_failure_lab")

VISUALS = ("ir_diff_view", "opportunity_lens", "transformation_animator", "cost_panel", "behavior_lens", "trace_delta_view", "cfg_diff_view", "preconditions_inspector", "counterexample_explorer",
           "pipeline_view", "review_dossier")

# mission id -> (component module, required concept ids, visuals the mission module uses)
MISSIONS: dict[str, tuple[str, tuple[str, ...], tuple[str, ...]]] = {
    "CC-12.1": ("cc_arc12_m1_redundant_workbench", ("cc12_compiler_optimization", "cc12_optimization_candidate", "cc12_static_cost", "cc12_baseline_vs_candidate"), ("opportunity_lens", "ir_diff_view", "behavior_lens", "cost_panel")),
    "CC-12.2": ("cc_arc12_m2_compute_before_runtime", ("cc12_constant_folding", "cc12_precondition", "cc12_runtime_fault_preservation"), ("ir_diff_view", "preconditions_inspector", "trace_delta_view", "behavior_lens", "cost_panel")),
    "CC-12.3": ("cc_arc12_m3_pass_the_value_along", ("cc12_constant_propagation", "cc12_copy_propagation", "cc12_counterexample", "cc12_local_knowledge"), ("preconditions_inspector", "pipeline_view")),
    "CC-12.4": ("cc_arc12_m4_simplify_without_lying", ("cc12_algebraic_simplification", "cc12_semantic_precondition", "cc12_rule_classification"), ("preconditions_inspector", "ir_diff_view", "behavior_lens", "pipeline_view")),
    "CC-12.5": ("cc_arc12_m5_collapse_the_path", ("cc12_branch_simplification", "cc12_redundant_jump", "cc9_unreachable_block"), ("cfg_diff_view", "trace_delta_view", "preconditions_inspector")),
    "CC-12.6": ("cc_arc12_m6_when_optimization_goes_wrong", ("cc12_optimization_debugging", "cc12_stale_candidate", "cc12_transformation_provenance"), ("ir_diff_view", "trace_delta_view", "preconditions_inspector", "behavior_lens")),
    "CC-12.7": ("cc_arc12_m7_build_the_optimizer", ("cc12_optimization_pipeline", "cc12_pass_order", "cc12_idempotence"), ("pipeline_view", "opportunity_lens", "preconditions_inspector", "behavior_lens", "cost_panel")),
    "CC-12.8": ("cc_arc12_m8_capstone", ("cc12_optimization_review", "cc12_source_to_optimized_ir", "cc12_before_after_execution"), ("ir_diff_view", "cost_panel", "preconditions_inspector", "behavior_lens", "trace_delta_view", "review_dossier", "pipeline_view")),
}

# keyed incidents a learner's VERIFIED work can file (the capstone files one per case: `cc12_capstone_<case id>`; Mission 12.6 files `cc12_incident_<kind>`)
INCIDENTS = {"cc12_incident_stale_propagation": "UNSAFE_PROPAGATION"}
CAPSTONE_INCIDENT_PREFIX = "cc12_capstone_"
CAPSTONE_CATEGORY = "OPTIMIZATION_CAPSTONE_REVIEW"

# the twenty misconceptions: (id, the false claim, stages that attack it, concept id, how the stage verifies it)
MISCONCEPTIONS: tuple[tuple[str, str, tuple[str, ...], str, str], ...] = (
    ("M1", "Optimization means shorter code.", ("12.1.12", "12.7.10"), "cc12_optimization_benefit", "the learner reports the benefit with a metric and sees a safe rewrite that is not beneficial"),
    ("M2", "Every shorter IR is better.", ("12.2.7", "12.6.2"), "cc12_unsafe_transformation", "the learner meets a shorter candidate the optimizer rejects"),
    ("M3", "Correct code cannot be optimized.", ("12.1.1",), "cc12_compiler_optimization", "the learner finds unnecessary work in a correct program"),
    ("M4", "Every mathematical identity is compiler-safe.", ("12.4.1", "12.4.5"), "cc12_algebraic_simplification", "the learner runs the identity on a boolean and on a zero divisor"),
    ("M5", "Valid IR means a valid optimization.", ("12.6.8", "12.7.6"), "cc12_optimization_validation", "the learner meets a valid-IR candidate whose behavior differs"),
    ("M6", "Matching output alone proves equivalence.", ("12.4.8", "12.2.10", "12.8.7"), "cc12_observable_behavior", "the learner sees an unsafe rewrite whose output matches and a final-state difference with equal output"),
    ("M7", "Different traces prove incorrectness.", ("12.1.10", "12.2.9"), "cc12_representation_equality", "the learner sees equivalent behavior with a different trace"),
    ("M8", "Optimized traces should look identical.", ("12.1.9", "12.5.10"), "cc12_representation_equality", "the learner compares traces that must differ"),
    ("M9", "A value that looks fixed is automatically constant.", ("12.3.3",), "cc12_constant_propagation", "the learner classifies reads as known or not known here"),
    ("M10", "Any constant can be propagated anywhere.", ("12.3.3", "12.3.7"), "cc12_local_knowledge", "the learner sees a label end what the optimizer knows"),
    ("M11", "Propagation is safe across writes.", ("12.3.4", "12.3.7", "12.3.8"), "cc12_constant_propagation", "the learner finds the intervening write"),
    ("M12", "Shadowed symbols are interchangeable.", ("12.3.12",), "cc12_copy_propagation", "the learner answers that identity and location, not spelling, decide"),
    ("M13", "One branch can be deleted because it seems unnecessary.", ("12.5.12", "12.5.6"), "cc12_branch_simplification", "the learner separates a decided branch from an untaken one"),
    ("M14", "A block not executed once is unreachable.", ("12.5.6", "12.5.12"), "cc9_unreachable_block", "the learner finds an untaken block that is statically reachable"),
    ("M15", "Every apparently dead block can be deleted.", ("12.5.8", "12.5.9"), "cc12_unsafe_transformation", "the learner deletes a reachable block and sees the invalid IR"),
    ("M16", "Optimization may ignore runtime faults.", ("12.2.7", "12.4.8"), "cc12_runtime_fault_preservation", "the learner folds a division by zero and sees the fault disappear"),
    ("M17", "Rules do not need preconditions.", ("12.3.7", "12.4.12", "12.8.5"), "cc12_precondition", "the learner checks preconditions and meets rewrites that fail them"),
    ("M18", "A transformation can be accepted before verification.", ("12.7.11", "12.6.11", "12.8.11"), "cc12_optimization_pipeline", "the learner accepts or rejects candidates only from the comparison"),
    ("M19", "IR instruction count equals real CPU speed.", ("12.1.11", "12.5.11"), "cc12_cost_model", "the learner answers that the cost model is abstract and sees static versus dynamic differ"),
    ("M20", "Optimization is just text rewriting.", ("12.7.1", "12.2.12"), "cc12_transformation", "the learner performs the whole process: match, check, transform, validate, execute, compare, measure"),
)

# syllabus requirement -> (mission, concept id, visual, assessment)
REQUIREMENTS = (
    ("correct versus necessary; candidate, transformation, baseline, abstract cost", "CC-12.1", "cc12_compiler_optimization", "ir_diff_view", "workbench_task 12.1.7"),
    ("constant folding with the language's own semantics; unsafe fold", "CC-12.2", "cc12_constant_folding", "preconditions_inspector", "workbench_task 12.2.8 + edit_task 12.2.11"),
    ("constant and bounded local copy propagation; unsafe propagation", "CC-12.3", "cc12_constant_propagation", "counterexample_explorer", "workbench_task 12.3.8 + counterexample_task 12.3.11"),
    ("algebraic simplification justified by semantics", "CC-12.4", "cc12_algebraic_simplification", "preconditions_inspector", "grid_task 12.4.9"),
    ("branch simplification, unreachable-block elimination, redundant jumps", "CC-12.5", "cc12_branch_simplification", "cfg_diff_view", "workbench_task 12.5.7 + edit_task 12.5.9"),
    ("optimizer debugging, counterexamples, repair, staleness", "CC-12.6", "cc12_optimization_debugging", "trace_delta_view", "edit_task 12.6.9 + incident 12.6.12"),
    ("the whole bounded pipeline with provenance and pass order", "CC-12.7", "cc12_optimization_pipeline", "pipeline_view", "grid_task 12.7.11 + pass_order_task 12.7.12"),
    ("an independent optimization review", "CC-12.8", "cc12_optimization_review", "review_dossier", "edit_task 12.8.10 + dossier 12.8.12"),
)
