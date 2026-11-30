"""Cognitive Computing Arc 9 - fixtures and fixed wording (pure data; no Streamlit). All networks are SYNTHETIC teaching models of the fictional Aster station."""

from __future__ import annotations

from components.cognitive_computing.cc9_model import Net

DATASET_ID = "NET-1 / BAYES-A (synthetic)"
UNIVERSAL_NOTE = ("Synthetic teaching networks for the fictional Aster station: every probability is a stated teaching value, the arrows are modelling choices and nothing here "
                  "is a measurement of a real plant.")

PRIOR, SENS, FPR = 0.02, 0.95, 0.10                      # BAYES-A

MEANING = {"O": "overload recorded", "F": "fault present", "A": "vibration alarm raised", "T": "heat sensor high"}
_ORDER = ("O", "F", "A", "T")
_PARENTS = {"O": (), "F": ("O",), "A": ("F",), "T": ("F",)}
_CPT = {"O": {(): 0.30}, "F": {(1,): 0.10, (0,): 0.01}, "A": {(1,): 0.95, (0,): 0.10}, "T": {(1,): 0.80, (0,): 0.15}}

NET1 = Net("NET-1", _ORDER, _PARENTS, _CPT, MEANING)
NET_DEP = Net("NET-DEP", _ORDER, {**_PARENTS, "T": ("F", "A")},
              {**_CPT, "T": {(0, 0): 0.10, (0, 1): 0.40, (1, 0): 0.70, (1, 1): 0.90}}, MEANING)
NET_COL = Net("NET-COL", ("F", "M", "A"), {"F": (), "M": (), "A": ("F", "M")},
              {"F": {(): 0.10}, "M": {(): 0.20}, "A": {(0, 0): 0.05, (0, 1): 0.90, (1, 0): 0.90, (1, 1): 0.99}},
              {"F": "fault present", "M": "maintenance activity", "A": "vibration alarm raised"})
NET_S9 = Net("NET-S9", _ORDER, _PARENTS, {"O": {(): 0.50}, "F": {(1,): 0.20, (0,): 0.05}, "A": {(1,): 0.90, (0,): 0.15}, "T": {(1,): 0.70, (0,): 0.10}}, MEANING)
NET_ZERO1 = NET1.with_cpt("T", (0,), 0.0, "NET-ZERO-1")
NET_ZERO2 = NET1.with_cpt("T", (0,), 0.0, "NET-ZERO-2").with_cpt("T", (1,), 0.0, "NET-ZERO-2")
NETS = {n.name: n for n in (NET1, NET_DEP, NET_COL, NET_S9, NET_ZERO1, NET_ZERO2)}

# the three evidence sets of the report (Mission 8)
E1, E2, E3 = {"A": 1, "T": 1}, {"A": 1, "T": 0}, {"A": 1, "T": 0, "O": 1}
EVIDENCE = {"E1": E1, "E2": E2, "E3": E3}
C_INSPECT, C_MISS = 40.0, 500.0

# candidate graphs of Mission 2-S4 and the defect cards of Mission 7-S1
GRAPHS = {"G1": [("O", "F"), ("F", "A"), ("F", "T")], "G2": [("O", "F"), ("F", "A"), ("A", "F")], "G3": [("O", "F"), ("F", "O")]}
TABLES = {"T-OK": (0.95, 0.05), "T-SUM": (0.90, 0.20), "T-NEG": (-0.10, 1.10)}
CARDS = {"C1": "a cycle F -> A -> F", "C2": "a CPT row that sums to 1.10", "C3": "P(T=1 | F=0) = 0 (an overconfident zero)", "C4": "a valid network with a reversed edge (F <- A)"}
CARD_BROKEN = {"C1": True, "C2": True, "C3": True, "C4": False}

REPORT = ["Overload logged (3 hours in 10).", "A bearing fault was found: 1 overloaded hour in 10, 1 other hour in 100.",
          "The vibration alarm sounded in 19 of 20 faulty hours and about 1 in 10 healthy hours.", "The heat sensor read high in 80 % of faulty hours and 15 % of healthy hours."]
CLAIMS = ["F causes A", "A's table is conditioned on F", "F happens before A", "Observing A cannot change belief about F", "Removing F -> A makes A and F independent in the real station"]
SUPPORTED_CLAIM = "A's table is conditioned on F"
SITUATIONS = {"a": "the alarm was not recorded", "b": "a second alarm is wired to the same transducer", "c": "a heat reading is partly driven by the alarm", "d": "the overload log was written after the fault was known"}
TREATMENTS = ["sum out", "do not multiply twice", "model the extra edge", "flag as a limitation"]
