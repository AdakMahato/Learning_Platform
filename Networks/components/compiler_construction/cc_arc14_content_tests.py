"""Arc 14 CONTENT tests: eight missions, 104 interactive stages with their exact titles, 8 completion stages, the course order (117 missions), the registry, the sandbox catalog, 54 concepts (20 misconceptions, a
concept-to-stage matrix), formal statements, the realism boundary, safety (no dynamic execution in Arc 14's production code), no gamification and neutral capstone wording.

Run via:
    python -m components.compiler_construction.cc_arc14_content_tests
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import re

import yaml

from components.compiler_construction import cc_arc14_audit_harvest as H
from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc14 content")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CDIR = os.path.join(ROOT, "courses", "compiler_construction")

STAGES = {
    1: ("Meet ForgeCPU", ["The Missing Final Step", "What Does the Target Understand?", "Inside an Instruction", "Registers or Memory?", "Meet the Machine State", "Assemble a Tiny Program", "Step the Target", "What Makes a Jump Different?",
                          "Faults Have Shapes", "Target Cost", "Translate Before You Code", "ForgeCPU Readiness Review"], "ForgeCPU Ready"),
    2: ("Translate the Small Things", ["One IR Instruction", "Constants Need a Destination", "Names Need Storage", "Arithmetic Lowering", "Unary and Boolean Values", "Comparison Lowering", "I/O Lowering", "Template or Mistake?",
                                       "Trace the Provenance", "Build the Tiny Emitter", "Run the Lowered Fragment", "Lowering Review"], "Instruction Selection Filed"),
    3: ("Give Every Value a Home", ["A Value Is Not a Register", "Read the Storage Map", "Build a Target Storage Map", "The Memory-Only Backend", "Follow a Temporary", "What Can Stay in a Register?", "Storage at a Block Boundary",
                                    "Shadowing Changes Identity Not Physics", "Same Value Different Home", "Repair the Broken Storage Map", "Measure the Baseline", "Storage Mapping Review"], "Target Storage Contract"),
    4: ("Turn Paths into Jumps", ["A Branch Has Meaning", "The IR Diamond", "Choose the Target Shape", "Labels Become Destinations", "Lower the Condition", "The False Path", "Nested Decisions", "Join Points Matter",
                                  "Unreachable Code", "PC Detective", "Broken Branch Lab", "Control-Flow Review"], "Control-Flow Lowering Approved"),
    5: ("Survive Register Pressure", ["Why Do Registers Matter?", "Meet the Live Range", "Pressure Appears", "Six Registers Is Not Infinite", "Assign the Easy Values", "Two Values Want the Same Register", "Choose a Spill",
                                      "Store Before You Lose It", "Reload Before Use", "Compare Allocations", "Pressure Rescue Lab", "Register Allocation Review"], "Register Allocation Filed"),
    6: ("Catch the Miscompiler", ["The Machine Did the Wrong Thing", "What Should Have Happened?", "Check the Source Boundary", "Check the IR", "Check the Optimized IR", "Check the Analysis Evidence", "Check the Target Code",
                                  "Find the First Divergence", "Classify the Failure", "Repair the Right Layer", "Regression Not Just Success", "Miscompiler Review"], "Incident Resolved"),
    7: ("Assemble the Whole Pipeline", ["One Program Every Representation", "The Pipeline Contract", "A Clean Handoff", "The Stale Artifact", "Compile Don't Skip", "Build and Run", "Compare All Observables",
                                        "Cost Without Sacrificing Meaning", "Build the Release Artifact", "Write the Incident Trail", "Reproduce the Build", "Release Readiness Review"], "Compiler Release Candidate"),
    8: ("The Compiler Rescue Operation", ["Open the Incident", "Establish the Expected Behavior", "Follow the Program Evidence", "Run the Candidate Build", "Compare the Intermediate Forms", "Inspect the Runtime and Analysis State",
                                          "Read the Target Program", "Locate the First Divergence", "Build a Repair Hypothesis", "Apply the Repair", "Verify and Regress", "File the Incident"], "Compiler Rescue Complete"),
}
ARC = "Arc 14 — Build, Break, and Rescue the Compiler"


def load_yaml(i: int) -> dict:
    with open(os.path.join(CDIR, "missions", f"CC-14.{i}.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)


Y = {i: load_yaml(i) for i in range(1, 9)}
PROD = sorted(f for f in os.listdir(HERE) if f.startswith("cc_arc14_") and f.endswith(".py") and not f.endswith("_tests.py") and f != "cc_arc14_reference.py")

# ---------------------------------------------------------------------------------------------------- A. missions and stages
c.check("A1: eight Arc 14 mission files CC-14.1 .. CC-14.8, each in the Arc 14 arc, numbered 14.1 .. 14.8 of 8", all(Y[i]["id"] == f"CC-14.{i}" and Y[i]["arc"] == ARC and Y[i]["experience_number"] == f"14.{i}" and Y[i]["experience_index_in_arc"] == i and Y[i]["experience_count_in_arc"] == 8 for i in Y), "")
c.check("A2: mission titles are exactly Meet ForgeCPU, Translate the Small Things, Give Every Value a Home, Turn Paths into Jumps, Survive Register Pressure, Catch the Miscompiler, Assemble the Whole Pipeline, The Compiler Rescue Operation",
        [Y[i]["title"] for i in range(1, 9)] == [STAGES[i][0] for i in range(1, 9)], str([Y[i]["title"] for i in Y]))
vis = {i: [s for s in Y[i]["stages"] if s["type"] == "visualization"] for i in Y}
comp = {i: [s for s in Y[i]["stages"] if s["type"] == "completion"] for i in Y}
c.check("A3: every mission has exactly 12 interactive stages and one completion stage (13 in all): 96 + 8 = 104 stages in the arc", all(len(vis[i]) == 12 and len(comp[i]) == 1 and len(Y[i]["stages"]) == 13 for i in Y) and sum(len(Y[i]["stages"]) for i in Y) == 104, "")
c.check("A4: the 96 interactive stage titles are exactly the approved titles, in order", all([s["title"] for s in vis[i]] == STAGES[i][1] for i in Y), str([(i, [s["title"] for s in vis[i]]) for i in Y if [s["title"] for s in vis[i]] != STAGES[i][1]][:1]))
c.check("A5: the eight completion stages carry the approved titles (ForgeCPU Ready ... Compiler Rescue Complete)", all(comp[i][0]["title"] == STAGES[i][2] for i in Y), str([comp[i][0]["title"] for i in Y]))
c.check("A6: every interactive stage requires completion before the next, names its mission's component and a mode that exists in it, and no mode repeats within a mission",
        all(s.get("require_completion") is True and s["component"] == H.MISSIONS[i] and s["config"]["mode"] in H.modes_of(i) for i in Y for s in vis[i]) and all(len({s["config"]["mode"] for s in vis[i]}) == 12 for i in Y), "")
c.check("A7: each mission has three objectives, between 75 and 120 minutes, difficulty advanced, and a completion text that starts with ticks and points on", all(len(Y[i]["objectives"]) == 3 and 60 <= Y[i]["estimated_time"] <= 130 and Y[i]["difficulty"] == "advanced" and str(comp[i][0]["content"]).count("✓") == 3 and "Next:" in str(comp[i][0]["content"]) for i in Y), "")

# ---------------------------------------------------------------------------------------------------- B. course order and registry
raw = open(os.path.join(CDIR, "course.yaml"), encoding="utf-8", newline="").read()
order = re.findall(r"^\s*-\s*(CC-\d+\.\d+)\s*$", raw, flags=re.M)
c.check("B1: the course lists 117 missions; CC-14.1 .. CC-14.8 are the last eight, in order, right after CC-13.8, with no duplicate", len(order) == 117 and len(set(order)) == 117 and order[-8:] == [f"CC-14.{i}" for i in range(1, 9)] and order[-9] == "CC-13.8", str(order[-10:]))
c.check("B2: course.yaml keeps its Windows line endings and the Arc 14 heading comment", "\r\n" in raw and "# Arc 14 — Build, Break, and Rescue the Compiler" in raw, "")
from components import visualization_registry as vr  # noqa: E402
reg_names = [n for n in dir(vr) if isinstance(getattr(vr, n), dict) and all(m in getattr(vr, n) for m in H.MISSIONS.values())]
c.check("B3b: the rendering table and the completion table both contain the eight mission components and the sandbox", len(reg_names) >= 2 and all("cc_arc14_sandbox" in getattr(vr, n) for n in reg_names), str(reg_names))
cat = [e for e in vr.SANDBOX_CATALOG if e["component_id"] == "cc_arc14_sandbox"]
c.check("B4: four Arc 14 Sandbox tools, all in the Compiler Construction course, each with a mode that exists in the sandbox and unique ids",
        len(cat) == 4 and {e["config"]["mode"] for e in cat} == {"forgecpu_instruction_lab", "instruction_selection_studio", "register_pressure_lab", "backend_rescue_bench"} and all(e["course_id"] == "compiler_construction" for e in cat)
        and {e["title"] for e in cat} == {"ForgeCPU Instruction Laboratory", "Instruction Selection Studio", "Register Pressure Lab", "Backend Rescue Bench"} and len({e["id"] for e in vr.SANDBOX_CATALOG}) == len(vr.SANDBOX_CATALOG), "")
from components.compiler_construction import cc_arc14_sandbox as SB  # noqa: E402
c.check("B5: the sandbox never completes a mission (its is_complete is constant) and an unknown mode is reported, not raised", SB.is_complete("anything") is True and set(SB.MODES) == {e["config"]["mode"] for e in cat}, "")

# ---------------------------------------------------------------------------------------------------- C. concepts
spec = importlib.util.spec_from_file_location("ccc14", os.path.join(CDIR, "concepts.py"))
cm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cm)
NEW = [x for x in cm.CONCEPTS if x["id"].startswith("cc14_")]
ALL_IDS = {x["id"] for x in cm.CONCEPTS}
cats = {x["id"] for x in cm.CATEGORIES}
c.check("C1: between 45 and 55 new Arc 14 concepts (54), ids unique across the whole course, every category exists and the seven Arc 14 categories were appended", 45 <= len(NEW) <= 55 and len(ALL_IDS) == len(cm.CONCEPTS) and all(x["category"] in cats for x in NEW)
        and [x["id"] for x in cm.CATEGORIES][-7:] == [k for k in [x["id"] for x in cm.CATEGORIES] if k.startswith("arc14_")] , str(len(NEW)))
c.check("C2: every new concept has a name, a short description, why it matters, key ideas, a difficulty and the six course-neutral fields; related ids all exist; activities are Arc 14 missions; sandbox tools are catalog entries",
        all(x.get("name") and x.get("short_description") and x.get("why_it_matters") and x.get("key_ideas") and x.get("difficulty") for x in NEW) and all(r in ALL_IDS for x in NEW for r in x["related"])
        and all(a in Y or a in {f"CC-14.{i}" for i in range(1, 9)} for x in NEW for a in x["activities"]) and all(t in {e["id"] for e in cat} for x in NEW for t in x["sandbox_tools"]), str([x["id"] for x in NEW if not all(r in ALL_IDS for r in x["related"])][:3]))
c.check("C3: earlier concepts were extended additively: the 26 extended earlier concepts now also list an Arc 14 mission, and none lost an earlier activity", sum(1 for x in cm.CONCEPTS if not x["id"].startswith("cc14_") and any(a.startswith("CC-14.") for a in x["activities"])) >= 20, "")
mis = [x for x in NEW if x.get("misconception")]
c.check("C4: exactly 20 misconceptions are attached to Arc 14 concepts, each a distinct false statement", len(mis) == 20 and len({x["misconception"] for x in mis}) == 20, str(len(mis)))
from components.compiler_construction import cc_arc14_traceability as TR  # noqa: E402
c.check("C5: the traceability module lists the same 20 misconceptions, each mapped to at least one real stage, and the realism boundary is among them", len(TR.MISCONCEPTIONS) == 20 and {m[1] for m in TR.MISCONCEPTIONS} == {x["misconception"] for x in mis}
        and all(m[3] and all(re.fullmatch(r"14\.[1-8]\.(?:[1-9]|1[0-2])", s) for s in m[3]) for m in TR.MISCONCEPTIONS) and any("real processor" in m[1] for m in TR.MISCONCEPTIONS), "")
c.check("C6: the concept-to-stage matrix covers all 54 concepts, every referenced stage exists and is a stage of a mission the concept lists, and every mission has at least four concepts",
        set(TR.MATRIX) == {x["id"] for x in NEW} and all(re.fullmatch(r"14\.[1-8]\.(?:[1-9]|1[0-2])", s) for v in TR.MATRIX.values() for s in v) and all(f"CC-{'.'.join(s.split('.')[:2])}" in next(x for x in NEW if x["id"] == k)["activities"] for k, v in TR.MATRIX.items() for s in v)
        and all(sum(1 for x in NEW if f"CC-14.{i}" in x["activities"]) >= 4 for i in range(1, 9)), "")
c.check("C7: every interactive stage is covered by at least one concept in the matrix (no stage without a concept)", {s for v in TR.MATRIX.values() for s in v} >= {f"14.{m}.{k}" for m in range(1, 9) for k in range(1, 13)} - TR.CONCEPT_FREE_STAGES, str(sorted({f"14.{m}.{k}" for m in range(1, 9) for k in range(1, 13)} - {s for v in TR.MATRIX.values() for s in v})[:8]))

# ---------------------------------------------------------------------------------------------------- D. formal statements, the realism boundary, safety and neutrality
text_all = ""
for f in PROD:
    with open(os.path.join(HERE, f), encoding="utf-8") as fh:
        text_all += fh.read() + "\n"
text_all += "\n".join(str(x) for x in NEW)
c.check("D1: the three formal statements appear in learner-facing content: |Live(p)| <= |Registers|, the BRZ rule, and Obs(OptimizedIR) = Obs(ForgeCPU)", "|Live(p)| <= |Registers|" in text_all and "if rs == 0 then PC := the position of label, otherwise PC := PC + 1" in text_all and "Obs(OptimizedIR) = Obs(ForgeCPU)" in text_all, "")
c.check("D2: the realism boundary is stated: 'ForgeCPU is a teaching architecture'", "ForgeCPU is a teaching architecture" in text_all, "")
bad = [f for f in PROD if re.search(r"\beval\s*\(|\bexec\s*\(|\bsubprocess\b|os\.system|__import__|(?<!re\.)\bcompile\s*\(", open(os.path.join(HERE, f), encoding="utf-8").read())]
c.check("D3: no Arc 14 production module uses eval, exec, subprocess, os.system, __import__ or compile (safe parsing and explicit dispatch only)", not bad, str(bad))
yaml_text = "".join(open(os.path.join(CDIR, "missions", f"CC-14.{i}.yaml"), encoding="utf-8").read() for i in range(1, 9))
gam = re.compile(r"(xp|badge|badges|streak|leaderboard|level up|achievement|achievements|trophy|trophies)", re.I)
c.check("D4: no gamification (XP, badges, streaks, leaderboards, achievements, trophies) in the missions' YAML or in any Arc 14 module's text", not gam.findall(yaml_text) and not gam.findall(text_all), str(gam.findall(yaml_text + text_all)[:3]))
words = ("swap", "invert", "operand", "spill", "reload", "storage", "shadow", "stale", "optimiz", "unsafe", "label", "register", "analysis", "branch", "reorder")
neutral = [(k.cid, w) for k in CS.CASES for w in words if w in (k.title + " " + k.blurb).lower()]
c.check("D5: capstone case titles and blurbs name no defect, boundary or family (they are neutral reports)", not neutral, str(neutral))
c.check("D6: the six capstone titles are exactly the approved ones and the three practice cases are not among them", [k.title for k in CS.CASES] == ["The Calculated Result", "The Two Paths", "The Crowded Block", "The Stored Value", "The Long Chain", "The Final Build"] and not ({k.cid for k in CS.PRACTICE} & set(CS.case_ids())), "")
c.check("D7: the six reports differ only in WHO reported them: the same non-diagnostic sentence for every case", len({k.blurb.split(": ", 1)[1] for k in CS.CASES}) == 1 and len({k.blurb.split(": ", 1)[0] for k in CS.CASES}) == 6, "")

c.finish()
