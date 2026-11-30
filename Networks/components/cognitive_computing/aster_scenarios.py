"""Canonical, deterministic synthetic data for Cognitive Computing Arc 0 ("The Case of Aster's Unreliable Alarm").

Single source of truth: every plot, table, explanation, policy run and test that talks about a scenario reads it from here.
Pure data - no Streamlit, no plotting.

Aster is a fictional teaching scenario. These rules are not suitable for real safety-critical deployment.

Time convention: each scenario has one decision time (t = 0, in minutes). Earlier history uses negative minutes. A clock label is
given only where the design specification gives one (A: 02:17, B: 02:16); other scenarios are labelled relative to decision time.
"""

from __future__ import annotations

from typing import Any

FICTIONAL_NOTE = "Aster is a fictional teaching scenario. These rules are not suitable for real safety-critical deployment."

# --- Signals ----------------------------------------------------------------------------------------------------

SIGNALS: dict[str, dict[str, str]] = {
    "T07": {"label": "T07 temperature (east exhaust path)", "unit": "°C", "kind": "numeric",
            "caution": "Probe position may not represent the equipment-room core temperature."},
    "T03": {"label": "T03 temperature (equipment-room core)", "unit": "°C", "kind": "numeric",
            "caution": "A second sensor helps compare observations; it is not automatically infallible."},
    "smoke": {"label": "Smoke detector", "unit": "", "kind": "tri_state",
              "caution": "0 is a valid reading; unknown is not a zero."},
    "load_kw": {"label": "Electrical load", "unit": "kW", "kind": "numeric",
                "caution": "Context is relative to the station's usual operating range."},
    "t07_rate": {"label": "T07 recent trend", "unit": "°C/min", "kind": "derived",
                 "caution": "A trend estimate depends on timestamps and valid readings."},
    "operator_report": {"label": "Operator report", "unit": "", "kind": "text",
                        "caution": "A report is evidence with a source and a timestamp, not ground truth."},
    "maintenance_log": {"label": "Maintenance log (later record)", "unit": "", "kind": "text",
                        "caution": "Later knowledge may explain an earlier event but was not available at decision time."},
}

# Illustrative teaching constants (NOT safety-calibrated standards).
DEFAULT_THRESHOLD_C = 30.0
THRESHOLD_MIN_C = 24.0
THRESHOLD_MAX_C = 42.0
THRESHOLD_STEP_C = 0.5
LOAD_NORMAL_RANGE_KW = (0.8, 1.5)      # "usual operating range" for the teaching station
LARGE_DELTA_C = 5.0                    # |T07 - T03| at or above this counts as a large sensor disagreement
RISING_RATE_C_PER_MIN = 0.5            # numeric T07 rate at or above this counts as a concerning rise

SCENARIO_IDS = ("A", "B", "C", "D", "E")
SEEN_SCENARIO_IDS = ("A", "B", "C", "D")
UNSEEN_SCENARIO_ID = "E"

# smoke freshness: "fresh" reading (value 0 or 1) or "stale" (value is None -> unknown). Never coerce unknown to 0.
# trend.kind: "numeric_from_history" | "stated_rate" | "qualitative"

SCENARIOS: dict[str, dict[str, Any]] = {
    "A": {
        "id": "A",
        "title": "The 02:17 alarm",
        "clock_label": "02:17",
        "decision_clock": "02:17",
        "t07": 32.4, "t03": 25.1,
        "t07_history": ((0, 32.4),),
        "t03_history": ((0, 25.1),),
        "smoke": {"value": 0, "fresh": True},
        "load_kw": 1.1,
        "trend": {"kind": "qualitative", "status": "flat", "rate_c_per_min": None,
                  "note": "approximately flat; no numeric history is stored, so no rate is computed"},
        "report": {"text": "Warm air near the east vent. No visible smoke.", "concerning": False, "t": 0},
        "later_record": {"text": "Service log: the T07 bracket had loosened and the probe had moved toward the warm exhaust path. "
                                 "The reading was a genuine local temperature, but no longer a reliable proxy for the room's core temperature.",
                         "kind": "maintenance_log"},
        "hindsight": {"label": "sensor_placement_fault",
                      "text": "Probe displaced toward the exhaust path; no confirmed severe event.",
                      "needs_investigation": True, "severe_event": False},
        "t07_placement_verified": False,
        "hypothesis_text": "There is a fire in the equipment room.",
        "proposed_action": "Verify T07 probe placement and keep monitoring.",
    },
    "B": {
        "id": "B",
        "title": "A developing thermal problem",
        "clock_label": "02:16",
        "decision_clock": "02:16",
        "t07": 28.4, "t03": 28.1,
        "t07_history": ((-4, 26.0), (-2, 27.2), (0, 28.4)),
        "t03_history": ((0, 28.1),),
        "smoke": {"value": 0, "fresh": True},
        "load_kw": 1.6,
        "trend": {"kind": "numeric_from_history", "status": "rising", "rate_c_per_min": None,
                  "note": "computed from the three T07 readings 02:12-02:16"},
        "report": {"text": "Faint unusual chemical smell near the battery connector.", "concerning": True, "t": 0},
        "later_record": {"text": "Later investigation: a developing heating problem at the battery connector. "
                                 "(T07 had been verified as correctly positioned in this separate incident.)",
                         "kind": "investigation_finding"},
        "hindsight": {"label": "developing_battery_connector_heating",
                      "text": "Developing battery-connector heating problem.",
                      "needs_investigation": True, "severe_event": False},
        "t07_placement_verified": True,
        "history_clock": {-4: "02:12", -2: "02:14", 0: "02:16"},
    },
    "C": {
        "id": "C",
        "title": "Routine operation",
        "clock_label": None,
        "decision_clock": None,
        "t07": 25.7, "t03": 25.2,
        "t07_history": ((0, 25.7),),
        "t03_history": ((0, 25.2),),
        "smoke": {"value": 0, "fresh": True},
        "load_kw": 1.0,
        "trend": {"kind": "qualitative", "status": "stable", "rate_c_per_min": None,
                  "note": "approximately stable; no numeric history is stored"},
        "report": {"text": "Routine equipment cycle; no unusual observation.", "concerning": False, "t": 0},
        "later_record": None,
        "hindsight": {"label": "routine_operation", "text": "Routine operation.",
                      "needs_investigation": False, "severe_event": False},
        "t07_placement_verified": True,
    },
    "D": {
        "id": "D",
        "title": "Corroborated severe event",
        "clock_label": None,
        "decision_clock": None,
        "t07": 41.0, "t03": 38.7,
        "t07_history": ((0, 41.0),),
        "t03_history": ((0, 38.7),),
        "smoke": {"value": 1, "fresh": True},
        "load_kw": 2.0,
        "trend": {"kind": "qualitative", "status": "rapidly_rising", "rate_c_per_min": None,
                  "note": "rapidly increasing; no numeric rate is given for this case"},
        "report": {"text": "Visible smoke from the equipment compartment.", "concerning": True, "t": 0},
        "later_record": None,
        "hindsight": {"label": "confirmed_severe_thermal_event", "text": "Confirmed severe thermal event (synthetic label).",
                      "needs_investigation": True, "severe_event": True},
        "t07_placement_verified": True,
    },
    "E": {
        "id": "E",
        "title": "Missing evidence (unseen case)",
        "clock_label": None,
        "decision_clock": None,
        "t07": 34.0, "t03": 25.8,
        "t07_history": ((0, 34.0),),
        "t03_history": ((0, 25.8),),
        "smoke": {"value": None, "fresh": False},       # stale -> UNKNOWN
        "load_kw": 1.7,
        "trend": {"kind": "stated_rate", "status": "rising", "rate_c_per_min": 1.2,
                  "note": "rising at about 1.2 °C/min (stated approximately; history not stored)"},
        "report": {"text": "Faint chemical smell; smoke status unavailable on the console.", "concerning": True, "t": 0},
        "later_record": None,
        "hindsight": None,                                 # intentionally NO hidden ground truth
        "t07_placement_verified": None,
    },
}

# Scenario B's trend is computed, not stored: the rate comes from aster_model.rate_of_change over t07_history.


def get_scenario(scenario_id: str) -> dict[str, Any]:
    try:
        return SCENARIOS[scenario_id]
    except KeyError as exc:
        raise KeyError(f"Unknown Aster scenario id {scenario_id!r}; expected one of {SCENARIO_IDS}") from exc


def smoke_state(scenario: dict[str, Any]) -> str:
    """'fresh_zero' | 'fresh_detected' | 'unknown'. A stale reading is ALWAYS unknown, whatever its stored value."""
    smoke = scenario["smoke"]
    if not smoke["fresh"] or smoke["value"] is None:
        return "unknown"
    return "fresh_detected" if smoke["value"] == 1 else "fresh_zero"


def time_label(scenario: dict[str, Any], minute: int) -> str:
    """Human label for a relative minute: clock time where the design gives one, else 'decision time' / 't-N min'."""
    clock = scenario.get("history_clock", {}).get(minute)
    if clock:
        return clock
    if minute == 0:
        return scenario["decision_clock"] or "decision time"
    return f"t{minute:+d} min"
