"""Cognitive Computing Arc 10 - fixtures (pure data). All cases, stations and layouts are SYNTHETIC teaching records of the fictional Aster station family."""

from __future__ import annotations

from fractions import Fraction as Fr

DATASET_ID = "CASES-10 (synthetic)"
UNIVERSAL_NOTE = "Synthetic teaching archive: nine invented maintenance cases, hand-set weights and rules. Similarity here is arithmetic on stated features, not a measure of real machines."

FEATURES = ("v", "t", "l", "type", "age")
FEATURE_LABELS = {"v": "vibration (mm/s)", "t": "temperature rise (°C)", "l": "load (fraction)", "type": "pump type", "age": "age band (0-3)"}
FEATURE_KIND = {"v": "numeric", "t": "numeric", "l": "numeric", "type": "categorical", "age": "ordinal"}
RANGES = {"v": Fr(10), "t": Fr(40), "l": Fr(1), "age": Fr(3)}
TYPES = ("centrifugal", "piston", "gear")
W = {"v": 3, "t": 2, "l": 1, "type": 2, "age": 1}                      # raw integer weights, sum 9
STALE_DAYS, DUP_SIM, CONTRA_SIM, RETAIN_SIM, CAPACITY = 730, Fr(98, 100), Fr(95, 100), Fr(95, 100), 7
INTERVAL_BOUNDS = (7, 60)
AMBIGUITY = Fr(2, 100)

def _c(days, v, t, l, type_, age, sol, interval, outcome):
    return dict(days=days, v=Fr(v), t=Fr(t), l=Fr(l), type=type_, age=age, sol=sol, interval=interval, outcome=outcome)

CASES = {
    "C1": _c(120, "6.0", 22, "0.80", "centrifugal", 2, "replace_bearing", 30, "success"),
    "C2": _c(300, "5.5", 20, "0.75", "centrifugal", 1, "replace_bearing", 30, "success"),
    "C3": _c(800, "6.5", 12, "0.40", "piston", 2, "rebalance", 14, "success"),
    "C4": _c(60, "2.0", 8, "0.30", "centrifugal", 0, "monitor", 7, "success"),
    "C5": _c(500, "6.2", 21, "0.78", "gear", 2, "replace_bearing", 30, "failure"),
    "C6": _c(900, "4.0", 30, "0.85", "centrifugal", 3, "lubricate", 21, "success"),
    "C7": _c(90, "5.8", 19, "0.70", "centrifugal", 2, "replace_bearing", 30, "failure"),
    "C8": _c(1000, "9.0", 35, "0.95", "piston", 3, "replace_bearing", 10, "success"),
    "C9": _c(100, "5.5", 20, "0.76", "centrifugal", 1, "replace_bearing", 30, "success"),
}
QUERY = dict(v=Fr("5.9"), t=Fr(21), l=Fr("0.77"), type="centrifugal", age=2)             # Station 7
Q2 = dict(v=Fr("7.2"), t=Fr(26), l=Fr("0.88"), type="piston", age=3)                     # Station 12 (held-out)
TRIALS = {"C1": (1, 0), "C7": (0, 1), "C8": (1, 0)}                                      # recorded (successes, failures)
KITS = {"centrifugal": "BK-C", "piston": "BK-P", "gear": "BK-G"}

# analogy layouts: (objects, relations)
ALPHA_OBJ = ["pump", "tank", "sensor", "alarm", "operator"]
ALPHA_REL = [("feeds", "pump", "tank"), ("monitors", "sensor", "pump"), ("triggers", "sensor", "alarm"), ("responds_to", "operator", "alarm"), ("inspects", "operator", "pump")]
S9_OBJ = ["compressor", "reservoir", "gauge", "siren", "technician"]
S9_REL = [("feeds", "compressor", "reservoir"), ("monitors", "gauge", "compressor"), ("triggers", "gauge", "siren"), ("responds_to", "technician", "siren"), ("reads", "technician", "gauge")]
S12_OBJ = ["turbine", "header", "probe", "horn", "crew"]
S12_REL = [("feeds", "turbine", "header"), ("monitors", "probe", "turbine"), ("triggers", "probe", "horn"), ("responds_to", "crew", "horn"), ("inspects", "crew", "turbine")]
LAYOUTS = {"Alpha": (ALPHA_OBJ, ALPHA_REL), "Station 9": (S9_OBJ, S9_REL), "Station 12": (S12_OBJ, S12_REL)}
M_KEY = {"pump": "reservoir", "tank": "compressor", "sensor": "gauge", "alarm": "siren", "operator": "technician"}
M_BEST = {"pump": "compressor", "tank": "reservoir", "sensor": "gauge", "alarm": "siren", "operator": "technician"}

NARRATIVES = [
    "Case C1: the pump shook at 6.0 mm/s and ran 22 degrees hot at 80 % load. The crew replaced the bearing and rechecked after 30 days. It ran clean. Logged 120 days ago by the night shift.",
    "Station 7 report: vibration 5.9 mm/s, temperature up 21 degrees, 77 % load, centrifugal pump, machine in its 6-10-year band.",
    "Case C5: a gear pump with similar readings; the crew fitted a replacement bearing, but it failed within two weeks. Logged 500 days ago.",
]
ROLES = ["problem", "context", "solution", "outcome", "provenance"]
