"""Lightweight cross-course smoke test, run because Arc 14 touched the shared visualization registry (additively; Arc 14 adds four Sandbox entries, one registry import and the concept data).

For EVERY registered course: discovery; mission loading and component resolution; the Learn (missions) page opening a
mission; the Concepts page; the Sandbox page and catalog; registry validity; and NO Arc 14 content leaking into a course
other than compiler_construction.

Run via:
    python -m components.compiler_construction.cc_arc14_cross_course_smoke_tests
"""

from __future__ import annotations

import os

from streamlit.testing.v1 import AppTest

from components.compiler_construction.cc_arc7_test_kit import Checker
from components.visualization_registry import SANDBOX_CATALOG, is_registered
from core.concept_registry import get_concept_registry, validate_registry
from core.course_loader import discover_courses, load_course
from core.mission_loader import load_mission

c = Checker("cross-course smoke")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
courses = sorted(discover_courses(), key=lambda x: x.id)
ids = [x.id for x in courses]
c.check("S1: all five courses are discovered", {"compiler_construction", "computer_architecture", "computer_networks", "machine_learning", "theory_of_computation"} <= set(ids), str(ids))


def page(name, course_id, **state):
    at = AppTest.from_file(os.path.join(ROOT, "pages", name), default_timeout=120)
    at.session_state["_active_course_id"] = course_id
    for k, v in state.items():
        at.session_state[k] = v
    at.run()
    return at


def page_text(at):
    return " ".join([m.value for m in at.markdown] + [x.value for x in at.caption] + [h.value for h in at.header] + [s.value for s in at.subheader] + [b.label for b in at.button])


summary = {}
for course in courses:
    cid = course.id
    order = course.mission_order
    missing, unregistered, loaded_missions = [], [], {}
    for mid in order:
        try:
            m = load_mission(cid, mid)
        except Exception as e:  # noqa: BLE001
            missing.append(f"{mid}: {type(e).__name__}")
            continue
        loaded_missions[mid] = m
        for s in m.stages:
            if s.get("type") == "visualization" and not is_registered(s["component"]):
                unregistered.append(f"{mid}:{s['component']}")
    if cid == "compiler_construction":
        c.check(f"S2[{cid}]: every one of its {len(order)} missions loads and every stage component resolves through the registry", not missing and not unregistered, str((missing + unregistered)[:3]))
    else:
        # other courses: every mission that DOES load must resolve its components; ids their course.yaml lists without a YAML file are a
        # pre-existing condition (present in git HEAD, untouched by Arc 14) and are reported, not judged
        c.check(f"S2[{cid}]: every loadable mission ({len(order) - len(missing)} of {len(order)}) resolves all stage components through the registry", not unregistered, str(unregistered[:3]))
        if missing:
            print(f"  note [{cid}]: mission ids listed in course.yaml with no loadable YAML (pre-existing): {[m.split(':')[0] for m in missing]}")
    c.check(f"S3[{cid}]: its concept registry validates", validate_registry(course)["valid"])
    first = next(iter(loaded_missions))
    at = page("missions.py", cid, viewing_mission_id=first)
    c.check(f"S4[{cid}]: the Learn page opens its first loadable mission ({first}) without exception", not at.exception, str(at.exception))
    at = page("missions.py", cid)
    c.check(f"S5[{cid}]: the Learn page catalog renders", not at.exception, str(at.exception))
    at_c = page("concepts.py", cid)
    c.check(f"S6[{cid}]: the Concepts page renders", not at_c.exception, str(at_c.exception))
    at_s = page("sandbox.py", cid)
    c.check(f"S7[{cid}]: the Sandbox page renders", not at_s.exception, str(at_s.exception))
    concepts, _ = get_concept_registry(course)
    entries = [e for e in SANDBOX_CATALOG if e["course_id"] == cid]
    if cid != "compiler_construction":
        leaks = [x["id"] for x in concepts if x["id"].startswith("cc14_")] + [e["id"] for e in entries if e["component_id"] == "cc_arc14_sandbox"]
        stage_leaks = [f"{mid}" for mid, lm in loaded_missions.items() for s in lm.stages if str(s.get("component", "")).startswith("cc_arc14")]
        text = page_text(at_c) + page_text(at_s)
        page_leaks = [t for t in ("ForgeCPU Instruction Laboratory", "Instruction Selection Studio", "Register Pressure Lab", "Backend Rescue Bench", "cc14_") if t.lower() in text.lower()]
        c.check(f"S8[{cid}]: NO Arc 14 content leaks into this course (concepts, Sandbox entries, stage components, Concepts/Sandbox page text)", not leaks and not stage_leaks and not page_leaks, str((leaks + stage_leaks + page_leaks)[:3]))
    else:
        c.check("S8[compiler_construction]: its catalog lists the four Arc 14 Sandbox tools and the Arc 14 concepts exist",
                sum(1 for e in entries if e["component_id"] == "cc_arc14_sandbox") == 4 and sum(1 for x in concepts if x["id"].startswith("cc14_")) == 54)
    summary[cid] = (len(order), len(concepts), len(entries))
c.check("S9: Sandbox ids are unique across the whole shared catalog and no id is claimed by two courses", len({e["id"] for e in SANDBOX_CATALOG}) == len(SANDBOX_CATALOG))
print("per course (missions, concepts, sandbox tools):", summary)
c.finish()
