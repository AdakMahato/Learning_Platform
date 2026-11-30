"""Cognitive Computing Arc 11 - fixtures (pure data). All problems are SYNTHETIC teaching schedules and relay layouts of the fictional Aster station."""

from __future__ import annotations

from components.cognitive_computing.cc11_model import Csp

DATASET_ID = "CSP-1..CSP-5, H, HU (synthetic)"
UNIVERSAL_NOTE = "Synthetic teaching problems: repair jobs, time slots and relay channels invented for this course. Node counts and costs are measured on these tiny models only."

SLOTS3 = (1, 2, 3)
CSP1 = Csp("CSP-1", ("P", "V", "S", "C"), {v: SLOTS3 for v in "PVSC"}, (("V", "!=", 1),), (("P", "<", "V"), ("V", "!=", "S"), ("S", "<", "C"), ("P", "!=", "C")))
CSP2 = Csp("CSP-2", ("P", "V", "S", "C"), {v: SLOTS3 for v in "PVSC"}, (), (("P", "<", "V"), ("V", "<", "S"), ("S", "<", "C")))
_E3 = [("R1", "R2"), ("R1", "R3"), ("R2", "R3"), ("R2", "R4"), ("R3", "R4"), ("R3", "R5"), ("R3", "R6"), ("R4", "R5"), ("R5", "R6")]
_R7 = tuple(f"R{i}" for i in range(1, 8))
CSP3 = Csp("CSP-3", _R7, {v: ("A", "B", "C") for v in _R7}, (), tuple((a, "!=", b) for a, b in _E3))
CSP4 = Csp("CSP-4", _R7, {v: ("A", "B", "C") for v in _R7}, (), tuple((a, "!=", b) for a, b in _E3 + [("R1", "R4")]))
_V5 = ("F1", "F2", "F3", "R1", "R2", "R3", "R4")
_CORE = [("R1", "R2"), ("R1", "R3"), ("R1", "R4"), ("R2", "R3"), ("R2", "R4"), ("R3", "R4")]
CSP5 = Csp("CSP-5", _V5, {v: ("A", "B", "C") for v in _V5}, (), tuple((a, "!=", b) for a, b in _CORE))
_J = tuple(f"J{i}" for i in range(1, 7))
H = Csp("H", _J, {v: (1, 2, 3, 4) for v in _J}, (("J3", "!=", 1), ("J6", "!=", 4)),
        (("J1", "<", "J2"), ("J2", "<", "J3"), ("J3", "!=", "J4"), ("J4", "<", "J5"), ("J5", "!=", "J6"), ("J1", "!=", "J6"), ("J2", "!=", "J4")))
HU = H.with_binary("J3", "<", "J1", "HU")
PROBLEMS = {p.name: p for p in (CSP1, CSP2, CSP3, CSP4, CSP5, H, HU)}

SENTENCES = [("The valve supplier arrives after slot 1.", "V!=1"), ("Pump overhaul must come before the valve test.", "P<V"), ("The valve test and sensor swap need the same crew.", "V!=S"),
             ("Calibration follows the sensor swap.", "S<C"), ("Pump overhaul and calibration need the same crew.", "P!=C")]
CATALOGUE = ["V!=1", "P<V", "V!=S", "S<C", "P!=C", "P>V", "V=S", "S>C", "V<S", "C<P"]
JOB_NAMES = {"P": "pump overhaul", "V": "valve test", "S": "sensor swap", "C": "calibration"}
RULE_WORDS = {"V!=1": "the valve supplier arrives after slot 1", "P<V": "pump before valve", "V!=S": "valve and sensor use different windows", "S<C": "sensor before calibration", "P!=C": "pump and calibration use different windows"}
STRATEGIES = {"static / no inference": ("static", "lex", "none"), "static / forward checking": ("static", "lex", "fc"), "MRV + degree / forward checking": ("mrv_deg", "lex", "fc"),
              "MRV + degree + LCV / forward checking": ("mrv_deg", "lcv", "fc")}
VALUE, C_NODE, C_REVISE = 60.0, 0.05, 0.02
