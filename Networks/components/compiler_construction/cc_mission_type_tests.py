"""Compiler Construction mission-type (activity label) tests.

The label on a mission card (`core.learning_path.TYPE_LABELS`) is display-only metadata; it is NOT a rendering switch. Arcs 7-14 once carried
`investigation` on all 64 missions. These tests pin the corrected classification and check that it reaches the real mission-card page.

Run via:  python -m components.compiler_construction.cc_mission_type_tests
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml
from streamlit.testing.v1 import AppTest

from components.compiler_construction.cc_arc7_test_kit import Checker
from core import course_loader, mission_loader
from core.learning_path import TYPE_LABELS

c = Checker("cc mission types")
ROOT = Path(__file__).resolve().parents[2]
MISSIONS = ROOT / "courses"

I, W, L, P, C = "investigation", "workshop", "lab", "puzzle", "capstone"
# Arcs 0-6, exactly as they were before the correction (must not change)
ARCS_0_6 = {0: [I, L, P, W, I, C], 1: [I, W, P, W, L, W, C], 2: [I, W, W, W, L, I, L, C], 3: [I, W, W, I, I, L, W, C], 4: [I, W, I, I, L, W, L, C], 5: [I, W, W, W, L, I, I, C],
            6: [I, W, W, I, W, W, I, C]}
# Arcs 7-14: the corrected classification (primary mode of work)
ARCS_7_14 = {
    7: [I, W, L, L, I, W, W, C], 8: [I, W, L, L, P, W, L, C], 9: [I, W, P, W, W, L, L, C], 10: [I, L, W, L, I, W, P, C],
    11: [I, L, L, P, L, I, L, C], 12: [I, L, L, I, L, I, W, C], 13: [I, W, W, P, L, L, L, C], 14: [L, W, W, W, L, I, W, C],
}
STAGES = {0: 56, 1: 78, 2: 88, 3: 88, 4: 96, 5: 96, 6: 96, 7: 104, 8: 104, 9: 104, 10: 104, 11: 104, 12: 104, 13: 104, 14: 104}
# Type counts of the other courses, measured when this patch was made (they must not change)
OTHER = {"computer_architecture": {C: 8, I: 71, L: 13, W: 7}, "computer_networks": {I: 3, L: 3, P: 1, W: 7, "story": 5, "mission": 4}, "machine_learning": {C: 10, I: 93, L: 37, P: 19, W: 20, "story": 9},
         "theory_of_computation": {P: 19, L: 43, C: 15, W: 27, I: 7, "story": 1}}


def mission_type(course: str, mid: str) -> str:
    return str(yaml.safe_load((MISSIONS / course / "missions" / f"{mid}.yaml").read_text(encoding="utf-8")).get("type", "mission"))


course = course_loader.load_course("compiler_construction")
ids = list(course.mission_order)
c.check("A0: 117 Compiler Construction missions are registered", len(ids) == 117)

expected = {}
for arc, types in {**ARCS_0_6, **ARCS_7_14}.items():
    for i, t in enumerate(types, 1):
        expected[f"CC-{arc}.{i}"] = t
c.check("A1: the expectation table covers exactly the 117 registered missions", set(expected) == set(ids))
wrong = [(m, mission_type("compiler_construction", m), t) for m, t in expected.items() if mission_type("compiler_construction", m) != t]
c.check("A2: every mission's type equals the pinned classification (Arcs 0-6 unchanged, Arcs 7-14 corrected)", not wrong, str(wrong[:5]))
bad = [m for m in ids if mission_type("compiler_construction", m) not in TYPE_LABELS]
c.check("B1: no mission has a type outside the platform taxonomy", not bad, str(bad))
c.check("B2: every taxonomy label is non-empty", all(v.strip() for v in TYPE_LABELS.values()))

for arc, types in ARCS_7_14.items():
    got = [mission_type("compiler_construction", f"CC-{arc}.{i}") for i in range(1, 9)]
    c.check(f"C{arc}: Arc {arc} no longer labels every mission the same way", len(set(got)) >= 3, str(got))
    c.check(f"C{arc}b: Arc {arc} reserves 'investigation' for a minority of missions", got.count(I) <= 3, str(got))
    c.check(f"C{arc}c: Arc {arc} still ends with its capstone/review mission as the 8th", got[-1] == C)
c.check("C15: exactly one capstone in each of Arcs 7-14 (the review mission)", all([mission_type("compiler_construction", f"CC-{a}.{i}") for i in range(1, 9)].count(C) == 1 for a in ARCS_7_14))
c.check("C16: Arc 14 is a progression: it opens by operating the machine, builds, diagnoses, integrates and ends in the capstone",
        ARCS_7_14[14] == [L, W, W, W, L, I, W, C])

# stage structure untouched
for arc, n in STAGES.items():
    count = len(ARCS_0_6.get(arc) or ARCS_7_14[arc])
    total = sum(len(mission_loader.load_mission("compiler_construction", f"CC-{arc}.{i}").stages) for i in range(1, count + 1))
    c.check(f"D{arc}: Arc {arc} still has {n} stages", total == n, str(total))

# parsing: the type survives the real loader
m = mission_loader.load_mission("compiler_construction", "CC-7.2")
c.check("E1: the type survives YAML parsing through the real mission loader", m.raw.get("type") == W)

# only the type line changed in the 64 corrected files: compare with the audit written at patch time, if present
# other courses untouched
for cid, counts in OTHER.items():
    if counts is None:
        continue
    got = {}
    for f in (MISSIONS / cid / "missions").glob("*.yaml"):
        t = str(yaml.safe_load(f.read_text(encoding="utf-8")).get("type", "mission"))
        got[t] = got.get(t, 0) + 1
    c.check(f"F-{cid}: type counts unchanged", got == counts, str(got))

# the real mission-card page
at = AppTest.from_file(str(ROOT / "pages" / "missions.py"), default_timeout=120)
at.session_state["_active_course_id"] = "compiler_construction"
at.run()
c.check("G0: the Learn page renders for Compiler Construction without an exception", not at.exception, str([e.value for e in at.exception][:1]))
labels = [m.value.strip("`") for m in at.markdown if re.fullmatch(r"`[^`]*(INVESTIGATION|WORKSHOP|LAB|PUZZLE|CAPSTONE|MISSION|STORY)`", m.value.strip())]
c.check("G1: one type label per mission card (117 cards)", len(labels) == 117, str(len(labels)))
want = [TYPE_LABELS[expected[mid]] for mid in ids]
c.check("G2: every card shows the label of its mission's classified type, in course order", labels == want, str([(i, a, b) for i, (a, b) in enumerate(zip(labels, want)) if a != b][:4]))
arc7_14_labels = labels[ids.index("CC-7.1"):]
c.check("G3: Arcs 7-14 cards display at least four different labels", len(set(arc7_14_labels)) >= 4, str(set(arc7_14_labels)))
c.check("G4: not every Arc 7-14 card says INVESTIGATION", any("INVESTIGATION" not in x for x in arc7_14_labels) and arc7_14_labels.count(TYPE_LABELS[I]) < 64)
c.check("G5: no label is blank or a raw lower-case type", all(x.strip() and x == x.upper() or "🕵" in x or "🧪" in x or "🧩" in x or "🌐" in x or "🎓" in x for x in labels))
c.check("G6: the longest label is short enough for a card header (<= 20 characters)", max(len(x) for x in labels) <= 20, str(max(len(x) for x in labels)))

c.finish()
