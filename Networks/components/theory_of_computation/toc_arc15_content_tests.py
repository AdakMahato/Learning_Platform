"""Arc 15 content / structure tests: mission YAML against the specification, registries, concepts, traceability, safety and isolation.

Everything is checked against hand-written expectations (the exact titles and stage counts of the specification) and against the real mission
files, concept registry, Sandbox catalog and component registry - never against a copy made from the code under test.

Run via:  python -m components.theory_of_computation.toc_arc15_content_tests
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import yaml

from components import visualization_registry as vr
from components.theory_of_computation import toc_arc15_visuals as visuals
from core import concept_registry, course_loader, mission_loader
from courses.theory_of_computation import arc15_traceability as trace

_passed = _failed = 0
ROOT = Path(__file__).resolve().parents[2]
COMP = ROOT / "components" / "theory_of_computation"


def check(name: str, ok: bool, detail: str = "") -> None:
    global _passed, _failed
    if ok:
        _passed += 1
    else:
        _failed += 1
        print(f"FAIL: {name} {detail}")


# ---------------------------------------------------------------------------------------------------- the specification, written out by hand
TITLES = {1: "When Does a Machine Decide?", 2: "Recognize, Even When You Cannot Decide", 3: "The Decision Race", 4: "Outsmart the Halting Oracle", 5: "Build the Reduction",
          6: "Play the Dominoes", 7: "Ask What the Program Means", 8: "Where Is the Boundary?"}
STAGES = {
    1: ["You Can Run It. Can You Trust It to Finish?", "A Yes/No Question Is a Language", "The Three Possible Endings", "What Makes a Decider?", "\"Just Wait Longer\"", "Build the Decision Machine",
        "Decision Evidence Board", "Total Means Every Input", "Decision Procedure or Simulation?", "Forge Your Own Decider"],
    2: ["A Machine That Never Says No", "Watch the Loop", "Recognizer Behavior", "Decider vs Recognizer", "What Happens to the Complement?", "The Naive Complement Trick", "Why the Swap Fails",
        "Two Recognizers Can Cooperate", "The Decision Race Preview", "Classify the Machine", "Recognition Review"],
    3: ["One Machine Can Get Stuck", "Two Machines, One Question", "Build the Alternating Scheduler", "Race Round One", "Race Round Two", "Who Gets to Speak First?", "Acceptance Is Evidence",
        "Why One Answer Is Enough", "Why the Race Terminates", "Compare Sequential and Dovetailed Execution", "Generalize the Theorem", "Break the Race", "Repair the Scheduler"],
    4: ["The Dream Machine", "Test the Oracle", "Treat the Oracle as a Black Box", "Ask the Oracle About a Machine", "Build the Reversal Rule", "Construct the Diagonal Machine",
        "Put the Machine on Its Own Description", "Prediction Branch One", "Prediction Branch Two", "Compare Prediction and Construction", "Locate the Contradiction", "Why This Is Not a Bug",
        "State the Theorem", "What the Theorem Does Not Say", "Reconstruct the Proof"],
    5: ["One Problem Hides Inside Another", "What Does a Reduction Actually Mean?", "Direction Matters", "Build the Mapping", "Preserve Membership", "The Mapping Must Be Computable",
        "Break the Fake Reduction", "Repair the Direction", "Repair the Membership Claim", "Compose Two Reductions", "Start from HALT", "Build HALT ≤m A_TM", "Verify the Construction"],
    6: ["Meet the Dominoes", "Build a Match", "Top Against Bottom", "Find the First Mismatch", "Repair the Prefix", "Search for a Short Match", "No Match Found Yet", "Why Bounded Search Is Not Proof",
        "Explore the Search Frontier", "A Longer Match", "Encode a Computation", "From Machine History to Dominoes", "PCP as an Undecidability Carrier"],
    7: ["Programs Have Properties", "What Does the Property Talk About?", "Syntax or Meaning?", "Find a Positive Example", "Find a Negative Example", "Is the Property Nontrivial?", "Test Rice's Conditions",
        "Try the Decider", "Properties Rice Does Not Cover", "Explain the Classification"],
    8: ["Put the Known Problems on the Wall", "Decidable", "Recognizable but Not Decidable", "Not Recognizable", "Trace a Problem Through the Boundary", "Complexity Is a Different Question",
        "Build the Boundary Map", "Prepare for the Unknown Case"],
}
COMPLETIONS = {1: "Decision Procedure Filed", 2: "Recognition Contract Filed", 3: "Dovetailing Filed", 4: "Oracle Contradiction Filed", 5: "Reduction Filed", 6: "Domino Evidence Filed",
               7: "Property Classification Filed", 8: "Computability Boundary Filed"}
COMPONENTS = {1: "tm_decision_lab", 2: "tm_recognizer_behavior_lab", 3: "tm_decision_race_lab", 4: "tm_halting_oracle_lab", 5: "tm_reduction_forge", 6: "tm_pcp_domino_lab",
              7: "tm_rice_property_microscope", 8: "tm_undecidability_case_files"}
GUIDED_COUNTS = [10, 11, 13, 15, 13, 13, 10, 8]
SANDBOX_IDS = {"toc_recognizer_behavior_lab", "toc_decision_race_lab", "toc_halting_oracle_lab", "toc_diagonal_machine_lab", "toc_reduction_forge", "toc_pcp_domino_lab",
               "toc_pcp_reduction_microscope", "toc_rice_property_microscope", "toc_computability_boundary_lab", "toc_undecidability_case_files"}


def load(n: int):
    return mission_loader.load_mission("theory_of_computation", f"TOC-15.{n}")


def test_missions() -> None:
    course = course_loader.load_course("theory_of_computation")
    order = list(course.mission_order)
    arc = [m for m in order if m.startswith("TOC-15.")]
    check("course lists exactly TOC-15.1 .. TOC-15.8 in order", arc == [f"TOC-15.{i}" for i in range(1, 9)], str(arc))
    check("Arc 16 still follows Arc 15", order.index("TOC-16.1") == order.index("TOC-15.8") + 1)
    ids, total = set(), 0
    for n in range(1, 9):
        m = load(n)
        check(f"15.{n}: exact title", m.title == TITLES[n], m.title)
        guided = [s for s in m.stages if s.get("type") != "completion"]
        check(f"15.{n}: {GUIDED_COUNTS[n - 1]} guided stages", len(guided) == GUIDED_COUNTS[n - 1], str(len(guided)))
        check(f"15.{n}: exact stage titles in order", [s["title"] for s in guided] == STAGES[n], str([s["title"] for s in guided]))
        check(f"15.{n}: one final completion stage with the exact title", m.stages[-1].get("type") == "completion" and m.stages[-1]["title"] == COMPLETIONS[n]
              and sum(1 for s in m.stages if s.get("type") == "completion") == 1)
        total += len(m.stages)
        for s in guided:
            cfg = s.get("config", {})
            check(f"15.{n} {s['title']}: gated visualization on the mission component", s.get("type") == "visualization" and s.get("component") == COMPONENTS[n] and s.get("require_completion") is True)
            iid = cfg.get("instance_id")
            check(f"15.{n} {s['title']}: unique instance id and a mode", bool(iid) and iid not in ids and bool(cfg.get("mode")))
            ids.add(iid)
        check(f"15.{n}: component registered with a completion check", COMPONENTS[n] in vr._REGISTRY and COMPONENTS[n] in vr._COMPLETION_CHECKS)
        check(f"15.{n}: prerequisite chain", list(m.raw["prerequisites"]) == ([f"TOC-15.{n - 1}"] if n > 1 else ["TOC-14.8"]), str(m.raw["prerequisites"]))
        resolved = concept_registry.resolve_activity_concepts(course, m.concepts)
        check(f"15.{n}: every listed concept resolves exactly", len(resolved) == len(m.concepts), f"{len(resolved)}/{len(m.concepts)}")
    check("93 guided stages + 8 completion stages = 101 entries", total == 101 and sum(GUIDED_COUNTS) == 93, str(total))


def test_registries() -> None:
    course = course_loader.load_course("theory_of_computation")
    check("concept registry validates", concept_registry.validate_registry(course)["valid"])
    concepts = {c["id"]: c for c in concept_registry.get_concepts(course)}
    names = [c["name"].lower() for c in concepts.values()]
    check("no two concepts share a name", len(names) == len(set(names)))
    # Arc 15's concepts only: an older frozen-arc concept (nfa_acceptance, Arc 4) already has an alias equal to another concept's name - recorded, not touched here.
    arc15 = {cid for r in trace.ARC15_TRACEABILITY for cid in r["concepts"]}
    clash = [(cid, a) for cid in arc15 for a in concepts[cid].get("aliases", []) if a.lower() in names and names.index(a.lower()) != list(concepts).index(cid)]
    clash += [(cid, n) for cid in arc15 for n in [concepts[cid]["name"].lower()] if any(n in [a.lower() for a in o.get("aliases", [])] for oid, o in concepts.items() if oid != cid)]
    check("no Arc 15 concept's alias duplicates another concept's name, or the reverse", not clash, str(clash))
    entries = [e for e in vr.SANDBOX_CATALOG if e.get("course_id") == "theory_of_computation" and e["id"] in SANDBOX_IDS]
    check("all ten Arc 15 Sandbox tools are present", {e["id"] for e in entries} == SANDBOX_IDS and len(entries) == 10)
    cats = {c["id"] for c in vr.SANDBOX_CATEGORIES}
    for e in entries:
        check(f"sandbox {e['id']}: component, category, instance id", e["component_id"] in vr._REGISTRY and e["category"] in cats and e["config"]["instance_id"].startswith("sandbox_toc15_"))
        for t in e["concepts"]:
            check(f"sandbox {e['id']}: concept tag {t!r} resolves", concept_registry.find_concept_by_name(course, t) is not None)
    check("sandbox instance ids are distinct", len({e["config"]["instance_id"] for e in entries}) == 10)
    for cid, c in concepts.items():
        for a in c.get("activities", []):
            if a.startswith("TOC-15."):
                check(f"concept {cid}: activity {a} exists", a in [f"TOC-15.{i}" for i in range(1, 9)])
        for t in c.get("sandbox_tools", []):
            check(f"concept {cid}: sandbox tool {t} exists", any(e["id"] == t for e in vr.SANDBOX_CATALOG))
        for r in c.get("related", []):
            check(f"concept {cid}: related {r} exists", r in concepts)


def test_traceability() -> None:
    course = course_loader.load_course("theory_of_computation")
    concepts = {c["id"] for c in concept_registry.get_concepts(course)}
    check("traceability covers the eight missions in order", [r["mission_id"] for r in trace.ARC15_TRACEABILITY] == [f"TOC-15.{i}" for i in range(1, 9)])
    used_misc = set()
    for r in trace.ARC15_TRACEABILITY:
        n = int(r["mission_id"].split(".")[1])
        m = load(n)
        check(f"{r['mission_id']}: title matches", r["title"] == m.title)
        modes = [s["config"]["mode"] for s in m.stages if s.get("type") != "completion"]
        check(f"{r['mission_id']}: stage modes match the YAML", r["stage_modes"] == modes, str(modes))
        for cid in r["concepts"]:
            check(f"{r['mission_id']}: concept {cid} exists", cid in concepts)
        for t in r["sandbox_tools"]:
            check(f"{r['mission_id']}: sandbox tool {t} exists", any(e["id"] == t for e in vr.SANDBOX_CATALOG))
        for v in r["visual_components"]:
            check(f"{r['mission_id']}: visual {v} exists", v in visuals.VISUALS and hasattr(visuals, v + "_html"))
        for k in r["misconceptions_targeted"]:
            check(f"{r['mission_id']}: misconception {k} exists", k in trace.MISCONCEPTION_MATRIX)
            used_misc.add(k)
        for key in ("syllabus_requirement", "arc_objective", "formal_terms", "assessment"):
            check(f"{r['mission_id']}: {key} filled in", bool(r[key]))
    check("misconceptions M1..M22 all defined", set(trace.MISCONCEPTION_MATRIX) == {f"M{i}" for i in range(1, 23)})
    for k, (text, places) in trace.MISCONCEPTION_MATRIX.items():
        check(f"{k}: stated and challenged somewhere", bool(text) and bool(places))
        for mid, mode in places:
            modes = [s["config"]["mode"] for s in load(int(mid.split(".")[1])).stages if s.get("type") != "completion"]
            check(f"{k}: {mid}/{mode} is a real stage", mode in modes)
    check("every misconception is targeted by at least one mission record", used_misc == set(trace.MISCONCEPTION_MATRIX), str(set(trace.MISCONCEPTION_MATRIX) - used_misc))
    src158 = (COMP / "tm_undecidability_case_files.py").read_text(encoding="utf-8")
    check("the complexity bridge is taught interactively in 15.8 (slider, computed 2^n, numeric, question) and labels its rate as an assumption",
          "bd.brute_force_growth" in src158 and "st.slider" in src158 and "assumed rate, not a measurement" in src158 and "P versus NP" not in src158 and "NP-complete" not in src158)
    check("the Chomsky hierarchy lens is taught in 15.8 with all four classes and the containment chain",
          all(t in src158 for t in ("bd.CHOMSKY_GRAMMARS", "bd.CHOMSKY_LANGUAGES", "bd.LENS_STATEMENTS", "bd.chomsky_containment_chain")))
    check("eleven visuals declared", len(visuals.VISUALS) == 11 and all(hasattr(visuals, v + "_html") for v in visuals.VISUALS))
    mission_text = "\n".join((COMP / f).read_text(encoding="utf-8") for f in ("tm_decision_lab.py", "tm_recognizer_behavior_lab.py", "tm_decision_race_lab.py", "tm_halting_oracle_lab.py",
                                                                             "tm_reduction_forge.py", "tm_pcp_domino_lab.py", "tm_rice_property_microscope.py", "tm_undecidability_case_files.py"))
    for name in visuals.VISUALS:
        check(f"visual {name} is actually used by a mission module", f"vis.{name}_html" in mission_text, name)


ARC15_FILES = sorted(p for p in COMP.glob("*.py") if p.name in {
    "tm_decision_lab.py", "tm_recognizer_behavior_lab.py", "tm_decision_race_lab.py", "tm_halting_oracle_lab.py", "tm_reduction_forge.py", "tm_pcp_domino_lab.py",
    "tm_rice_property_microscope.py", "tm_undecidability_case_files.py", "toc_arc15_ui.py", "toc_arc15_visuals.py", "toc_arc15_machines.py", "toc_decidability_model.py",
    "toc_dovetailing.py", "toc_diagonalization.py", "toc_reduction_model.py", "toc_pcp_model.py", "toc_pcp_reduction.py", "toc_rice_model.py", "toc_computability_boundary.py"})


def test_safety_and_isolation() -> None:
    check("all 19 Arc 15 source files exist", len(ARC15_FILES) == 19, str(len(ARC15_FILES)))
    banned_calls = {"eval", "exec", "compile", "__import__", "system", "popen", "Popen", "run", "call", "check_output"}
    other_courses = ("compiler_construction", "computer_architecture", "computer_networks", "machine_learning")
    for p in ARC15_FILES:
        tree = ast.parse(p.read_text(encoding="utf-8"))
        bad = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                f = node.func
                name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")
                owner = f.value.id if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) else ""
                if name in ("eval", "exec", "__import__") or (owner in ("subprocess", "os") and name in banned_calls):
                    bad.append(name)
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                mod = node.module if isinstance(node, ast.ImportFrom) else ",".join(a.name for a in node.names)
                if mod and ("subprocess" in mod or any(c in mod for c in other_courses)):
                    bad.append(f"import {mod}")
        check(f"{p.name}: no eval/exec/subprocess and no other course's package", not bad, str(bad))
        text = p.read_text(encoding="utf-8")
        text = re.sub(r"collapse all into\s+one badge", "", text)      # a pre-existing docstring that forbids exactly that
        check(f"{p.name}: no gamification vocabulary", not re.search(r"\b(XP|badge|streak|leaderboard|achievement|unlock(ed)? a level)\b", text, re.I))
        check(f"{p.name}: never labels work FROZEN", "FROZEN" not in text)


def test_yaml_text() -> None:
    for n in range(1, 9):
        raw = (ROOT / "courses" / "theory_of_computation" / "missions" / f"TOC-15.{n}.yaml").read_text(encoding="utf-8")
        data = yaml.safe_load(raw)
        check(f"15.{n} yaml: ids and counts", data["id"] == f"TOC-15.{n}" and data["experience_index_in_arc"] == n and data["experience_count_in_arc"] == 8)
        check(f"15.{n} yaml: no Arc 16 case names leak", not re.search(r"Arc 16 case|capstone case|Case You Haven", raw, re.I))


def main() -> int:
    for t in (test_missions, test_registries, test_traceability, test_safety_and_isolation, test_yaml_text):
        t()
    print(f"\n{_passed}/{_passed + _failed} checks passed.")
    return 1 if _failed else 0


if __name__ == "__main__":
    sys.exit(main())
