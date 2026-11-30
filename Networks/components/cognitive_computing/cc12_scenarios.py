"""Cognitive Computing Arc 12 - fixtures (pure data). SHUT and GAS are SYNTHETIC closed-world domains: the labels are the supervisors' decisions under a written rule (the domain theory)."""

from __future__ import annotations

from components.cognitive_computing.cc12_model import Domain

DATASET_ID = "SHUT / GAS (synthetic closed worlds)"
UNIVERSAL_NOTE = "Synthetic closed worlds: a label is the supervisors' decision under their written rule, so every accuracy figure measures agreement with that rule - not truth about a real plant."

_VALS = {"vib": ("low", "mid", "high"), "heat": ("normal", "hot"), "load": ("light", "heavy"), "oil": ("clean", "dirty"), "backup": ("up", "down")}
SHUT = Domain("SHUT", ("vib", "heat", "load", "oil", "backup"), _VALS,
              (("Shutdown", ("BearingFailing", "NoBackup")), ("BearingFailing", ("VibHigh", "OilDirty")), ("BearingFailing", ("VibHigh", "HeatHot")), ("NoBackup", ("LoadHeavy",)), ("NoBackup", ("BackupDown",))),
              {"VibHigh": ("vib", "high"), "OilDirty": ("oil", "dirty"), "HeatHot": ("heat", "hot"), "LoadHeavy": ("load", "heavy"), "BackupDown": ("backup", "down")}, "Shutdown")
GAS = Domain("GAS", ("smell", "alarm", "pressure", "door", "fan"),
             {"smell": ("low", "high"), "alarm": ("off", "on"), "pressure": ("steady", "drop"), "door": ("open", "sealed"), "fan": ("on", "off")},
             (("Evacuate", ("GasLeak", "NoVent")), ("GasLeak", ("SmellHigh", "AlarmOn")), ("GasLeak", ("SmellHigh", "PressureDrop")), ("NoVent", ("DoorSealed",)), ("NoVent", ("FanOff",))),
             {"SmellHigh": ("smell", "high"), "AlarmOn": ("alarm", "on"), "PressureDrop": ("pressure", "drop"), "DoorSealed": ("door", "sealed"), "FanOff": ("fan", "off")}, "Evacuate")
# a tiny practice domain used by the instruments (never the gate's own domain)
PLANT = Domain("PLANT", ("temp", "flow", "valve"), {"temp": ("low", "high"), "flow": ("weak", "strong"), "valve": ("open", "shut")},
               (("Trip", ("Overheat",)), ("Trip", ("Blocked",)), ("Overheat", ("TempHigh", "FlowWeak")), ("Blocked", ("ValveShut",))),
               {"TempHigh": ("temp", "high"), "FlowWeak": ("flow", "weak"), "ValveShut": ("valve", "shut")}, "Trip")
DOMAINS = {"SHUT": SHUT, "GAS": GAS, "PLANT": PLANT}

I = SHUT.inst
LOG = [("E1", I("high", "hot", "heavy", "dirty", "up"), True), ("E2", I("high", "hot", "heavy", "clean", "up"), True), ("E3", I("mid", "hot", "heavy", "dirty", "up"), False),
       ("E4", I("high", "normal", "heavy", "clean", "up"), False), ("E5", I("high", "hot", "light", "clean", "down"), True)]
TRAIN = [(x, y) for _, x, y in LOG]
LOG_B = [("L1", I("high", "hot", "heavy", "dirty", "up"), True), ("L2", I("low", "normal", "light", "clean", "up"), False), ("L3", I("mid", "hot", "heavy", "dirty", "up"), False),
         ("L4", I("high", "hot", "heavy", "dirty", "up"), False), ("L5", I("high", "normal", "heavy", "clean", "up"), False), ("L6", I("high", "hot", "light", "clean", "down"), True)]
E6 = I("high", "hot", "heavy", "clean", "up")                                   # same instance as E2, labelled negative
EX7 = I("high", "normal", "heavy", "dirty", "up")
T1, T2 = I("high", "hot", "light", "clean", "up"), I("high", "hot", "heavy", "clean", "down")
HO8 = [I("high", "hot", "light", "dirty", "up"), I("high", "normal", "heavy", "dirty", "down"), I("low", "hot", "heavy", "dirty", "down"), I("high", "normal", "light", "dirty", "down"),
       I("mid", "normal", "light", "clean", "up"), I("high", "hot", "heavy", "dirty", "down"), I("high", "normal", "light", "clean", "down"), I("high", "hot", "light", "clean", "up")]
G = GAS.inst
GAS_LOG = [("G1", G("high", "on", "steady", "sealed", "on"), True), ("G2", G("high", "off", "drop", "sealed", "on"), True), ("G3", G("low", "on", "drop", "sealed", "on"), False),
           ("G4", G("high", "off", "steady", "open", "on"), False), ("G5", G("high", "on", "drop", "open", "off"), True)]
GAS_TRAIN = [(x, y) for _, x, y in GAS_LOG]
CLAUSE_TEXT = ["C1: Shutdown ← BearingFailing ∧ NoBackup", "C2: BearingFailing ← VibHigh ∧ OilDirty", "C3: BearingFailing ← VibHigh ∧ HeatHot", "C4: NoBackup ← LoadHeavy", "C5: NoBackup ← BackupDown"]
LEAKY = ("shutdown_order_issued", "post_incident_report_code")
