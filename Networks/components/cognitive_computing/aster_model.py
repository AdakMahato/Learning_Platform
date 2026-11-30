"""Pure computations for Cognitive Computing Arc 0: the legacy threshold rule, sensor difference, rate of change, and the layered
teaching response policy. No Streamlit, no plotting - everything here is deterministic and testable without a browser.

The layered policy is a small, transparent TEACHING policy. It is not a trained classifier and not a safety system. The extra
thresholds it needs (aster_scenarios.LARGE_DELTA_C, RISING_RATE_C_PER_MIN, LOAD_NORMAL_RANGE_KW) are illustrative named constants.
"""

from __future__ import annotations

import math
from typing import Any

from components.cognitive_computing import aster_scenarios as sc

POLICY_VERSION = "starter_policy_v1"

MONITOR = "MONITOR"
INSPECT = "INSPECT / VERIFY"
URGENT = "URGENT INVESTIGATION"
RESPONSE_LEVELS = (MONITOR, INSPECT, URGENT)
RESPONSE_RANK = {MONITOR: 0, INSPECT: 1, URGENT: 2}

UNKNOWN_PRESERVE = "preserve_unknown"
UNKNOWN_AS_ZERO = "treat_unknown_as_zero"     # deliberately available so the learner can see why it is wrong

DEFAULT_SETTINGS: dict[str, Any] = {
    "threshold_c": sc.DEFAULT_THRESHOLD_C,
    "use_trend": True,
    "use_corroboration": True,
    "unknown_handling": UNKNOWN_PRESERVE,
    "single_discrepant_response": INSPECT,
}
SINGLE_DISCREPANT_OPTIONS = (INSPECT, URGENT)      # a lone discrepancy may never be mapped down to MONITOR
UNKNOWN_HANDLING_OPTIONS = (UNKNOWN_PRESERVE, UNKNOWN_AS_ZERO)


# --- primitives ----------------------------------------------------------------------------------------------------

def _clean(x: float) -> float:
    """Remove binary floating-point residue (32.4 - 25.1 -> 7.3, not 7.299999999999997)."""
    return round(x, 9) + 0.0


def require_finite(value: Any, name: str = "value") -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return float(value)


def threshold_alert(t07_c: float, threshold_c: float) -> int:
    """A(T07) = 1 if T07 >= threshold else 0. The comparison is INCLUSIVE."""
    t = require_finite(t07_c, "T07")
    tau = require_finite(threshold_c, "threshold")
    return 1 if t >= tau else 0


def threshold_trace(t07_c: float, threshold_c: float) -> list[dict[str, str]]:
    t = require_finite(t07_c, "T07")
    tau = require_finite(threshold_c, "threshold")
    out = threshold_alert(t, tau)
    holds = out == 1
    return [
        {"step": "input", "text": f"T07 = {t:.1f} °C"},
        {"step": "threshold", "text": f"τ = {tau:.1f} °C"},
        {"step": "comparison", "text": f"{t:.1f} ≥ {tau:.1f} is {'true' if holds else 'false'}"},
        {"step": "output", "text": f"A = {out}  ({'the rule emits an alert' if holds else 'this rule does not emit the alert'})"},
        {"step": "limit", "text": "This explains why the software alerted (or not). It does not identify the physical cause, "
                                  "and A = 0 does not prove the room is safe."},
    ]


def sensor_difference(t07_c: float, t03_c: float) -> float:
    """Signed difference ΔT = T07 - T03, in °C."""
    return _clean(require_finite(t07_c, "T07") - require_finite(t03_c, "T03"))


def rate_of_change(t_start_min: float, t_end_min: float, temp_start_c: float, temp_end_c: float) -> float:
    """r = (T_end - T_start) / (t_end - t_start), in °C/min. Zero or negative elapsed time is rejected, never divided."""
    ts = require_finite(t_start_min, "start time")
    te = require_finite(t_end_min, "end time")
    elapsed = te - ts
    if elapsed <= 0:
        raise ValueError(f"elapsed time must be positive, got {elapsed} min (end must be later than start)")
    return _clean((require_finite(temp_end_c, "end temperature") - require_finite(temp_start_c, "start temperature")) / elapsed)


def history_rate(history: tuple[tuple[int, float], ...] | list) -> float:
    """Interval rate between the first and last reading of a (minute, °C) history. Needs two valid, time-ordered readings."""
    pts = list(history)
    if len(pts) < 2:
        raise ValueError("a rate needs at least two readings")
    (t0, v0), (t1, v1) = pts[0], pts[-1]
    return rate_of_change(t0, t1, v0, v1)


def scenario_rate(scenario: dict[str, Any]) -> tuple[float | None, str | None]:
    """The numeric T07 rate for a scenario, or (None, warning). Never fabricates a number: qualitative trends stay qualitative."""
    trend = scenario["trend"]
    if trend["kind"] == "stated_rate":
        return trend["rate_c_per_min"], None
    if trend["kind"] == "numeric_from_history":
        try:
            return history_rate(scenario["t07_history"]), None
        except (ValueError, TypeError) as exc:
            return None, f"trend unavailable: {exc}"
    return None, None


def load_is_abnormal(load_kw: float) -> bool:
    lo, hi = sc.LOAD_NORMAL_RANGE_KW
    v = require_finite(load_kw, "load")
    return v < lo or v > hi


# --- legacy and layered policies ---------------------------------------------------------------------------------------

def run_legacy(scenario: dict[str, Any], threshold_c: float = sc.DEFAULT_THRESHOLD_C) -> dict[str, Any]:
    out = threshold_alert(scenario["t07"], threshold_c)
    return {"alert": out, "output": "ALERT" if out else "NO ALERT", "uses": ["T07"],
            "ignores": ["T03", "smoke", "load_kw", "trend", "operator_report"]}


def validate_settings(settings: dict[str, Any] | None) -> dict[str, Any]:
    merged = dict(DEFAULT_SETTINGS)
    merged.update(settings or {})
    tau = require_finite(merged["threshold_c"], "threshold_c")
    if not (sc.THRESHOLD_MIN_C <= tau <= sc.THRESHOLD_MAX_C):
        raise ValueError(f"threshold_c must be within {sc.THRESHOLD_MIN_C}-{sc.THRESHOLD_MAX_C} °C, got {tau}")
    if merged["unknown_handling"] not in UNKNOWN_HANDLING_OPTIONS:
        raise ValueError(f"unknown_handling must be one of {UNKNOWN_HANDLING_OPTIONS}")
    if merged["single_discrepant_response"] not in SINGLE_DISCREPANT_OPTIONS:
        raise ValueError(f"single_discrepant_response must be one of {SINGLE_DISCREPANT_OPTIONS}")
    merged["threshold_c"] = tau
    merged["use_trend"] = bool(merged["use_trend"])
    merged["use_corroboration"] = bool(merged["use_corroboration"])
    return merged


def _trend_concerning(scenario: dict[str, Any], rate: float | None) -> tuple[bool, str]:
    trend = scenario["trend"]
    if rate is not None:
        return rate >= sc.RISING_RATE_C_PER_MIN, f"rate {rate:.1f} °C/min (concerning at ≥ {sc.RISING_RATE_C_PER_MIN} °C/min)"
    status = trend["status"]
    return status in ("rising", "rapidly_rising"), f"trend is {status.replace('_', ' ')} (qualitative, no numeric rate)"


def run_policy(scenario: dict[str, Any], settings: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run the layered teaching policy on one scenario. Deterministic: same scenario + settings -> identical result."""
    st = validate_settings(settings)
    tau = st["threshold_c"]
    t07 = require_finite(scenario["t07"], "T07")
    t03 = require_finite(scenario["t03"], "T03")
    delta = sensor_difference(t07, t03)
    rate, warning = scenario_rate(scenario)
    warnings = [warning] if warning else []

    smoke_true_state = sc.smoke_state(scenario)
    coerced = st["unknown_handling"] == UNKNOWN_AS_ZERO and smoke_true_state == "unknown"
    smoke_state = "fresh_zero" if coerced else smoke_true_state
    if coerced:
        warnings.append("unknown smoke was converted to 0: the policy can no longer tell 'not detected' from 'no fresh reading'")

    threshold_crossed = threshold_alert(t07, tau) == 1
    corr = st["use_corroboration"]
    trend_flag, trend_text = _trend_concerning(scenario, rate)
    trend_on = st["use_trend"] and trend_flag
    large_delta = corr and abs(delta) >= sc.LARGE_DELTA_C
    load_flag = corr and load_is_abnormal(scenario["load_kw"])
    report_flag = corr and bool(scenario["report"]["concerning"])

    conditions = {
        "threshold_crossed": {"fired": threshold_crossed, "text": f"T07 {t07:.1f} °C {'≥' if threshold_crossed else '<'} τ {tau:.1f} °C",
                              "evidence": ["T07"]},
        "large_sensor_difference": {"fired": large_delta,
                                    "text": (f"|ΔT| = |{t07:.1f} - {t03:.1f}| = {abs(delta):.1f} °C "
                                             f"({'≥' if abs(delta) >= sc.LARGE_DELTA_C else '<'} {sc.LARGE_DELTA_C} °C)") if corr
                                    else "sensor comparison not considered (corroboration off)",
                                    "evidence": ["T07", "T03"]},
        "concerning_trend": {"fired": trend_on,
                             "text": trend_text if st["use_trend"] else "trend not considered (setting off)",
                             "evidence": ["t07_rate"]},
        "abnormal_load": {"fired": load_flag,
                          "text": (f"load {scenario['load_kw']:.1f} kW vs usual {sc.LOAD_NORMAL_RANGE_KW[0]}-{sc.LOAD_NORMAL_RANGE_KW[1]} kW")
                          if corr else "load not considered (corroboration off)",
                          "evidence": ["load_kw"]},
        "concerning_report": {"fired": report_flag,
                              "text": ("operator report is concerning" if scenario["report"]["concerning"] else "operator report is not concerning")
                              if corr else "operator report not considered (corroboration off)",
                              "evidence": ["operator_report"]},
    }
    anomaly_names = [k for k, v in conditions.items() if v["fired"]]
    independent = [k for k in ("concerning_trend", "abnormal_load", "concerning_report") if conditions[k]["fired"]]
    smoke_unknown = smoke_state == "unknown"

    rules: list[dict[str, Any]] = []

    def rule(rid: str, level: str, fired: bool, reason: str, evidence: list[str]) -> None:
        rules.append({"id": rid, "level": level, "fired": fired, "reason": reason, "evidence_used": evidence if fired else []})

    rule("R1_fresh_smoke_detected", URGENT, smoke_state == "fresh_detected",
         "fresh smoke detection" if smoke_state == "fresh_detected" else f"smoke state is {smoke_state.replace('_', ' ')}", ["smoke"])
    r2 = len(independent) == 3
    rule("R2_corroborated_combination", URGENT, r2,
         "rising trend + abnormal load + concerning report co-occur" if r2 else f"{len(independent)} of 3 corroborating conditions present",
         ["t07_rate", "load_kw", "operator_report"])
    r3 = smoke_unknown and len(independent) >= 2
    rule("R3_unknown_with_independent_risk", URGENT, r3,
         f"smoke is UNKNOWN and {len(independent)} independent risk signals are present (unknown state retained)" if r3
         else "needs unknown smoke plus at least 2 independent risk signals", ["smoke", *[conditions[k]["evidence"][0] for k in independent]])
    rule("R4_unknown_critical_evidence", INSPECT, smoke_unknown,
         "smoke is UNKNOWN (no fresh reading): verify and keep monitoring; it is not a negative measurement" if smoke_unknown
         else "no critical evidence is unknown", ["smoke"])
    single = len(anomaly_names) == 1
    r5_level = st["single_discrepant_response"] if single else INSPECT
    rule("R5_anomaly_present", r5_level, bool(anomaly_names),
         (f"anomaly condition(s): {', '.join(anomaly_names)}" + (" (single discrepant reading: mapped per setting)" if single else ""))
         if anomaly_names else "no anomaly condition fired",
         sorted({e for k in anomaly_names for e in conditions[k]["evidence"]}))
    any_fired = any(r["fired"] for r in rules)
    rule("R6_no_anomaly", MONITOR, not any_fired, "no anomaly and no critical unknowns" if not any_fired else "another rule fired",
         ["T07", "T03", "smoke", "load_kw", "operator_report"])

    fired = [r for r in rules if r["fired"]]
    response = max((r["level"] for r in fired), key=lambda lv: RESPONSE_RANK[lv])
    evidence_used = sorted({e for r in fired for e in r["evidence_used"]}, key=_SIGNAL_ORDER.index)
    considered = {"T07", "smoke"}
    if corr:
        considered |= {"T03", "load_kw", "operator_report"}
    if st["use_trend"]:
        considered.add("t07_rate")
    unknowns = ["smoke"] if smoke_true_state == "unknown" else []
    return {
        "scenario_id": scenario["id"], "policy_version": POLICY_VERSION, "settings": st,
        "conditions": conditions, "rules": rules, "fired_rule_ids": [r["id"] for r in fired],
        "response": response, "response_rank": RESPONSE_RANK[response],
        "evidence_used": evidence_used,
        "evidence_ignored": [s for s in _SIGNAL_ORDER if s not in considered],
        "unknowns": unknowns, "unknown_preserved": smoke_state == smoke_true_state,
        "smoke_state_true": smoke_true_state, "smoke_state_used": smoke_state,
        "sensor_difference_c": delta, "rate_c_per_min": rate,
        "legacy": run_legacy(scenario, tau),
        "warnings": warnings,
    }


_SIGNAL_ORDER = ["T07", "T03", "smoke", "load_kw", "t07_rate", "operator_report"]


def run_policy_by_id(scenario_id: str, settings: dict[str, Any] | None = None) -> dict[str, Any]:
    return run_policy(sc.get_scenario(scenario_id), settings)


def decision_trace(result: dict[str, Any]) -> list[dict[str, Any]]:
    """Deterministic step list for the policy lab's step-through: one step per rule in priority order, plus the final response."""
    steps = []
    for n, r in enumerate(result["rules"], start=1):
        so_far = [x["level"] for x in result["rules"][:n] if x["fired"]]
        steps.append({"n": n, "rule": r["id"], "fired": r["fired"], "level": r["level"], "reason": r["reason"],
                      "running_response": max(so_far, key=lambda lv: RESPONSE_RANK[lv]) if so_far else "(none yet)"})
    steps.append({"n": len(steps) + 1, "rule": "FINAL", "fired": True, "level": result["response"],
                  "reason": f"highest fired level wins -> {result['response']}", "running_response": result["response"]})
    return steps


def unknown_preserved(result: dict[str, Any]) -> bool:
    """True when every unknown input stayed unknown in this run (none coerced)."""
    return result["smoke_state_used"] == result["smoke_state_true"]
