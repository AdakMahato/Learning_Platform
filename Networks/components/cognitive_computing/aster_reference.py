"""Independent, hand-derived reference expectations for Cognitive Computing Arc 0.

IMPORTANT: this module imports NOTHING from the production engines (aster_model / aster_scenarios / aster_gates ...). Every expected value was
derived by hand from the design specification (sections 5 and 7) so tests can compare production against an independent source instead of
asking the production code to grade itself. The policy reference below is a deliberately different formulation (a flat decision table with
integer severities) of the same stated rules.
"""

from __future__ import annotations

from fractions import Fraction

# --- hand-derived scenario facts (spec section 5) ------------------------------------------------------------------------------

T07 = {"A": "32.4", "B": "28.4", "C": "25.7", "D": "41.0", "E": "34.0"}
T03 = {"A": "25.1", "B": "28.1", "C": "25.2", "D": "38.7", "E": "25.8"}
SMOKE = {"A": "0", "B": "0", "C": "0", "D": "1", "E": "unknown"}
LOAD = {"A": "1.1", "B": "1.6", "C": "1.0", "D": "2.0", "E": "1.7"}
B_HISTORY = (("02:12", "26.0"), ("02:14", "27.2"), ("02:16", "28.4"))

# Legacy rule at tau = 30.0 (A = 1 iff T07 >= 30.0)
LEGACY_AT_30 = {"A": 1, "B": 0, "C": 0, "D": 1, "E": 1}

# Exact decimal arithmetic by hand:  T07 - T03
DELTA = {k: Fraction(T07[k]) - Fraction(T03[k]) for k in T07}
assert DELTA["A"] == Fraction("7.3") and DELTA["B"] == Fraction("0.3") and DELTA["E"] == Fraction("8.2")
# Scenario B: (28.4 - 26.0) / 4 = 2.4 / 4 = 0.6 degC/min
RATE_B = (Fraction("28.4") - Fraction("26.0")) / Fraction(4)
assert RATE_B == Fraction("0.6")
RATE_E_STATED = Fraction("1.2")

# Expected layered response under the starter policy defaults (spec section 7 / prompt section 8, M7)
POLICY_DEFAULT = {"A": "INSPECT / VERIFY", "B": "URGENT INVESTIGATION", "C": "MONITOR", "D": "URGENT INVESTIGATION", "E": "URGENT INVESTIGATION"}
# Which rule ids must have fired (prefix only) under the defaults
FIRED_DEFAULT = {"A": {"R5"}, "B": {"R2", "R5"}, "C": {"R6"}, "D": {"R1", "R2", "R5"}, "E": {"R2", "R3", "R4", "R5"}}

# Illustrative teaching constants as stated in the implementation prompt / chosen after reading the spec
LARGE_DELTA = Fraction("5.0")
RISING_RATE = Fraction("0.5")
LOAD_RANGE = (Fraction("0.8"), Fraction("1.5"))


def legacy(t07: str | Fraction, tau: str | Fraction) -> int:
    """Inclusive threshold, written from the definition A = 1 if T07 >= tau."""
    return 1 if Fraction(t07) >= Fraction(tau) else 0


def policy_level(*, t07, t03, tau, smoke, load, trend, report, use_trend=True, use_corr=True, unknown="preserve", single="INSPECT / VERIFY") -> int:
    """Severity 0/1/2 as a flat decision table (independent of the production rule list).

    smoke: "0" | "1" | "unknown".  trend: ("rate", Fraction) | ("status", "flat"|"stable"|"rising"|"rapidly_rising").
    report: bool (concerning).
    """
    sm = smoke
    if sm == "unknown" and unknown == "zero":
        sm = "0"
    threshold = legacy(t07, tau) == 1
    delta_big = use_corr and abs(Fraction(t07) - Fraction(t03)) >= LARGE_DELTA
    if use_trend:
        trending = (trend[1] >= RISING_RATE) if trend[0] == "rate" else (trend[1] in ("rising", "rapidly_rising"))
    else:
        trending = False
    ld = Fraction(load)
    load_bad = use_corr and (ld < LOAD_RANGE[0] or ld > LOAD_RANGE[1])
    rep = use_corr and bool(report)
    anomalies = [threshold, delta_big, trending, load_bad, rep]
    independent = sum([trending, load_bad, rep])

    sev = 0
    if sm == "1":
        sev = 2
    if trending and load_bad and rep:
        sev = 2
    if sm == "unknown":
        sev = max(sev, 2 if independent >= 2 else 1)
    if any(anomalies):
        lone = sum(anomalies) == 1
        sev = max(sev, (2 if single == "URGENT INVESTIGATION" else 1) if lone else 1)
    return sev


LEVEL_NAMES = {0: "MONITOR", 1: "INSPECT / VERIFY", 2: "URGENT INVESTIGATION"}

# Responses that must hold for the canonical scenarios, restated as table rows for the oracle (inputs in the same hand-written form)
CANONICAL_INPUTS = {
    "A": dict(t07="32.4", t03="25.1", smoke="0", load="1.1", trend=("status", "flat"), report=False),
    "B": dict(t07="28.4", t03="28.1", smoke="0", load="1.6", trend=("rate", RATE_B), report=True),
    "C": dict(t07="25.7", t03="25.2", smoke="0", load="1.0", trend=("status", "stable"), report=False),
    "D": dict(t07="41.0", t03="38.7", smoke="1", load="2.0", trend=("status", "rapidly_rising"), report=True),
    "E": dict(t07="34.0", t03="25.8", smoke="unknown", load="1.7", trend=("rate", RATE_E_STATED), report=True),
}


# --- hand-written correct-answer sheets for every gate (typed from the design specification, NOT read from aster_gates) ----------------------

GATE_SHEETS = {
    "m1_first_call": {"call": "verify"},
    "m1_classify": {"rows": {"s1": "observation", "s2": "interpretation", "s3": "system_output", "s4": "action"}},
    "m1_hypothesis": {"status": "uncertain_verify", "evidence": ["A-T07", "A-T03"], "next_check": "probe_position"},
    "m2_states": {"rows": {"fresh_zero": "not_detected", "fresh_detected": "detected", "unknown": "no_claim"}},
    "m2_alignment": {"order": {"first": "0212", "second": "0214", "third": "0216"}, "risk": "false_story"},
    "m2_conflict": {"verdict": "investigate"},
    "m2_requests": {"checks": ["probe_position", "smoke_freshness"], "util_probe_position": "representative", "util_smoke_freshness": "fresh"},
    "m2_ledger": {"rows": {"A-T07": "observation", "A-T03": "observation", "A-smoke": "observation", "A-report": "observation", "A-delta": "derived",
                           "A-rule": "model_output", "A-hyp": "hypothesis", "A-action": "action", "A-log": "later_ground_truth"}},
    "m3_trace": {"input": "32.4", "threshold": "30.0", "comparison": "true", "output": "1", "meaning": "why_alerted"},
    "m3_boundary": {"out": "ALERT"},
    "m3_delta": {"t07": "32.4", "t03": "25.1", "delta": 7.3, "unit": "c"},
    "m3_rate": {"start": "0212", "end": "0216", "change": 2.4, "elapsed": 4.0, "rate": 0.6, "unit": "cpm", "meaning": "below_but_rising"},
    "m3_save": {"threshold": "30.0", "ignores": ["T03", "smoke", "load", "trend", "report"]},
    "m4_predict": {"legacy": "ALERT", "reading": "verify"},
    "m4_reveal": {"later": "bracket"},
    "m4_missed": {"legacy": "NO ALERT", "why": "ignores_context"},
    "m4_terms": {"rows": {"a_severe": "fp", "b_inv": "fn", "c_inv": "tn", "d_inv": "tp"}},
    "m4_counterexample": {"case": "A", "assumption": "single_hot"},
    "m4_commit": {"blank1": "corroboration", "blank2": "overalert", "revised": "uncertain_verify"},
    "m5_match": {"rows": {"n1": "pattern", "n2": "temporal", "n3": "retrieval", "n4": "probabilistic", "n5": "constraint", "n6": "language",
                          "n7": "memory", "n8": "evaluation"}},
    "m5_conscious": {"meaning": "engineered"},
    "m5_gaps": {"gaps": ["corroboration", "trend"], "ev_corroboration": "a_delta", "ev_trend": "b_rate"},
    "m5_save": {"reqs": ["provenance", "freshness", "trend", "independent", "decisions", "evaluate"]},
    "m6_trace_reason": {"why": "evidence"},
    "m6_break": {"rows": {"discard_timestamps": "time", "unknown_to_zero": "unknown", "detector_direct_action": "layer"}},
    "m6_save": {"rows": {"keeps_timestamp": "trend", "preserves_unknown": "absence", "response_layer": "single"}},
    "m7_predict": {"response": "URGENT INVESTIGATION"},
    "m7_compare": {"catches": "B", "softer": "A"},
    "m7_counterexample": {"failure": "unseen", "rule": "R6"},
    "m7_save": {"conclusion": "better_specified"},
    "m8_basis": {"confirm": "yes"},
    "m8_unseen": {"smoke": "unknown", "evidence": ["t07", "delta", "trend", "load", "report"], "response": "inspect", "justification": ["retained"],
                  "next_check": "smoke_fresh", "limitation": "unknown_unresolved"},
    "m8_defense": {"cause": "threshold", "proves": ["emitted", "exceeded"], "blind": "B", "unknown_zero": "invents",
                   "roles": {"context": "data_quality", "provenance": "evidence_ledger", "feedback": "outcome_feedback"},
                   "future": {"reports": "language_extractor", "sequence": "temporal_state", "combine": "belief_update"}},
    "m8_dossier": {"ack": "yes"},
    "m8_improve": {"change": "preserve_stale", "failure_mode": "policy_unknown_unresolved", "tradeoff": "complexity"},
    "m8_reflect": {"changed": "firmer", "causes": ["delta", "rate"]},
    "m8_commit": {"ack": "yes"},
}

STARTER_PIPELINE = ["sources", "data_quality", "signal_checks", "evidence_ledger", "response_policy", "action_monitoring", "outcome_feedback"]

# The order in which a learner meets the gates (a gate may depend on Blueprint content written by earlier ones)
FLOW_ORDER = ["m1_hypothesis", "m2_states", "m2_ledger", "m3_trace", "m3_delta", "m3_rate", "m3_save", "m4_predict", "m4_reveal",
              "m4_counterexample", "m4_commit", "m6_save", "m7_save", "m8_basis", "m8_unseen", "m8_improve", "m8_reflect", "m8_commit"]
