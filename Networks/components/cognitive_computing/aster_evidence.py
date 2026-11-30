"""Evidence items, provenance, freshness and filtering for Arc 0. Pure (no Streamlit). Items are derived from the canonical scenario data
so the evidence wall, ledger, timeline and policy can never disagree about a value.
"""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import aster_model as model
from components.cognitive_computing import aster_scenarios as sc

ROLES = ("observation", "derived", "hypothesis", "model_output", "action", "later_ground_truth")
ROLE_LABELS = {
    "observation": "Observation", "derived": "Derived quantity", "hypothesis": "Interpretation / hypothesis",
    "model_output": "Model output", "action": "Action", "later_ground_truth": "Later ground truth",
}
SOURCE_KINDS = ("sensor", "derived", "human_report", "rule_output", "action", "log")
SOURCE_LABELS = {"sensor": "Sensor", "derived": "Derived", "human_report": "Operator report", "rule_output": "Rule output",
                 "action": "Proposed action", "log": "Later record"}
STATUS_LABELS = {"fresh": "Fresh", "unknown": "Unknown / stale", "derived": "Derived", "proposed": "Proposed", "later": "Available later"}

SMOKE_STATES = {
    "fresh_zero": {"symbol": "0", "label": "0 - fresh reading, no detection",
                   "allows": "Smoke was NOT detected by that sensor at that time. This is evidence about that measurement only.",
                   "does_not_allow": "It does not prove every hazard is absent, or that other sensors would agree."},
    "fresh_detected": {"symbol": "1", "label": "1 - fresh reading, smoke detected",
                       "allows": "Smoke WAS detected by that sensor at that time.",
                       "does_not_allow": "It does not identify the cause or the extent of the problem."},
    "unknown": {"symbol": "?", "label": "unknown - no fresh reading",
                "allows": "Nothing about smoke: neither 'detected' nor 'absent' may be claimed.",
                "does_not_allow": "It must never be treated as 0. Absence of a report is not a negative measurement."},
}


def _item(scenario_id: str, suffix: str, **fields: Any) -> dict[str, Any]:
    base = {"id": f"{scenario_id}-{suffix}", "scenario": scenario_id, "available_at_decision": True}
    base.update(fields)
    return base


def build_evidence(scenario_id: str) -> list[dict[str, Any]]:
    """Every evidence item for one scenario, in a stable order. Later records carry available_at_decision=False."""
    s = sc.get_scenario(scenario_id)
    sid = scenario_id
    items: list[dict[str, Any]] = []
    hist = list(s["t07_history"])
    for minute, value in hist[:-1]:
        items.append(_item(sid, f"T07@{minute}", signal="T07", source="sensor", t=minute, time_label=sc.time_label(s, minute),
                           value_or_summary=f"{value:.1f} °C", status="fresh", display_state="observed_value", role="observation",
                           known_limit=sc.SIGNALS["T07"]["caution"], numeric=value))
    items.append(_item(sid, "T07", signal="T07", source="sensor", t=0, time_label=sc.time_label(s, 0),
                       value_or_summary=f"{s['t07']:.1f} °C", status="fresh", display_state="observed_value", role="observation",
                       known_limit=sc.SIGNALS["T07"]["caution"], numeric=s["t07"]))
    items.append(_item(sid, "T03", signal="T03", source="sensor", t=0, time_label=sc.time_label(s, 0),
                       value_or_summary=f"{s['t03']:.1f} °C", status="fresh", display_state="observed_value", role="observation",
                       known_limit=sc.SIGNALS["T03"]["caution"], numeric=s["t03"]))
    smoke_state = sc.smoke_state(s)
    smoke_value = {"fresh_zero": "0 (fresh: not detected)", "fresh_detected": "1 (fresh: detected)", "unknown": "unknown (last update stale)"}[smoke_state]
    items.append(_item(sid, "smoke", signal="smoke", source="sensor", t=0, time_label=sc.time_label(s, 0),
                       value_or_summary=smoke_value, status="unknown" if smoke_state == "unknown" else "fresh",
                       display_state=smoke_state, role="observation", known_limit=sc.SIGNALS["smoke"]["caution"], numeric=None))
    items.append(_item(sid, "load", signal="load_kw", source="sensor", t=0, time_label=sc.time_label(s, 0),
                       value_or_summary=f"{s['load_kw']:.1f} kW", status="fresh", display_state="observed_value", role="observation",
                       known_limit=sc.SIGNALS["load_kw"]["caution"], numeric=s["load_kw"]))
    rate, _warn = model.scenario_rate(s)
    trend = s["trend"]
    trend_text = (f"{rate:.1f} °C/min" if rate is not None else trend["status"].replace("_", " ")) + (
        " (computed from history)" if trend["kind"] == "numeric_from_history" else
        " (stated approximately)" if trend["kind"] == "stated_rate" else " (qualitative; no numeric rate)")
    items.append(_item(sid, "trend", signal="t07_rate", source="derived", t=0, time_label=sc.time_label(s, 0),
                       value_or_summary=trend_text, status="derived", display_state="derived", role="derived",
                       known_limit=sc.SIGNALS["t07_rate"]["caution"], numeric=rate))
    items.append(_item(sid, "report", signal="operator_report", source="human_report", t=s["report"]["t"],
                       time_label=sc.time_label(s, s["report"]["t"]), value_or_summary=f"“{s['report']['text']}”", status="fresh",
                       display_state="text", role="observation", known_limit=sc.SIGNALS["operator_report"]["caution"], numeric=None))
    delta = model.sensor_difference(s["t07"], s["t03"])
    items.append(_item(sid, "delta", signal="T07-T03", source="derived", t=0, time_label=sc.time_label(s, 0),
                       value_or_summary=f"ΔT = {s['t07']:.1f} - {s['t03']:.1f} = {delta:.1f} °C", status="derived", display_state="derived",
                       role="derived", known_limit="The difference shows disagreement; it does not say which sensor is wrong or whether a hazard exists.",
                       numeric=delta))
    legacy = model.run_legacy(s)
    items.append(_item(sid, "rule", signal="legacy_rule", source="rule_output", t=0, time_label=sc.time_label(s, 0),
                       value_or_summary=f"Legacy rule A = {legacy['alert']} ({legacy['output']}) at τ = {sc.DEFAULT_THRESHOLD_C:.1f} °C",
                       status="derived", display_state="derived", role="model_output",
                       known_limit="The output describes the rule's behaviour, not the physical situation.", numeric=None))
    if s.get("hypothesis_text"):
        items.append(_item(sid, "hyp", signal="hypothesis", source="human_report", t=0, time_label=sc.time_label(s, 0),
                           value_or_summary=f"“{s['hypothesis_text']}”", status="proposed", display_state="text", role="hypothesis",
                           known_limit="A proposed explanation, not a measurement; it needs checking.", numeric=None))
    if s.get("proposed_action"):
        items.append(_item(sid, "action", signal="action", source="action", t=0, time_label=sc.time_label(s, 0),
                           value_or_summary=f"“{s['proposed_action']}”", status="proposed", display_state="text", role="action",
                           known_limit="A choice about what to do; it is not evidence about the world.", numeric=None))
    if s["later_record"]:
        items.append(_item(sid, "log", signal="maintenance_log", source="log", t=None, time_label="later (after the decision)",
                           value_or_summary=s["later_record"]["text"], status="later", display_state="later", role="later_ground_truth",
                           known_limit="Not available to the duty engineer at decision time; explains the event in hindsight only.",
                           numeric=None, available_at_decision=False))
    return items


def visible_evidence(scenario_id: str, hindsight: bool = False) -> list[dict[str, Any]]:
    """Items the learner may see: later records are hidden until hindsight is explicitly revealed."""
    return [i for i in build_evidence(scenario_id) if i["available_at_decision"] or hindsight]


def filter_evidence(items: list[dict[str, Any]], sources: set[str] | None = None, statuses: set[str] | None = None,
                    window: tuple[int, int] | None = None) -> list[dict[str, Any]]:
    """Filter by source kind, status and time window (inclusive, relative minutes). Items with no time (later records) are kept only
    when no window is applied - they have no position inside a decision-time window."""
    out = []
    for it in items:
        if sources is not None and it["source"] not in sources:
            continue
        if statuses is not None and it["status"] not in statuses:
            continue
        if window is not None:
            if it["t"] is None or not (window[0] <= it["t"] <= window[1]):
                continue
        out.append(it)
    return out


def evidence_by_id(scenario_id: str) -> dict[str, dict[str, Any]]:
    return {i["id"]: i for i in build_evidence(scenario_id)}


def ledger_row(item: dict[str, Any]) -> dict[str, str]:
    """The compact persisted form of an evidence item (matches the Blueprint ledger schema)."""
    summary = item["value_or_summary"]
    if not item["available_at_decision"]:
        # A later record is kept in the ledger by role and provenance only; its content is revealed in hindsight (Mission 4), never stored early.
        summary = "Later record - content revealed in hindsight; not known at decision time"
    return {"id": item["id"], "source": item["source"], "timestamp": item["time_label"], "value_or_summary": summary,
            "status": item["status"], "known_limit": item["known_limit"], "role": item["role"]}


def time_alignment_events(scenario_id: str = "B") -> list[dict[str, Any]]:
    """The timestamped T07 readings used by the alignment exercise, in correct chronological order."""
    s = sc.get_scenario(scenario_id)
    return [{"t": m, "label": sc.time_label(s, m), "value": v} for m, v in s["t07_history"]]
