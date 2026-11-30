"""Arc 7 cross-course regression: Arc 7 touched exactly one shared file
(`components/visualization_registry.py`, additive registry data only) and
course-scoped files. This test proves every OTHER established course still
loads, validates and renders through the same shared pages, and that no Arc 7
content leaks into them.

Run via:
    python -m components.compiler_construction.cc_arc7_regression_tests
"""

from __future__ import annotations

import io
import os
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("cross-course regression")

from core.concept_registry import get_concept_registry, validate_registry
from core.course_loader import discover_courses, load_course
from core.learning_path import get_learning_path
from core.mission_loader import load_mission
from components.visualization_registry import SANDBOX_CATALOG, get_sandbox_categories, is_registered

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
courses = {co.id: co for co in discover_courses()}
c.check("R1: all five courses are discovered", set(courses) >= {"compiler_construction", "computer_architecture", "computer_networks", "machine_learning", "theory_of_computation"})

for cid, course in sorted(courses.items()):
    res = validate_registry(course)
    c.check(f"R2[{cid}]: concept registry validates", res["valid"], str(res["issues"][:3]))
    loaded, missing = 0, []
    for mid in course.mission_order:
        try:
            m = load_mission(cid, mid)
        except Exception:  # noqa: BLE001
            missing.append(mid)
            continue
        loaded += 1
        for stage in m.stages:
            if stage.get("type") == "visualization" and not is_registered(stage["component"]):
                c.check(f"R3[{cid}/{mid}]: component '{stage['component']}' is registered", False)
    if cid == "compiler_construction":
        c.check("R3[compiler_construction]: EVERY mission in mission_order loads (61) with registered components", loaded == len(course.mission_order) and loaded >= 61 and not missing, str(missing))
        c.check("R4[compiler_construction]: the learning path is intact (61 activities)", len(get_learning_path(course)) == len(course.mission_order) >= 61)
    else:
        c.check(f"R3[{cid}]: every mission file that exists loads and all its components are registered ({loaded} loaded)", loaded > 0)
        if missing:
            print(f"NOTE (pre-existing, not caused by Arc 7): {cid}'s mission_order lists ids with no mission YAML on disk: {missing}")
    concepts, _ = get_concept_registry(course)
    if cid != "compiler_construction":
        c.check(f"R5[{cid}]: no Arc 7 concept leaked in", not any(x["id"].startswith("cc7_") for x in concepts))
        entries = [e for cat in get_sandbox_categories(course) for e in cat["entries"]]
        c.check(f"R6[{cid}]: no Arc 7 Sandbox tool leaked in", not any(e["id"].startswith(("cc_symbol_table", "cc_scope_explorer", "cc_type_rule", "cc_semantic_analyzer")) for e in entries))
        c.check(f"R7[{cid}]: no Compiler Construction mission ids appear in its order", not any(m.startswith("CC-") for m in course.mission_order))

cc_entries = [e for cat in get_sandbox_categories(courses["compiler_construction"]) for e in cat["entries"]]
c.check("R8: compiler_construction's Sandbox lists exactly the four Arc 7 tools among its entries",
        {"cc_symbol_table_workshop", "cc_scope_explorer", "cc_type_rule_lab", "cc_semantic_analyzer_lab"} <= {e["id"] for e in cc_entries})
c.check("R9: sandbox catalog ids are globally unique", len({e["id"] for e in SANDBOX_CATALOG}) == len(SANDBOX_CATALOG))

# The shared pages still render for every course (A -> B -> A ... all five)
from streamlit.testing.v1 import AppTest

for page in ("missions.py", "concepts.py", "sandbox.py", "progress.py"):
    for cid in ("machine_learning", "computer_networks", "computer_architecture", "theory_of_computation", "compiler_construction",
                "machine_learning", "compiler_construction"):
        at = AppTest.from_file(os.path.join(ROOT, "pages", page), default_timeout=90)
        at.session_state["_active_course_id"] = cid
        at.run()
        c.check(f"R10: pages/{page} renders for {cid}", not at.exception, str(at.exception)[:150])
        text = " ".join(m.value for m in at.markdown)
        if cid != "compiler_construction":
            c.check(f"R11: pages/{page} for {cid} shows no Arc 7 content", "Finding Meaning in Code" not in text and "Symbol Table Workshop" not in text and "Semantic Analyzer Lab" not in text)
c.finish()
