"""Arc 11 traceability: syllabus requirement -> mission -> stages -> concepts -> visual -> assessment -> misconception targeted. Metadata only; the content tests check every reference
against the real missions, concepts, visuals and incident keys."""

from __future__ import annotations

SANDBOX_TOOLS = ("cc_forge_execution_control_room", "cc_step_machine_lab", "cc_branch_path_explorer", "cc_runtime_fault_lab")

VISUALS = ("machine_state_panel", "state_transition_lens", "instruction_anatomy", "pc_rail", "cfg_pathfinder", "execution_timeline", "state_diff_matrix", "storage_execution_binding",
           "branch_decision_lens", "fault_evidence_inspector", "execution_dossier")

# mission id -> (component module, required concept ids, visuals the mission module uses)
MISSIONS: dict[str, tuple[str, tuple[str, ...], tuple[str, ...]]] = {
    "CC-11.1": ("cc_arc11_m1_first_step", ("cc11_execution", "cc11_machine_state", "cc11_state_transition", "cc11_execution_trace"), ("state_transition_lens", "machine_state_panel", "pc_rail", "execution_timeline")),
    "CC-11.2": ("cc_arc11_m2_read_decode_act", ("cc11_instruction_semantics", "cc11_instruction_effect", "cc11_control_effect"), ("state_transition_lens", "branch_decision_lens", "storage_execution_binding", "instruction_anatomy")),
    "CC-11.3": ("cc_arc11_m3_state_change", ("cc11_storage_state", "cc11_state_diff", "cc11_deterministic_execution"), ("machine_state_panel", "state_diff_matrix")),
    "CC-11.4": ("cc_arc11_m4_where_execution_goes", ("cc11_program_counter", "cc11_label_resolution", "cc11_control_transfer"), ("pc_rail",)),
    "CC-11.5": ("cc_arc11_m5_one_branch_one_path", ("cc11_conditional_jump", "cc11_cfg_vs_trace", "cc11_step_limit"), ("cfg_pathfinder", "branch_decision_lens", "pc_rail")),
    "CC-11.6": ("cc_arc11_m6_when_execution_fails", ("cc11_runtime_fault", "cc11_compile_vs_run", "cc11_divide_by_zero"), ("fault_evidence_inspector",)),
    "CC-11.7": ("cc_arc11_m7_whole_machine", ("cc11_source_ir_execution", "cc11_behavioral_equivalence", "cc11_execution_dossier"), ("cfg_pathfinder", "execution_dossier", "machine_state_panel")),
    "CC-11.8": ("cc_arc11_m8_capstone", ("cc11_divergence", "cc11_execution_dossier", "cc11_state_reconstruction"), ("machine_state_panel", "fault_evidence_inspector", "execution_timeline")),
}

# keyed incidents a learner's VERIFIED work can file (the capstone files one per case: `cc11_capstone_<case id>`)
INCIDENTS = {"cc11_wrong_target": "OUTPUT_MISMATCH", "cc11_uninitialized": "UNINITIALIZED_STORAGE", "cc11_fault_evidence": "EXECUTION_LABEL_ERROR"}
CAPSTONE_INCIDENT_PREFIX = "cc11_capstone_"
CAPSTONE_CATEGORY = "CAPSTONE_EXECUTION_REVIEW"

# the twenty misconceptions: (id, the false claim, stages that attack it, concept id, how the stage verifies it)
MISCONCEPTIONS: tuple[tuple[str, str, tuple[str, ...], str, str], ...] = (
    ("M1", "IR is execution.", ("11.1.1", "11.1.9"), "cc11_execution", "the learner sorts listings and maps as static and the pc, values and output as dynamic"),
    ("M2", "The PC is the current source line.", ("11.4.1",), "cc11_program_counter", "the learner answers that a pc is a position in the instruction list, not a source line"),
    ("M3", "Every instruction increments the PC.", ("11.4.2", "11.2.9"), "cc11_control_effect", "the learner finds the kinds whose pc effect is not pc + 1 from measured events"),
    ("M4", "LABEL is a computation.", ("11.2.8",), "cc11_instruction_effect", "the learner predicts that executing a LABEL changes no value"),
    ("M5", "Both branches execute.", ("11.5.3", "11.5.5"), "cc11_conditional_jump", "the learner finds the instructions of the other branch never executed"),
    ("M6", "CFG = actual execution trace.", ("11.5.6", "11.5.8"), "cc11_cfg_vs_trace", "the learner separates executed edges from possible edges"),
    ("M7", "Changing runtime values cannot change control flow.", ("11.5.9", "11.5.10"), "cc11_execution_path", "the learner flips a condition temporary and the executed path changes"),
    ("M8", "Storage location and stored value are the same thing.", ("11.3.1", "11.3.2"), "cc11_storage_state", "the learner answers from locations and values separately"),
    ("M9", "A trace is only a text log.", ("11.1.9", "11.1.12"), "cc11_execution_trace", "the learner reconstructs a full machine state from the instructions and trace events"),
    ("M10", "If a program has not halted, it must be broken.", ("11.5.12",), "cc11_halt", "the learner predicts STEP LIMIT for a spinning IR program and a halt for a counting one"),
    ("M11", "Step limit reached is normal termination.", ("11.5.12",), "cc11_step_limit", "the learner answers that STEP LIMIT is neither a halt nor a fault"),
    ("M12", "All errors are runtime errors.", ("11.6.1",), "cc11_compile_vs_run", "the learner sorts invalid programs by whether they ever reach the machine"),
    ("M13", "Correct output guarantees correct internal execution.", ("11.8.7", "11.8.12"), "cc11_behavioral_equivalence", "the learner classifies a case with correct output as a TRACE_MISMATCH"),
    ("M14", "One source statement = one IR instruction.", ("11.7.2",), "cc11_source_ir_execution", "the learner counts the instructions that one source line became"),
    ("M15", "One IR instruction = one source statement.", ("11.7.2",), "cc11_execution_provenance", "the learner answers that labels and jumps come from structure, not a statement of their own"),
    ("M16", "A jump target is the same thing as the label declaration itself.", ("11.4.8",), "cc11_label_resolution", "the learner answers that the pc holds the position of the LABEL instruction"),
    ("M17", "A fault should erase the previous successful execution history.", ("11.6.2", "11.6.8"), "cc11_runtime_fault", "the learner counts the preserved completed steps and the preserved output"),
    ("M18", "Replaying the machine can produce an arbitrary different result.", ("11.3.11", "11.3.12"), "cc11_replay", "the learner predicts which experiments leave the trace identical"),
    ("M19", "An unexecuted branch should appear in the runtime trace merely because it exists in the CFG.", ("11.5.5", "11.5.6"), "cc11_static_reachability", "the learner lists the instructions present but never executed"),
    ("M20", "Arc 11 is teaching a real CPU's physical execution internals.", ("11.1.1", "11.7.1"), "cc11_abstract_machine", "the learner answers that the machine is an abstract model with no registers or pipeline"),
)

# syllabus requirement -> (mission, concept id, visual, assessment)
REQUIREMENTS = (
    ("a machine state and a transition rule", "CC-11.1", "cc11_machine_state", "machine_state_panel", "snapshot_task 11.1.12"),
    ("instruction semantics for all nine ForgeIR kinds", "CC-11.2", "cc11_instruction_semantics", "instruction_anatomy", "grid_task 11.2.12"),
    ("storage, temporaries, output and control as state; deterministic replay", "CC-11.3", "cc11_deterministic_execution", "state_diff_matrix", "prediction_task 11.3.12"),
    ("program counter, label resolution and control transfer", "CC-11.4", "cc11_program_counter", "pc_rail", "sequence_task 11.4.10"),
    ("dynamic branching, executed path versus CFG, bounded cycles", "CC-11.5", "cc11_cfg_vs_trace", "cfg_pathfinder", "choice_task 11.5.6"),
    ("runtime faults, evidence, repair and replay", "CC-11.6", "cc11_runtime_fault", "fault_evidence_inspector", "machine_repair_task 11.6.10"),
    ("the whole pipeline executed and compared with the source", "CC-11.7", "cc11_source_ir_execution", "execution_dossier", "choice_task 11.7.12"),
    ("an independent execution investigation", "CC-11.8", "cc11_divergence", "fault_evidence_inspector", "machine_repair_task 11.8.9 + dossier 11.8.12"),
)
