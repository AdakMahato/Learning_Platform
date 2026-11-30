"""Arc 14 TRACEABILITY: the map from what the course promises to where it is taught, built and assessed.

    objective -> stage -> concept -> visual -> assessment -> misconception

Everything here is DATA derived from the course content (the concept-to-stage matrix, the 20 misconceptions and the stages that confront each) plus functions that read the stages' own sources to find the visual
each one shows and the assessment shape each one asks for. It lives in the course package, not in generic platform code.
"""

from __future__ import annotations

import importlib
import inspect
import re

# the concept-to-stage matrix: concept id -> the stages that teach or assess it
MATRIX = {
 "cc14_backend": [
  "14.1.1",
  "14.2.1",
  "14.7.1"
 ],
 "cc14_target_machine": [
  "14.1.1",
  "14.1.5"
 ],
 "cc14_forgecpu": [
  "14.1.2",
  "14.1.3",
  "14.1.12"
 ],
 "cc14_instruction_set": [
  "14.1.2",
  "14.1.3",
  "14.1.12"
 ],
 "cc14_target_instruction": [
  "14.1.3",
  "14.1.6"
 ],
 "cc14_register": [
  "14.1.4",
  "14.3.1",
  "14.5.1"
 ],
 "cc14_memory_location": [
  "14.1.4",
  "14.3.2"
 ],
 "cc14_immediate": [
  "14.2.2"
 ],
 "cc14_branch_if_zero": [
  "14.1.7",
  "14.1.8",
  "14.4.5",
  "14.4.12"
 ],
 "cc14_target_fault": [
  "14.1.9"
 ],
 "cc14_target_cost": [
  "14.1.10",
  "14.3.4",
  "14.3.11",
  "14.5.1",
  "14.7.8"
 ],
 "cc14_realism_boundary": [
  "14.1.1",
  "14.1.12"
 ],
 "cc14_code_generation": [
  "14.2.1",
  "14.2.10",
  "14.2.11"
 ],
 "cc14_instruction_selection": [
  "14.2.1",
  "14.2.4",
  "14.2.12"
 ],
 "cc14_selection_rule": [
  "14.2.4",
  "14.2.9",
  "14.2.12"
 ],
 "cc14_lowering_to_target": [
  "14.1.11",
  "14.2.1",
  "14.2.10"
 ],
 "cc14_operand_order_target": [
  "14.2.4"
 ],
 "cc14_boolean_lowering": [
  "14.2.5"
 ],
 "cc14_comparison_lowering": [
  "14.2.6"
 ],
 "cc14_type_tag": [
  "14.2.5",
  "14.2.7"
 ],
 "cc14_target_provenance": [
  "14.2.9",
  "14.6.8"
 ],
 "cc14_memory_only_backend": [
  "14.2.1",
  "14.3.4",
  "14.3.11"
 ],
 "cc14_storage_map": [
  "14.2.3",
  "14.3.2",
  "14.3.3",
  "14.3.12"
 ],
 "cc14_canonical_home": [
  "14.3.1",
  "14.3.5",
  "14.3.9",
  "14.3.12"
 ],
 "cc14_variable_identity_storage": [
  "14.3.2",
  "14.3.8",
  "14.3.10"
 ],
 "cc14_block_boundary_storage": [
  "14.3.6",
  "14.3.7"
 ],
 "cc14_materialization": [
  "14.3.7"
 ],
 "cc14_branch_lowering": [
  "14.4.1",
  "14.4.2",
  "14.4.5",
  "14.4.7",
  "14.4.10",
  "14.4.12"
 ],
 "cc14_branch_sense": [
  "14.4.5",
  "14.4.6",
  "14.4.11"
 ],
 "cc14_branch_shape": [
  "14.4.3"
 ],
 "cc14_label_position": [
  "14.4.4",
  "14.4.8",
  "14.4.9"
 ],
 "cc14_register_allocation": [
  "14.5.1",
  "14.5.5",
  "14.5.12"
 ],
 "cc14_live_range": [
  "14.5.2"
 ],
 "cc14_register_pressure": [
  "14.5.3",
  "14.5.4",
  "14.5.11",
  "14.5.12"
 ],
 "cc14_spill": [
  "14.5.4",
  "14.5.8"
 ],
 "cc14_spill_victim": [
  "14.5.7",
  "14.5.10"
 ],
 "cc14_reload": [
  "14.5.9"
 ],
 "cc14_block_local_allocation": [
  "14.3.6",
  "14.5.5"
 ],
 "cc14_interference": [
  "14.5.6"
 ],
 "cc14_miscompilation": [
  "14.6.1",
  "14.6.2",
  "14.6.12",
  "14.8.1",
  "14.8.2",
  "14.8.3",
  "14.8.4"
 ],
 "cc14_first_divergence": [
  "14.6.8",
  "14.8.8"
 ],
 "cc14_boundary_audit": [
  "14.6.3",
  "14.6.4",
  "14.6.5",
  "14.6.6",
  "14.6.7",
  "14.8.5",
  "14.8.6",
  "14.8.7"
 ],
 "cc14_failure_classification": [
  "14.6.9"
 ],
 "cc14_repair_layer": [
  "14.6.10",
  "14.8.9",
  "14.8.10"
 ],
 "cc14_hand_patch": [
  "14.6.11",
  "14.8.10"
 ],
 "cc14_backend_regression": [
  "14.6.11",
  "14.8.11"
 ],
 "cc14_compiler_pipeline": [
  "14.7.1",
  "14.7.6"
 ],
 "cc14_artifact_fingerprint": [
  "14.7.2",
  "14.7.3"
 ],
 "cc14_stale_artifact": [
  "14.7.4",
  "14.7.5",
  "14.6.6"
 ],
 "cc14_target_equivalence": [
  "14.2.8",
  "14.2.11",
  "14.7.6",
  "14.7.7"
 ],
 "cc14_reproducible_build": [
  "14.7.11"
 ],
 "cc14_release_manifest": [
  "14.7.9"
 ],
 "cc14_release_candidate": [
  "14.7.12"
 ],
 "cc14_incident_trail": [
  "14.7.10",
  "14.8.12"
 ]
}

# the 20 misconceptions: (id, the false statement, the concept it is attached to, the stages that confront it)
MISCONCEPTIONS = [
 [
  "MC-01",
  "A processor can run the IR as it is.",
  "cc14_backend",
  [
   "14.1.1",
   "14.2.1"
  ]
 ],
 [
  "MC-02",
  "A register holds one value for the whole run.",
  "cc14_register",
  [
   "14.3.1",
   "14.5.5"
  ]
 ],
 [
  "MC-03",
  "BRZ branches when its register is nonzero.",
  "cc14_branch_if_zero",
  [
   "14.1.8",
   "14.4.5"
  ]
 ],
 [
  "MC-04",
  "Running off the end of a listing is a quiet stop.",
  "cc14_target_fault",
  [
   "14.1.9"
  ]
 ],
 [
  "MC-05",
  "ForgeCPU is a real processor.",
  "cc14_realism_boundary",
  [
   "14.1.1",
   "14.1.12"
  ]
 ],
 [
  "MC-06",
  "SUB's operand order does not matter.",
  "cc14_operand_order_target",
  [
   "14.2.4"
  ]
 ],
 [
  "MC-07",
  "true and false are stored as words.",
  "cc14_boolean_lowering",
  [
   "14.2.5",
   "14.2.7"
  ]
 ],
 [
  "MC-08",
  "A variable's storage is chosen by its name.",
  "cc14_variable_identity_storage",
  [
   "14.3.2",
   "14.3.8",
   "14.3.10"
  ]
 ],
 [
  "MC-09",
  "Registers survive from one block to the next.",
  "cc14_block_boundary_storage",
  [
   "14.3.6",
   "14.3.7"
  ]
 ],
 [
  "MC-10",
  "Only one shape of a lowered decision is correct.",
  "cc14_branch_shape",
  [
   "14.4.3"
  ]
 ],
 [
  "MC-11",
  "Spilling changes what the program computes.",
  "cc14_spill",
  [
   "14.5.4",
   "14.5.8"
  ]
 ],
 [
  "MC-12",
  "The spill victim should be the value needed soonest.",
  "cc14_spill_victim",
  [
   "14.5.7",
   "14.5.10"
  ]
 ],
 [
  "MC-13",
  "A spilled value does not need a reload.",
  "cc14_reload",
  [
   "14.5.9"
  ]
 ],
 [
  "MC-14",
  "A correct-looking listing is a correct translation.",
  "cc14_miscompilation",
  [
   "14.2.8",
   "14.6.1"
  ]
 ],
 [
  "MC-15",
  "The first divergence is the defect.",
  "cc14_first_divergence",
  [
   "14.6.8",
   "14.8.8"
  ]
 ],
 [
  "MC-16",
  "Fix the symptom where it appears.",
  "cc14_repair_layer",
  [
   "14.6.10",
   "14.8.9"
  ]
 ],
 [
  "MC-17",
  "A hand patch that fixes one program is a repair.",
  "cc14_hand_patch",
  [
   "14.6.11",
   "14.8.10"
  ]
 ],
 [
  "MC-18",
  "One passing program proves a backend correct.",
  "cc14_backend_regression",
  [
   "14.6.11",
   "14.8.11"
  ]
 ],
 [
  "MC-19",
  "A stale artifact is fine if the output looks right.",
  "cc14_stale_artifact",
  [
   "14.7.4",
   "14.7.5"
  ]
 ],
 [
  "MC-20",
  "Matching output means equivalent behavior.",
  "cc14_target_equivalence",
  [
   "14.7.7",
   "14.7.6"
  ]
 ]
]

# interactive stages no concept is attached to (none: every stage teaches at least one concept)
CONCEPT_FREE_STAGES = frozenset(set())

MISSION_MODULES = {1: "cc_arc14_m1_meet_forgecpu", 2: "cc_arc14_m2_translate_small_things", 3: "cc_arc14_m3_give_every_value_a_home", 4: "cc_arc14_m4_turn_paths_into_jumps", 5: "cc_arc14_m5_survive_register_pressure",
                   6: "cc_arc14_m6_catch_the_miscompiler", 7: "cc_arc14_m7_assemble_the_whole_pipeline", 8: "cc_arc14_m8_compiler_rescue_operation"}
VISUALS = ("forgecpu_architecture_map", "translation_ladder", "target_trace", "storage_operand_map", "live_range_timeline", "register_pressure_radar", "spill_decision_board", "control_flow_lowering_map",
           "assembly_listing_annotator", "pipeline_explorer", "rescue_dossier")
TASKS = ("choice_task", "prediction_task", "arrange_task", "grid_task", "fact_table_task", "machine_task", "assemble_task", "repair_task")


def concepts_of(stage: str) -> tuple[str, ...]:
    return tuple(sorted(c for c, v in MATRIX.items() if stage in v))


def misconceptions_of(stage: str) -> tuple[str, ...]:
    return tuple(m[0] for m in MISCONCEPTIONS if stage in m[3])


def _source(stage: str) -> str:
    m, k = (int(x) for x in stage.split(".")[1:])
    mod = importlib.import_module("components.compiler_construction." + MISSION_MODULES[m])
    mode = list(mod.MODES)[k - 1]
    return inspect.getsource(mod.MODES[mode])


def visuals_of(stage: str) -> tuple[str, ...]:
    """The signature visuals a stage shows (read from the stage's own source)."""
    src = _source(stage)
    return tuple(v for v in VISUALS if re.search(r"\bV\." + v + r"\(", src))


def assessment_of(stage: str) -> tuple[str, ...]:
    """The kinds of graded task a stage asks for (read from the stage's own source)."""
    src = _source(stage)
    return tuple(t for t in TASKS if re.search(r"\bui\." + t + r"\(", src))


def trace_rows() -> list[dict]:
    rows = []
    for m in range(1, 9):
        mod = importlib.import_module("components.compiler_construction." + MISSION_MODULES[m])
        for k, mode in enumerate(mod.MODES, 1):
            s = f"14.{m}.{k}"
            rows.append({"stage": s, "mode": mode, "concepts": concepts_of(s), "visuals": visuals_of(s), "assessment": assessment_of(s), "misconceptions": misconceptions_of(s)})
    return rows
