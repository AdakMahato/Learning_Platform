"""Arc 9 lab component `cc9_graph_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc9_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc9_panels as P
from components.cognitive_computing.cc9_arc import ARC

VIEWS = {
    "report_to_graph_guess": P.v_report_to_graph,
    "variables": P.v_variables,
    "parents": P.v_parents,
    "acyclic": P.v_acyclic,
    "topo_order": P.v_topo_order,
    "arrow_meaning": P.v_arrow_meaning,
    "graph_builder": P.v_graph_builder,
    "structure_signoff": P.v_structure_signoff,
    "joint_table": P.v_joint_table,
    "marginals": P.v_marginals,
    "conditionals": P.v_conditionals,
    "cpt_anatomy": P.v_cpt_anatomy,
    "cpt_validate": P.v_cpt_validate,
    "build_A_table": P.v_build_a,
    "build_net1": P.v_build_net1,
    "factorise": P.v_factorise,
    "three_patterns": P.v_three_patterns,
    "defect_cards": P.v_defect_cards,
    "fix_cycle": P.v_fix_cycle,
    "fix_row": P.v_fix_row,
    "reverse_edge": P.v_reverse_edge,
    "critique_matrix": P.v_critique_matrix,
    "model_check": P.v_model_check,
    "assumptions": P.v_assumptions,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
