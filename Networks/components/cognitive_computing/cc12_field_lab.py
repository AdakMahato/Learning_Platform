"""Arc 12 lab component `cc12_field_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc12_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc12_panels as P
from components.cognitive_computing.cc12_arc import ARC

VIEWS = {
    "conf_ebl3": P.v_conf_ebl3,
    "ratios": P.v_ratios,
    "holdout8": P.v_holdout8,
    "revised_theory": P.v_revised_theory,
    "unknown_value": P.v_unknown_value,
    "disagree": P.v_disagree,
    "hygiene": P.v_hygiene,
    "compare_report": P.v_compare_report,
    "gas_open": P.v_gas_open,
    "gas_vs": P.v_gas_vs,
    "gas_findS": P.v_gas_findS,
    "gas_proofs": P.v_gas_proofs,
    "gas_rules": P.v_gas_rules,
    "gas_rule4": P.v_gas_rule4,
    "gas_compare": P.v_gas_compare,
    "commit": P.v_commit,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
