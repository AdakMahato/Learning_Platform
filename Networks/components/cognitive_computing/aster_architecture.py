"""Architecture catalog, pipeline validation, graph building, fault injection/repair and value tracing for Arc 0 (Mission 6).
Pure (no Streamlit). A diagram describes responsibilities and information flow; it does not prove any block works.
"""

from __future__ import annotations

from typing import Any

from components.cognitive_computing import aster_model as model
from components.cognitive_computing import aster_scenarios as sc

RUNS = "runs_in_arc0"
PLANNED = "planned"
READINESS_LABELS = {RUNS: "Worked in Arc 0", PLANNED: "Planned / conceptual - not implemented in Arc 0"}

# layer ordinal: a valid pipeline never goes "backwards" (e.g. a response policy before the evidence it needs)
L_SOURCE, L_QUALITY, L_ANALYSIS, L_INTEGRATION, L_POLICY, L_ACTION, L_FEEDBACK = range(7)

CATALOG: dict[str, dict[str, Any]] = {
    "sources": {"label": "Sources", "layer": L_SOURCE, "readiness": RUNS,
                "role": "Supply observations (sensors, operator reports, logs) with source and timestamp.",
                "inputs": "the station", "outputs": "timestamped observations",
                "note": "Arc 0 uses a small synthetic scenario set."},
    "data_quality": {"label": "Data quality & time alignment", "layer": L_QUALITY, "readiness": RUNS,
                     "role": "Keep timestamps, order readings in time, mark stale or missing values as UNKNOWN.",
                     "inputs": "timestamped observations", "outputs": "aligned observations with explicit unknown state",
                     "note": "Freshness/unknown handling is demonstrated in Missions 2 and 7."},
    "signal_checks": {"label": "Signal checks (level / trend / disagreement)", "layer": L_ANALYSIS, "readiness": RUNS,
                      "role": "Examine signal level (threshold rule), trend (rate of change) and disagreement between sensors.",
                      "inputs": "aligned observations", "outputs": "flags: level, trend, disagreement",
                      "note": "The threshold rule is the only fully implemented detector in Arc 0."},
    "evidence_ledger": {"label": "Evidence ledger / integration", "layer": L_INTEGRATION, "readiness": RUNS,
                        "role": "Keep every piece of evidence with provenance and combine the available evidence.",
                        "inputs": "flags + observations", "outputs": "evidence set with provenance",
                        "note": "Your Blueprint ledger is a small version of this."},
    "response_policy": {"label": "Response policy", "layer": L_POLICY, "readiness": RUNS,
                        "role": "Map the evidence set to a response level and expose the reason.",
                        "inputs": "evidence set", "outputs": "MONITOR / INSPECT / URGENT + trace",
                        "note": "Mission 7 runs a deterministic teaching policy."},
    "action_monitoring": {"label": "Action / monitoring", "layer": L_ACTION, "readiness": PLANNED,
                          "role": "Carry out or recommend the chosen next step and keep observing.",
                          "inputs": "response level", "outputs": "action taken, new observations",
                          "note": "A responsibility in the diagram; no actuator or engine exists in Arc 0."},
    "outcome_feedback": {"label": "Outcome feedback", "layer": L_FEEDBACK, "readiness": PLANNED,
                         "role": "Record what happened later so decisions can be evaluated and improved.",
                         "inputs": "action + later outcome", "outputs": "evaluation record",
                         "note": "A responsibility in the diagram; evaluation machinery arrives in later arcs."},
    # future mechanism families (clearly NOT implemented in Arc 0)
    "pattern_detector": {"label": "Learned pattern detector", "layer": L_ANALYSIS, "readiness": PLANNED,
                         "role": "Detect patterns in numerical inputs by adjusting parameters from examples.",
                         "inputs": "feature vector", "outputs": "score / class",
                         "note": "Upcoming: neural network arcs."},
    "temporal_state": {"label": "Temporal state / memory", "layer": L_ANALYSIS, "readiness": PLANNED,
                       "role": "Retain context across a sequence of observations.",
                       "inputs": "sequence", "outputs": "state summary", "note": "Upcoming: recurrent / temporal models."},
    "case_retrieval": {"label": "Case retrieval", "layer": L_ANALYSIS, "readiness": PLANNED,
                       "role": "Recall similar prior incidents.", "inputs": "current case", "outputs": "similar past cases",
                       "note": "Upcoming: case-based reasoning."},
    "language_extractor": {"label": "Language extractor", "layer": L_ANALYSIS, "readiness": PLANNED,
                           "role": "Extract structured information from operator text.", "inputs": "report text",
                           "outputs": "structured fields", "note": "Upcoming: language processing. No NLP engine exists in Arc 0."},
    "constraint_checker": {"label": "Constraint checker", "layer": L_INTEGRATION, "readiness": PLANNED,
                           "role": "Reject impossible combinations of evidence.", "inputs": "evidence set", "outputs": "consistency flags",
                           "note": "Upcoming: constraint reasoning."},
    "belief_update": {"label": "Belief update", "layer": L_INTEGRATION, "readiness": PLANNED,
                      "role": "Update degrees of belief from conditional evidence.", "inputs": "evidence + prior",
                      "outputs": "updated beliefs", "note": "Upcoming: probabilistic inference."},
}

STARTER_PIPELINE = ["sources", "data_quality", "signal_checks", "evidence_ledger", "response_policy", "action_monitoring", "outcome_feedback"]
MIN_STAGES, MAX_STAGES = 5, 7

FAULTS = {
    "discard_timestamps": {"label": "Discard timestamps before combining signals", "trace_scenario": "B",
                           "lost": "Time ordering and elapsed-time information: a rate of change can no longer be computed."},
    "unknown_to_zero": {"label": "Convert unknown smoke status to zero", "trace_scenario": "E",
                        "lost": "The difference between 'not detected' and 'no fresh reading': the unknown state disappears."},
    "detector_direct_action": {"label": "Let the detector issue a severe action directly (no evidence / response layer)",
                               "trace_scenario": "A",
                               "lost": "The evidence layer and response policy: one reading can trigger a severe action with no corroboration check."},
}
REPAIRS = {
    "discard_timestamps": [("restore_timestamps", "Keep every reading's timestamp through alignment and analysis", True),
                           ("sort_by_value", "Sort the readings by value instead of by time", False),
                           ("average_readings", "Average all readings into one number before analysis", False)],
    "unknown_to_zero": [("preserve_unknown", "Carry 'unknown' through as an explicit state", True),
                        ("drop_unknown", "Delete unknown readings from the record", False),
                        ("copy_last", "Fill unknown values with the previous reading", False)],
    "detector_direct_action": [("route_through_policy", "Send detector output through the evidence ledger and response policy", True),
                               ("raise_threshold", "Raise the detector threshold so severe actions fire less often", False),
                               ("second_detector", "Add a second detector that also issues severe actions", False)],
}


def new_state(stages: list[str] | None = None, faults: list[str] | None = None) -> dict[str, Any]:
    return {"stages": list(stages or []), "faults": list(faults or [])}


def check_catalog_ids(stages: list[str]) -> list[str]:
    return [s for s in stages if s not in CATALOG]


def validate_pipeline(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Concrete, individually reported checks (no opaque score). Each is {id, label, passed, detail}."""
    stages = list(state.get("stages", []))
    faults = set(state.get("faults", []))
    unknown_ids = check_catalog_ids(stages)
    known = [s for s in stages if s in CATALOG]

    def pos(cid: str) -> int | None:
        return known.index(cid) if cid in known else None

    def after(a: str, b: str) -> bool:
        return pos(a) is not None and pos(b) is not None and pos(a) > pos(b)

    layers = [CATALOG[s]["layer"] for s in known]
    analysis_positions = [i for i, s in enumerate(known) if CATALOG[s]["layer"] == L_ANALYSIS]
    dq = pos("data_quality")
    checks = [
        ("known_components", "uses only catalog components", not unknown_ids, f"unknown ids: {unknown_ids}" if unknown_ids else ""),
        ("stage_count", f"has {MIN_STAGES}-{MAX_STAGES} stages", MIN_STAGES <= len(stages) <= MAX_STAGES, f"{len(stages)} stages"),
        ("no_duplicates", "uses each component at most once", len(set(known)) == len(known), ""),
        ("starts_with_sources", "starts from the sources", bool(known) and known[0] == "sources", ""),
        ("order_valid", "information flows forward (no stage needs something produced later)", layers == sorted(layers), ""),
        ("keeps_timestamp", "keeps timestamp (time alignment happens before analysis)",
         dq is not None and all(dq < a for a in analysis_positions) and "discard_timestamps" not in faults,
         "timestamps are discarded" if "discard_timestamps" in faults else ""),
        ("preserves_unknown", "preserves unknown state (stale/missing is not turned into 0)",
         dq is not None and "unknown_to_zero" not in faults,
         "unknown values are converted to 0" if "unknown_to_zero" in faults else ""),
        ("has_signal_checks", "examines level, trend and disagreement", "signal_checks" in known, ""),
        ("has_evidence_layer", "has an evidence layer after the analysis", after("evidence_ledger", "signal_checks"), ""),
        ("has_response_layer", "has a response layer after the evidence layer",
         after("response_policy", "evidence_ledger") and "detector_direct_action" not in faults,
         "a detector can issue a severe action directly" if "detector_direct_action" in faults else ""),
        ("has_action", "has an action / monitoring stage after the response layer", after("action_monitoring", "response_policy"), ""),
        ("records_outcome", "records the outcome for later evaluation", after("outcome_feedback", "action_monitoring"), ""),
    ]
    return [{"id": i, "label": label, "passed": bool(ok), "detail": detail} for i, label, ok, detail in checks]


def pipeline_is_valid(state: dict[str, Any]) -> bool:
    return all(c["passed"] for c in validate_pipeline(state))


def build_graph(state: dict[str, Any]) -> dict[str, Any]:
    """Nodes/edges generated from the learner's actual selections (and any injected fault) - never a fixed picture."""
    stages = [s for s in state.get("stages", []) if s in CATALOG]
    faults = set(state.get("faults", []))
    nodes = []
    for i, cid in enumerate(stages):
        attrs: dict[str, Any] = {}
        if cid == "data_quality":
            attrs = {"timestamps_kept": "discard_timestamps" not in faults, "unknown_preserved": "unknown_to_zero" not in faults}
        if cid in ("evidence_ledger", "response_policy"):
            attrs = {"bypassed": "detector_direct_action" in faults}
        nodes.append({"id": cid, "order": i, "label": CATALOG[cid]["label"], "readiness": CATALOG[cid]["readiness"], "attrs": attrs})
    edges = [{"src": a, "dst": b, "kind": "flow"} for a, b in zip(stages, stages[1:])]
    if "detector_direct_action" in faults and "signal_checks" in stages and "action_monitoring" in stages:
        edges.append({"src": "signal_checks", "dst": "action_monitoring", "kind": "bypass"})
    if "outcome_feedback" in stages:
        target = "response_policy" if "response_policy" in stages else ("evidence_ledger" if "evidence_ledger" in stages else None)
        if target and stages.index("outcome_feedback") > stages.index(target):
            edges.append({"src": "outcome_feedback", "dst": target, "kind": "feedback"})
    return {"nodes": nodes, "edges": edges}


def inject_fault(state: dict[str, Any], fault_id: str) -> dict[str, Any]:
    if fault_id not in FAULTS:
        raise KeyError(f"unknown fault {fault_id!r}")
    faults = list(state.get("faults", []))
    if fault_id not in faults:
        faults.append(fault_id)
    return new_state(state.get("stages", []), faults)


def apply_repair(state: dict[str, Any], fault_id: str, repair_id: str) -> tuple[dict[str, Any], bool]:
    """Returns (new_state, effective). Only the matching repair removes the fault; any other leaves it exactly as it was."""
    options = {rid: ok for rid, _label, ok in REPAIRS.get(fault_id, [])}
    if repair_id not in options:
        raise KeyError(f"unknown repair {repair_id!r} for fault {fault_id!r}")
    if not options[repair_id]:
        return new_state(state.get("stages", []), state.get("faults", [])), False
    return new_state(state.get("stages", []), [f for f in state.get("faults", []) if f != fault_id]), True


def trace_value(state: dict[str, Any], scenario_id: str = "A") -> dict[str, Any]:
    """Follow one scenario's evidence through the pipeline as actually built. Returns {steps, final_response, final_text}."""
    s = sc.get_scenario(scenario_id)
    stages = [c for c in state.get("stages", []) if c in CATALOG]
    faults = set(state.get("faults", []))
    default = model.run_policy(s)
    smoke_true = sc.smoke_state(s)
    steps: list[dict[str, str]] = []

    def add(component: str, status: str, text: str) -> None:
        steps.append({"component": component, "status": status, "text": text})

    add("sources", "ok" if "sources" in stages else "missing",
        f"T07 = {s['t07']:.1f} °C at {sc.time_label(s, 0)} (sensor, fresh); T03 = {s['t03']:.1f} °C" if "sources" in stages
        else "no source stage: nothing enters the pipeline")
    if "data_quality" not in stages:
        add("data_quality", "missing", "no data-quality stage: readings enter analysis with no freshness or time check")
    else:
        parts = []
        parts.append("timestamp DISCARDED" if "discard_timestamps" in faults else f"timestamp {sc.time_label(s, 0)} preserved")
        if "unknown_to_zero" in faults and smoke_true == "unknown":
            parts.append("smoke unknown -> converted to 0 (the unknown state is lost)")
        else:
            parts.append(f"smoke state: {smoke_true.replace('_', ' ')}")
        degraded = "discard_timestamps" in faults or ("unknown_to_zero" in faults)
        add("data_quality", "degraded" if degraded else "ok", "; ".join(parts))
    if "signal_checks" not in stages:
        add("signal_checks", "missing", "no signal checks: no level, trend or disagreement information is produced")
    else:
        bits = [f"level: A = {model.threshold_alert(s['t07'], sc.DEFAULT_THRESHOLD_C)} "
                f"({s['t07']:.1f} ≥ {sc.DEFAULT_THRESHOLD_C:.1f} is {'true' if s['t07'] >= sc.DEFAULT_THRESHOLD_C else 'false'})",
                f"disagreement: ΔT = {default['sensor_difference_c']:.1f} °C"]
        rate = default["rate_c_per_min"]
        if "discard_timestamps" in faults and s["trend"]["kind"] != "qualitative":
            bits.append("trend: CANNOT be computed (no timestamps)")
        elif rate is not None:
            bits.append(f"trend: {rate:.1f} °C/min")
        else:
            bits.append(f"trend: {s['trend']['status'].replace('_', ' ')} (qualitative)")
        add("signal_checks", "degraded" if "discard_timestamps" in faults else "ok", "; ".join(bits))
    add("evidence_ledger", "bypassed" if "detector_direct_action" in faults else ("ok" if "evidence_ledger" in stages else "missing"),
        "skipped: the detector output never reaches the evidence layer" if "detector_direct_action" in faults
        else ("evidence kept with source and time; discrepancy between T07 and T03 recorded" if "evidence_ledger" in stages
              else "no evidence layer: evidence is not combined or kept with provenance"))
    if "detector_direct_action" in faults:
        final = model.URGENT if model.threshold_alert(s["t07"], sc.DEFAULT_THRESHOLD_C) else model.MONITOR
        add("response_policy", "bypassed", "skipped: no response policy weighs the evidence")
        final_text = f"the detector's single reading directly triggers {final}" if final == model.URGENT else "no alert, no action"
    elif "response_policy" in stages:
        final = default["response"]
        if "unknown_to_zero" in faults:
            coerced = model.run_policy(s, {"unknown_handling": model.UNKNOWN_AS_ZERO})
            final = coerced["response"]
        add("response_policy", "ok", f"policy response: {final}")
        final_text = f"recommendation: {final}" + (" - refers to the T07/T03 discrepancy, not a known fire" if scenario_id == "A" else "")
    else:
        final = None
        add("response_policy", "missing", "no response layer: nothing turns evidence into a recommendation")
        final_text = "no recommendation can be produced"
    return {"scenario_id": scenario_id, "steps": steps, "final_response": final, "final_text": final_text,
            "unknown_preserved": not ("unknown_to_zero" in faults and smoke_true == "unknown"),
            "rate_available": not ("discard_timestamps" in faults and s["trend"]["kind"] != "qualitative")}


def to_artifact(state: dict[str, Any]) -> dict[str, Any]:
    """The JSON-safe stored form: stable component ids and edges only (faults are never persisted)."""
    graph = build_graph(new_state(state.get("stages", []), []))
    return {"nodes": [{"id": n["id"], "order": n["order"]} for n in graph["nodes"]],
            "edges": [{"src": e["src"], "dst": e["dst"], "kind": e["kind"]} for e in graph["edges"]]}


def state_from_artifact(arch: dict[str, Any]) -> dict[str, Any]:
    nodes = sorted((n for n in arch.get("nodes", []) if isinstance(n, dict) and n.get("id") in CATALOG), key=lambda n: n.get("order", 0))
    return new_state([n["id"] for n in nodes], [])
