"""Cognitive Computing Arc 14 - fixtures (pure data). R14 and R15 are SYNTHETIC maintenance reports; the lexicon, patterns and story graph are small hand-written resources."""

from __future__ import annotations

DATASET_ID = "R14 / R15 (synthetic reports)"
UNIVERSAL_NOTE = "Synthetic maintenance reports and tiny hand-written resources: a keyword list, a sentiment lexicon and a story graph. These workflows are rule-based and do not understand language."

R14 = [
    "At 06:40 the operator Rao reported a leak near the valve of pump 7.",
    "The vibration alarm sounded at 06:42 and the heat gauge read high.",
    "Operator Rao closed the valve at 06:45, but the leak continued.",
    "The leak was not serious at first.",
    "By 07:10 the tank pressure dropped, which is very dangerous.",
    "Technician Mehta inspected the pump with the gauge at 07:20.",
    "The pump is stable now and the repair was successful.",
    "However the alarm sounded again at 08:05, and the crew is worried.",
    "Technician Mehta replaced the bearing and the pump ran smoothly.",
    "The tank pressure is normal and the station is safe.",
]
R15 = [
    "At 21:05 technician Iyer reported a fault near the compressor of station 12.",
    "The pressure gauge read very high and the alarm sounded at 21:07.",
    "Operator Das opened the vent at 21:12 and the pressure fell.",
    "The fault was not severe, but the crew was worried.",
    "Technician Iyer inspected the compressor with the probe at 21:30.",
    "The compressor is stable and the repair was successful.",
    "However the alarm sounded again at 22:15.",
    "The station is safe now.",
]
STOP = frozenset({"the", "a", "an", "of", "at", "by", "to", "and", "is", "was", "in", "near", "with", "which", "but", "now", "as", "are", "were", "be", "however", "first", "again", "read", "ran"})
DEVICES = ("pump", "valve", "gauge", "tank", "bearing", "compressor", "vent", "probe", "station")
INCIDENTS = ("leak", "fault", "alarm sounded")
ACTIONS = ("reported", "closed", "inspected", "replaced", "opened")
LEX = {"stable": 1, "successful": 2, "smoothly": 1, "safe": 2, "normal": 1, "leak": -1, "fault": -1, "dangerous": -2, "worried": -2, "serious": -2, "severe": -2, "continued": -1, "dropped": -1}
NEGATORS = frozenset({"not"})
INTENSIFIERS = {"very": 1.5}
HUM15 = ["negative", "negative", "neutral", "negative", "neutral", "positive", "negative", "positive"]
GOLD14, GOLD15 = frozenset({1, 5, 8}), frozenset({1, 2, 7})
REF14 = "Operator Rao reported a leak near the valve of pump 7 and the tank pressure dropped, which is very dangerous; the alarm sounded again and the crew is worried."
ANN15 = {"time": 5, "person": 3, "device": 6, "incident": 4, "action": 3}
TEMPLATE_T1 = "ALERT: {incident} near {device} at {time}, reported by {person}. Latest status: {status}."
TEMPLATE_T2 = "{Incident} near {device} {time} ({person}). Status: {status}."
SLOTS = ("incident", "device", "time", "person", "status")

STORY_NODES = ("N1", "N2", "N3", "N4", "N5", "N6", "N7", "N8")
STORY_EDGES = (("N1", "N2", "start"), ("N2", "N3", "leak and not contained"), ("N2", "N4", "leak and contained"), ("N2", "N7", "no leak"), ("N3", "N4", "send operator"), ("N3", "N5", "wait"),
               ("N4", "N5", "repeated alarm"), ("N4", "N6", "no repeated alarm"), ("N5", "N8", "mood <= -2"), ("N5", "N6", "mood > -2"))
STORY_ENDINGS = ("N6", "N7", "N8")
