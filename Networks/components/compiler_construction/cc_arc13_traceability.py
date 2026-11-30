"""Arc 13 traceability: syllabus requirement -> mission -> stages -> concepts -> visual -> assessment -> misconception targeted. Metadata only; the content tests check every reference against the
real missions, concepts, visuals and incident keys."""

from __future__ import annotations

SANDBOX_TOOLS = ("cc_dataflow_workbench", "cc_use_def_explorer", "cc_liveness_studio", "cc_worklist_fixed_point_lab")

VISUALS = ("program_fact_map", "defuse_ledger", "reaching_flow", "gen_kill_lens", "live_value_radar", "merge_junction_view", "direction_compass", "worklist_conveyor", "fixed_point_timeline",
           "analysis_bridge", "review_dossier")

# mission id -> (component module, required concept ids, visuals the mission module uses)
MISSIONS: dict[str, tuple[str, tuple[str, ...], tuple[str, ...]]] = {
    "CC-13.1": ("cc_arc13_m1_missing_information", ("cc13_program_analysis", "cc13_analysis_fact", "cc13_variable_definition", "cc13_variable_use", "cc13_definition_identity"), ("defuse_ledger", "program_fact_map", "reaching_flow", "worklist_conveyor")),
    "CC-13.2": ("cc_arc13_m2_who_could_have_written", ("cc13_reaching_definitions", "cc13_gen_set", "cc13_kill_set", "cc13_reaching_definition_set", "cc13_forward_analysis"), ("defuse_ledger", "gen_kill_lens", "merge_junction_view", "reaching_flow", "program_fact_map")),
    "CC-13.3": ("cc_arc13_m3_what_still_needed", ("cc13_liveness", "cc13_live_in", "cc13_live_out", "cc13_use_set", "cc13_def_set", "cc13_backward_analysis"), ("direction_compass", "live_value_radar", "merge_junction_view", "gen_kill_lens")),
    "CC-13.4": ("cc_arc13_m4_when_paths_meet", ("cc13_merge_operator", "cc13_may_analysis", "cc13_must_analysis", "cc13_conservative_analysis", "cc13_analysis_precision"), ("merge_junction_view", "program_fact_map")),
    "CC-13.5": ("cc_arc13_m5_how_facts_travel", ("cc13_transfer_function", "cc13_boundary_condition", "cc13_analysis_initialization", "cc13_dataflow_equation", "cc13_dataflow_analysis"), ("direction_compass", "gen_kill_lens", "live_value_radar", "program_fact_map", "reaching_flow")),
    "CC-13.6": ("cc_arc13_m6_worklist_machine", ("cc13_worklist", "cc13_iterative_analysis", "cc13_analysis_iteration", "cc13_fixed_point", "cc13_convergence"), ("worklist_conveyor", "fixed_point_timeline", "reaching_flow", "program_fact_map")),
    "CC-13.7": ("cc_arc13_m7_analysis_becomes_optimization", ("cc13_analysis_guided_optimization", "cc13_dead_value", "cc13_stale_analysis", "cc13_analysis_validation"), ("analysis_bridge",)),
    "CC-13.8": ("cc_arc13_m8_capstone", ("cc13_analysis_review", "cc13_analysis_debugging", "cc13_analysis_validation"), ("defuse_ledger", "program_fact_map", "review_dossier", "analysis_bridge")),
}

# keyed incidents a learner's VERIFIED work can file (the capstone files one per case: `cc13_capstone_<case id>`)
INCIDENTS = {"cc13_incident_missing_kill": "GEN_KILL_ERROR", "cc13_incident_wrong_merge": "MERGE_OPERATOR_ERROR", "cc13_incident_wrong_transfer": "GEN_KILL_ERROR", "cc13_incident_worklist": "WORKLIST_ERROR"}
CAPSTONE_INCIDENT_PREFIX = "cc13_capstone_"
CAPSTONE_CATEGORY = "ANALYSIS_CAPSTONE_REVIEW"

# the twenty misconceptions: (id, the false claim, stages that attack it, concept id, how the stage verifies it)
MISCONCEPTIONS: tuple[tuple[str, str, tuple[str, ...], str, str], ...] = (
    ("M1", "Static analysis is just execution without output.", ("13.1.8", "13.4.3"), "cc13_static_analysis", "the learner sees a fact that covers a path no run took"),
    ("M2", "One runtime path tells us all possible paths.", ("13.1.2", "13.1.8"), "cc13_analysis_fact", "the learner finds a different supplying definition on each path and sees the same graph with a different run"),
    ("M3", "One definition must reach a merge.", ("13.2.3", "13.2.8"), "cc13_reaching_definition_set", "the learner keeps both definitions across a branch and unions at a join"),
    ("M4", "Reaching definitions tell us exactly what executed.", ("13.1.8", "13.2.3"), "cc13_reaching_definitions", "the learner compares the analysis's set with one run's set"),
    ("M5", "GEN means a definition always survives.", ("13.2.9", "13.5.6"), "cc13_gen_set", "the learner sees a generated definition removed by a later block"),
    ("M6", "KILL means a variable disappears.", ("13.2.6",), "cc13_kill_set", "the learner answers that KILL removes OTHER definitions, not the variable"),
    ("M7", "Liveness means a value was already used.", ("13.3.1", "13.3.12"), "cc13_liveness", "the learner answers that liveness looks only at the future"),
    ("M8", "Dead value means its instruction can always be deleted.", ("13.3.4", "13.7.7"), "cc13_dead_value", "the learner sees a store nothing reads whose final value is observable"),
    ("M9", "All dataflow analyses are forward.", ("13.3.3", "13.5.1"), "cc13_backward_analysis", "the learner chooses the direction from the question"),
    ("M10", "All dataflow analyses are backward.", ("13.5.1",), "cc13_forward_analysis", "the learner chooses the direction from the question"),
    ("M11", "Every merge uses union.", ("13.4.5", "13.4.6"), "cc13_merge_operator", "the learner builds a MUST set by intersection and chooses the operator from the question"),
    ("M12", "MAY means definitely true.", ("13.4.3", "13.4.4"), "cc13_may_analysis", "the learner separates 'on some path' from 'on every path'"),
    ("M13", "MUST means possibly true.", ("13.4.5",), "cc13_must_analysis", "the learner builds the MUST set and compares it with MAY"),
    ("M14", "One CFG pass always gives the final answer.", ("13.1.11", "13.6.1"), "cc13_iterative_analysis", "the learner runs one real pass on a cycle and compares it with the fixed point"),
    ("M15", "Cyclic CFGs make analysis impossible.", ("13.6.10", "13.6.12"), "cc13_convergence", "the learner operates a real cyclic analysis to convergence"),
    ("M16", "Repeating analysis is unnecessary.", ("13.6.8", "13.6.9"), "cc13_analysis_iteration", "the learner counts the iterations a cycle needs"),
    ("M17", "Fixed point means program termination.", ("13.6.10",), "cc13_fixed_point", "the learner sees an analysis converge on a program the machine never finishes"),
    ("M18", "Correct analysis proves every optimization opportunity.", ("13.7.5", "13.8.8"), "cc13_analysis_guided_optimization", "the learner sees a correct analysis supporting some decisions and not others, and a correct analysis with a wrong transformation"),
    ("M19", "Unknown or conservative means the analysis is wrong.", ("13.4.10", "13.4.11"), "cc13_conservative_analysis", "the learner meets a cautious analysis that is safe but imprecise"),
    ("M20", "Static facts are concrete runtime values.", ("13.1.3", "13.1.8"), "cc13_analysis_fact", "the learner answers that a fact names a definition, not a number"),
)

# syllabus requirement -> (mission, concept id, visual, assessment)
REQUIREMENTS = (
    ("why a local window is not enough; definitions, uses, analysis facts; static versus dynamic", "CC-13.1", "cc13_analysis_fact", "defuse_ledger", "fact_table_task 13.1.12"),
    ("reaching definitions: GEN, KILL, OUT, merge, use-def links", "CC-13.2", "cc13_reaching_definitions", "gen_kill_lens", "fact_table_task 13.2.12"),
    ("liveness: USE, DEF, LIVE-IN, LIVE-OUT, dead values", "CC-13.3", "cc13_liveness", "live_value_radar", "fact_table_task 13.3.12"),
    ("merge operators, MAY and MUST, precision and safety", "CC-13.4", "cc13_merge_operator", "merge_junction_view", "grid_task 13.4.11"),
    ("direction, transfer functions, equations, boundary conditions", "CC-13.5", "cc13_transfer_function", "direction_compass", "fact_table_task 13.5.12"),
    ("the worklist, iteration, fixed point and cycles", "CC-13.6", "cc13_worklist", "fixed_point_timeline", "solver_task 13.6.12"),
    ("analysis-guided optimization decisions with no parallel optimizer", "CC-13.7", "cc13_analysis_guided_optimization", "analysis_bridge", "decision_task 13.7.12"),
    ("an independent review of a submitted analysis", "CC-13.8", "cc13_analysis_review", "review_dossier", "repair_task 13.8.9 + dossier 13.8.12"),
)
