"""Arc 9 lab component `cc9_bayes_lab` (design views listed in VIEWS). A thin dispatcher: the arc API renders the stage page (briefing, instrument, evidence gate, worked solution);
the instrument for each view lives in `cc9_panels`."""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import cc9_panels as P
from components.cognitive_computing.cc9_arc import ARC

VIEWS = {
    "prior_guess": P.v_prior_guess,
    "roles": P.v_roles,
    "counts": P.v_counts,
    "posterior_from_counts": P.v_posterior_from_counts,
    "bayes_rule": P.v_bayes_rule,
    "prior_sweep": P.v_prior_sweep,
    "sensor_compare": P.v_sensor_compare,
    "triage_note": P.v_triage_note,
    "rule_new_prior": P.v_rule_new_prior,
    "total_probability": P.v_total_probability,
    "odds_form": P.v_odds_form,
    "no_alarm": P.v_no_alarm,
    "sequential": P.v_sequential,
    "boundaries": P.v_boundaries,
    "prior_range": P.v_prior_range,
    "station9_two_hyp": P.v_station9,
}


def is_complete(instance_id: str) -> bool:
    return ARC.is_complete(instance_id)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    ARC.render_stage(config, VIEWS.get(config.get("view")))
