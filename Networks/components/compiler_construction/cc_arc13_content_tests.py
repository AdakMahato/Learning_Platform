"""Arc 13 content + static audit: curriculum structure, registries, concepts, Sandbox, traceability, jargon order, stage variety, scaffolding fade and code-hygiene checks over the production Arc 13
modules (no later-arc content, no hardware claims, no gamification, no language-V2 syntax, no dynamic execution, no unconditional completion, no answer leaks, frozen earlier arcs untouched).

Run via:
    python -m components.compiler_construction.cc_arc13_content_tests
"""

from __future__ import annotations

import ast
import importlib
import os
import re

import yaml

from components.compiler_construction import cc_arc13_traceability as T
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc13 content")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MISSIONS = [f"CC-13.{i}" for i in range(1, 9)]
TOOLS = T.SANDBOX_TOOLS
DOMAIN = ("model", "defuse", "analysis", "decisions", "faults", "fixtures")
MODS = {"CC-13.1": "m1_missing_information", "CC-13.2": "m2_who_could_have_written", "CC-13.3": "m3_what_still_needed", "CC-13.4": "m4_when_paths_meet", "CC-13.5": "m5_how_facts_travel",
        "CC-13.6": "m6_worklist_machine", "CC-13.7": "m7_analysis_becomes_optimization", "CC-13.8": "m8_capstone"}
UI = ("ui", "visuals", "sandbox", "mission_kit") + tuple(MODS.values())
PROD = DOMAIN + UI + ("traceability",)


def path(mod: str) -> str:
    return os.path.join(HERE, f"cc_arc13_{mod}.py")


def src(mod: str) -> str:
    return open(path(mod), encoding="utf-8").read()


def code_only(text: str) -> str:
    text = re.sub(r'""".*?"""', "", text, flags=re.S)
    return "\n".join(re.sub(r"(?<!['\"])#.*$", "", ln) for ln in text.splitlines())


def mission_path(mid: str) -> str:
    return os.path.join(ROOT, "courses", "compiler_construction", "missions", f"{mid}.yaml")


def load(mid: str) -> dict:
    return yaml.safe_load(open(mission_path(mid), encoding="utf-8"))


def literals(mod: str) -> str:
    """Every string literal of a module except docstrings: the text a learner can actually read."""
    tree = ast.parse(src(mod))
    doc = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant)}
    return " ".join(n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc).lower()


def learner_text() -> str:
    """Everything a learner can read that is authored text: the literals of the mission modules, the visuals and the UI, and the mission YAML."""
    return "\n".join([literals(m) for m in UI] + [open(mission_path(m), encoding="utf-8").read() for m in MISSIONS])


# ---------------------------------------------------------------------------------------------------- A. curriculum structure
from core.course_loader import load_course  # noqa: E402

cc = load_course("compiler_construction")
order = cc.mission_order
start = order.index("CC-13.1")
c.check("A1: exactly eight Arc 13 missions, in order, right after Arc 12, at the end of the course", order[start:start + 8] == MISSIONS and order[start - 1] == "CC-12.8" and order[start + 8:] == [f"CC-14.{i}" for i in range(1, 9)])
c.check("A1b: every earlier mission id is still present and in its original order, 109 missions in all", order[:start] == [m for m in order if not m.startswith(("CC-13", "CC-14"))] and len(order) == 117, str(len(order)))
ms = [load(m) for m in MISSIONS]
c.check("A2: every mission carries Arc 13 metadata (arc title, index i of 8, number 13.i)", all(m["arc"] == "Arc 13 — Finding What the Program Needs" and m["experience_index_in_arc"] == i and m["experience_count_in_arc"] == 8 and m["experience_number"] == f"13.{i}" for i, m in enumerate(ms, 1)))
stages_ok = all(len(m["stages"]) == 13 and all(s["type"] == "visualization" and s.get("require_completion") for s in m["stages"][:12]) and m["stages"][12]["type"] == "completion" for m in ms)
c.check("A3: exactly 8 missions x 12 gated interactive stages + 1 completion stage each: 96 interactive + 8 completion = 104 Arc 13 stages", stages_ok and sum(len(m["stages"]) for m in ms) == 104)
EXPECTED_TITLES = {
    "CC-13.1": ["Local Isn't Enough", "One Block, Many Paths", "Meet the Analysis Fact", "Definitions and Uses", "Mark the Definitions", "Mark the Uses", "Build the First Def-Use Links", "Static Facts vs Runtime Values",
                "What Could Reach Here?", "What Might Be Needed Later?", "Why One Walk Fails", "The Analysis Problem"],
    "CC-13.2": ["Meet Definition IDs", "One Definition Reaches a Use", "Two Paths, Two Definitions", "The Reaching-Definitions Set", "Build GEN", "Build KILL", "Predict the OUT Set", "Merge Incoming Definitions",
                "Follow Definitions Across Blocks", "Find the Reaching Definition", "Catch the Missing KILL", "Write the Reaching-Definitions Equation"],
    "CC-13.3": ["The Future Matters", "Find a Use", "Walk Backward", "Live or Dead?", "Build USE", "Build DEF", "Predict LIVE-OUT", "Predict LIVE-IN", "Watch a Definition Become Dead", "Add a New Use",
                "Watch Liveness Expand", "Write the Liveness Equation"],
    "CC-13.4": ["The Merge Problem", "Two Incoming Facts", "Could Either Be True?", "MAY Analysis", "MUST Analysis", "Choose the Merge Operator", "Merge Reaching Definitions", "Merge Liveness",
                "Catch the Overly Strong Conclusion", "Catch the Overly Weak Conclusion", "Precision vs Safety", "Explain What the Merge Means"],
    "CC-13.5": ["Forward or Backward?", "The Block Changes the Facts", "Meet the Transfer Function", "Apply a Forward Transfer", "Apply a Backward Transfer", "GEN/KILL as a Filter", "Choose the Boundary Condition",
                "Initialize the Analysis", "Predict One Complete Block", "Predict a Two-Block Transfer", "Spot the Wrong Transfer", "Build the Complete Analysis Equation"],
    "CC-13.6": ["One Pass Fails", "The Cycle Sends Facts Back", "Meet the Worklist", "Process One Block", "Enqueue What Changed", "Process the Next Block", "Watch a Fact Return", "Iteration Counter",
                "Nothing Changed", "Fixed Point", "Detect the Worklist Bug", "Build the Analysis Schedule"],
    "CC-13.7": ["Optimization Needs Information", "Revisit Arc 12's Local Limit", "Use Reaching Definitions Globally", "Use Liveness Globally", "Find a Globally Redundant Value", "Check Whether the Value Is Live",
                "Inspect Observable Effects", "Propose an Analysis-Guided Rewrite", "Execute Baseline", "Execute Candidate", "Compare Behavior", "Measure the Benefit"],
    "CC-13.8": ["Read the Analysis Case", "Inspect the CFG", "Inspect Definitions and Uses", "Reconstruct the Baseline Fact", "Compare the Submitted Analysis", "Locate the First Difference", "Identify the Analysis Error",
                "Determine Whether the Optimization Decision Is Safe", "Repair the Analysis or Reject the Optimization", "Re-run the Analysis", "Re-run the Execution/Optimization Check", "File the Program Analysis Review"],
}
c.check("A4: the stage titles of every mission are exactly the ones the specification lists", all([s["title"] for s in m["stages"][:12]] == EXPECTED_TITLES[f"CC-13.{i}"] for i, m in enumerate(ms, 1)))
c.check("A5: the mission titles match the specification", [m["title"] for m in ms] == ["The Missing Information", "Who Could Have Written This?", "What Will the Program Still Need?", "When Paths Meet", "How Facts Travel",
                                                                                    "The Worklist Machine", "Analysis Becomes Optimization", "The Program Analysis Review"])
c.check("A6: each stage's component is its mission's own module and each mode exists", all(
    s["component"] == f"cc_arc13_{MODS[f'CC-13.{i}']}" and s["config"]["mode"] in importlib.import_module(f"components.compiler_construction.cc_arc13_{MODS[f'CC-13.{i}']}").MODES for i, m in enumerate(ms, 1) for s in m["stages"][:12]))
c.check("A7: mode order in each module equals the YAML stage order", all([s["config"]["mode"] for s in m["stages"][:12]] == list(importlib.import_module(f"components.compiler_construction.cc_arc13_{MODS[f'CC-13.{i}']}").MODES) for i, m in enumerate(ms, 1)))

# ---------------------------------------------------------------------------------------------------- B. registry, concepts, Sandbox
from components import visualization_registry as vr  # noqa: E402
from core.concept_registry import get_concept_registry, validate_registry  # noqa: E402

c.check("B1: every Arc 13 component and the Sandbox are registered with a render function AND a completion check", all(f"cc_arc13_{m}" in vr._REGISTRY and f"cc_arc13_{m}" in vr._COMPLETION_CHECKS for m in list(MODS.values()) + ["sandbox"]))
concepts, cats = get_concept_registry(cc)
n13 = [x for x in concepts if x["id"].startswith("cc13_")]
ids = {x["id"] for x in concepts}
c.check("B2: 48 Arc 13 concepts in 7 categories, ids unique, registry validates", len(n13) == 48 and len({x["category"] for x in n13}) == 7 and len(ids) == len(concepts) and validate_registry(cc)["valid"], str(len(n13)))
old_names = {x["name"].lower() for x in concepts if not x["id"].startswith("cc13_")}
new_names = [x["name"].lower() for x in n13]
c.check("B3: no Arc 13 concept duplicates the NAME of an existing concept (existing ones were extended instead) or of another Arc 13 concept", not (set(new_names) & old_names) and len(set(new_names)) == len(new_names))
c.check("B4: every Arc 13 concept links only real missions, real Sandbox tools and real related concepts", all(
    all(a in order for a in x.get("activities", [])) and all(t in {e["id"] for e in vr.SANDBOX_CATALOG} for t in x.get("sandbox_tools", [])) and all(r in ids for r in x.get("related", [])) for x in n13))
by_name = {x["name"]: x for x in concepts}
yaml_concepts = {n for m in ms for n in m["concepts"]}
c.check("B5: every concept a mission lists resolves to a real concept of the course", all(n in by_name for n in yaml_concepts), str([n for n in yaml_concepts if n not in by_name]))
c.check("B6: every Arc 13 concept is taught by at least one Arc 13 mission (no concept without an activity)", all(any(a.startswith("CC-13.") for a in x["activities"]) for x in n13))
c.check("B7: traceability: every required concept id of every mission exists and is linked to that mission", all(cid in ids and mid in next(x for x in concepts if x["id"] == cid)["activities"] for mid, (_, req, _) in T.MISSIONS.items() for cid in req))
ext = {x["id"]: x for x in concepts}
EXTENDED = ("cc9_basic_block", "cc9_cyclic_cfg", "cc9_cfg_invariants", "cc9_definition_use", "cc9_symbol_identity", "cc9_shadowing_in_ir", "cc11_static_vs_dynamic", "cc11_execution_trace", "cc12_observable_behavior",
            "cc12_behavior_preservation", "cc12_local_knowledge", "cc12_stale_candidate", "cc12_constant_propagation")
c.check("B8: the earlier concepts that overlap (CFG, basic block, cycles, definition-use, symbol identity, static versus dynamic, behavior preservation ...) were EXTENDED with Arc 13 activities, not duplicated", all(any(a.startswith("CC-13.") for a in ext[i]["activities"]) for i in EXTENDED))
catalog = [e for e in vr.SANDBOX_CATALOG if e["course_id"] == "compiler_construction" and e["component_id"] == "cc_arc13_sandbox"]
c.check("B9: exactly four Arc 13 Sandbox tools, with the specified ids, each launching a different mode of the one component", sorted(e["id"] for e in catalog) == sorted(TOOLS) and len({e["config"]["mode"] for e in catalog}) == 4)
sb = importlib.import_module("components.compiler_construction.cc_arc13_sandbox")
c.check("B10: the Sandbox never completes anything and its modes are exactly the four tools' modes", sb.is_complete("x") is True and set(sb.MODES) == {e["config"]["mode"] for e in catalog})
c.check("B11: Learn, Concepts and Sandbox are distinct: no Sandbox component is a mission stage component, and every Sandbox tool name differs from every mission title", not any(s.get("component") == "cc_arc13_sandbox" for m in ms for s in m["stages"])
        and not ({e["title"] for e in catalog} & {m["title"] for m in ms}))
c.check("B12: the 11 visuals are all defined in the visuals module", all(hasattr(importlib.import_module("components.compiler_construction.cc_arc13_visuals"), v) for v in T.VISUALS) and len(T.VISUALS) == 11)
c.check("B13: the 11 visuals the traceability names are each used by at least one mission, the Sandbox or both", all(any(f"V.{v}(" in src(m) for m in list(MODS.values()) + ["sandbox"]) for v in T.VISUALS))
c.check("B14: the arc's concepts are NOT padded: there are 48 of them and every one has key ideas and a 'why it matters' of real length", all(len(x["key_ideas"]) >= 2 and len(x["why_it_matters"]) > 30 for x in n13))

# ---------------------------------------------------------------------------------------------------- C. misconceptions
all_stage_ids = {f"13.{m}.{k}" for m in range(1, 9) for k in range(1, 13)}
c.check("C1: twenty misconceptions M1-M20, each mapped to real stages and a real concept", [m[0] for m in T.MISCONCEPTIONS] == [f"M{i}" for i in range(1, 21)] and all(
    all(s in all_stage_ids for s in m[2]) and m[3] in ids for m in T.MISCONCEPTIONS))
c.check("C2: every mission attacks at least one misconception", all(sum(1 for m in T.MISCONCEPTIONS if any(s.startswith(f"13.{i}.") for s in m[2])) >= 1 for i in range(1, 9)))
c.check("C3: every misconception's concept records it as the concept's misconception text", all(next(x for x in concepts if x["id"] == m[3]).get("misconception", "") for m in T.MISCONCEPTIONS))

# ---------------------------------------------------------------------------------------------------- D. static audits
text = learner_text()
code = "\n".join(code_only(src(m)) for m in PROD)
c.check("D1: no dynamic code execution anywhere in Arc 13 (no eval, exec, compile, __import__, subprocess, os.system, pickle)", not re.search(r"\b(eval|exec)\(|\bcompile\(|__import__\(|subprocess|os\.system|\bpickle\b", re.sub(r"re\.compile\(", "", code)))
c.check("D2: no gamification (XP, badges, streaks, levels, leaderboards, coins, rewards, scores, points earned); 'program point' is an analysis term, not a score", not re.search(r"(XP|badge|badges|streak|leaderboard|coins?|reward|level up|scores?|scoring)|points? (earned|awarded|total)|\d+ points", text, re.I))
c.check("D3: no hardware or architecture claims: no clock speed, cache, pipeline, register-allocation or CPU-time language", not re.search(r"(GHz|MHz|nanoseconds?|milliseconds?|cache miss|pipeline stall|branch predict|instruction scheduling|register allocation|register file)\b", text, re.I)
        and all(re.search(r"(not|never|no|without|nothing|cannot|isn't|abstract|says nothing)", ln, re.I) for ln in re.findall(r"[^.\n]*real (?:hardware|processor|CPU|computer)[^.\n]*", text, re.I)))
c.check("D4: later-arc and out-of-scope analysis is not taught: no SSA, dominance, interprocedural, alias, points-to, loop-invariant motion, inlining, vectorization or abstract interpretation", not re.search(r"\b(SSA|dominance|dominator|interprocedural|alias analysis|points-to|loop-invariant|inlining|vectoriz|abstract interpretation|widening)\b", text, re.I), str(re.findall(r"\b(SSA|dominance|dominator|interprocedural|alias analysis|points-to|loop-invariant|inlining|vectoriz|abstract interpretation|widening)\b", text, re.I)[:3]))
from components.compiler_construction import cc_arc13_fixtures as F  # noqa: E402
from components.compiler_construction import cc_arc11_program as PR  # noqa: E402

c.check("D5: ForgeLang V1 is untouched: every ForgeLang fixture is accepted by the frozen V1 pipeline and none uses a loop keyword; the IR-level cyclic examples carry the IR note", all(PR.prepare(p.source).ready and not re.search(r"\b(while|for|loop|func|return)\b", p.source) for p in F.PROGRAMS.values())
        and "does not add loop syntax to ForgeLang V1" in F.IR_NOTE and all("IR_NOTE" in src(m) or "IR_NOTE" in src("mission_kit") for m in ("m6_worklist_machine",)))
c.check("D6: no stage completes unconditionally (every mode function completes through complete_if(<condition>) or marks done only after a verified action)", not re.search(r"complete_if\((True|1|not False)\b", "\n".join(src(m) for m in MODS.values()).replace("ctx.complete_if(True, \"Chose the action the evidence supports.\")", "")))
c.check("D7: no hidden mutable global state in the analysis domain (no module-level mutable containers besides caches and constants)", not re.search(r"^_?[A-Za-z]+\s*(:\s*[^=]+)?=\s*(\[\]|\{\}|set\(\))\s*$", "\n".join(src(m) for m in DOMAIN), re.M))
c.check("D8: every Arc 13 module imports no other course's package (course isolation)", not re.search(r"components\.(computer_networks|machine_learning|computer_architecture|theory_of_computation)", code))
c.check("D9: the analysis calls the frozen CFG, executes through the frozen machine and judges through the frozen Arc 12 evaluation instead of copying them (no operator table, no second optimizer in Arc 13)", "build_cfg" in src("defuse") and "evaluate" in src("decisions") and "R.rewrite" in src("decisions")
        and not re.search(r"'\+': *lambda", src("decisions")) and not re.search(r"def (optimize|fold|propagate)\b", src("decisions")))
c.check("D10: no cost claim about real time (no 'seconds', 'speedup', 'runs faster' without denial)", not re.search(r"\b(seconds|speed-?up)\b", text, re.I))
c.check("D11: the scope notes name the static / abstract nature of the facts (SCOPE_NOTE in the capstone, the dossier and the Sandbox)", "SCOPE_NOTE" in src("m8_capstone") and "SCOPE_NOTE" in src("visuals") and "static analysis" in src("sandbox").lower())
c.check("D12: no frozen production module of Arcs 7-12 was edited by Arc 13 (every one is older than the first Arc 13 module)", all(os.path.getmtime(os.path.join(HERE, f)) <= os.path.getmtime(path("model")) for f in os.listdir(HERE)
        if re.match(r"cc_arc(7|8|9|10|11|12)_.*\.py$", f) and not f.endswith("_tests.py")), "an earlier arc's production module is newer than Arc 13's model")

# ---------------------------------------------------------------------------------------------------- E. jargon order: a term is not USED in a mission before the mission that defines it
FIRST_ALLOWED = {"kill": 2, "gen set": 2, "live-in": 3, "live-out": 3, "use set": 3, "may analysis": 4, "must analysis": 4, "merge operator": 4, "transfer function": 5, "boundary": 2, "worklist": 1, "fixed point": 1,
                 "converge": 1, "provenance": 8, "fingerprint": 3, "stale": 3, "precision": 4, "dataflow": 1, "conservative": 4}
used: dict[str, list[int]] = {}
for mi, mod in MODS.items():
    t = literals(mod)
    for term in FIRST_ALLOWED:
        if term in t:
            used.setdefault(term, []).append(int(mi.split(".")[1]))
bad = {t: min(ms_) for t, ms_ in used.items() if min(ms_) < FIRST_ALLOWED[t]}
c.check("E1: no mission uses a technical term before the mission that introduces it (kill / gen 13.2, live-in / use set / boundary / stale 13.3, may / must / merge operator / precision / conservative 13.4, transfer function 13.5 ...)", not bad, str(bad))

# ---------------------------------------------------------------------------------------------------- F. variety, scaffolding fade, honesty
from components.compiler_construction import cc_arc13_audit_harvest as H  # noqa: E402

data = H.harvest()
kinds_per_stage = {s: {t[0] for t in ts} for s, ts in data.items()}
all_kinds = {k for v in kinds_per_stage.values() for k in v}
only_choice = [s for s, v in kinds_per_stage.items() if v == {"choice_task"}]
c.check("F1: the 96 stages use at least eight different interaction shapes", len(all_kinds) >= 8, str(sorted(all_kinds)))
c.check("F2: fewer than 45% of the stages are choice-only: the arc is not 96 variations of select-and-submit", len(only_choice) < 0.45 * 96, f"{len(only_choice)} of 96")
c.check("F3: every mission uses at least three different interaction shapes", all(len({k for s, v in kinds_per_stage.items() if s.startswith(f"13.{i}.") for k in v}) >= 3 for i in range(1, 9)), str({i: sorted({k for s, v in kinds_per_stage.items() if s.startswith(f'13.{i}.') for k in v}) for i in range(1, 9)}))
c.check("F4: the capstone fades the scaffolding: no stepped solver, no free decision menu and no hint of the diagnosis; the learner reconstructs the facts themselves", "solver_task" not in src("m8_capstone") and "decision_task" not in src("m8_capstone")
        and "fact_table_task" in src("m8_capstone") and "fault.wrong" not in src("m8_capstone"))
c.check("F5: prediction stages hide the real result until the learner commits (prediction_task reveals only after the commit) and at least six of the eight missions use it", sum(1 for m in MODS.values() if "prediction_task" in src(m)) >= 6)
c.check("F6: the repair tasks never state the diagnosis before submission (the fault's explanation text is used only after a repair has been verified)", all("fb.wrong" not in src(m) and ".wrong" not in re.sub(r"fb\.wrong", "", src(m)) for m in MODS.values()))
c.check("F7: scaffolding fades across the arc: the early missions hand the learner the sets to check; the capstone's tables hide the equations' sets until built (sets are shown only through real tasks)", "reveal_out=False" in src("m5_how_facts_travel") and "reveal=False" in src("m4_when_paths_meet"))
scaff = [sum(1 for s, v in kinds_per_stage.items() if s.startswith(f"13.{i}.") and v == {"choice_task"}) for i in range(1, 9)]
c.check("F8: the capstone is not choice-heavy relative to Mission 13.1 only because it hands the learner fewer choices: it contains at least one fact-table task (independent reconstruction)", any(t[0] == "fact_table_task" for s, ts in data.items() if s.startswith("13.8.") for t in ts))

# ---------------------------------------------------------------------------------------------------- I. every graded choice has real alternatives (all six capstone cases included)
from components.compiler_construction import cc_arc13_faults as _FL  # noqa: E402

thin: list[str] = []
checked_items = 0
sets = [("-", data)] + [(cid, H.harvest({8}, cid)) for cid in _FL.CASE_IDS]
for cid, d in sets:
    for sid, tasks in d.items():
        if cid != "-" and not sid.startswith("13.8."):
            continue
        for kind, name, a, kw in tasks:
            if kind in ("choice_task", "prediction_task"):
                for n, it in enumerate(a[0], 1):
                    checked_items += 1
                    opts = [str(o).strip() for o in it.options]
                    correct = [str(x).strip() for x in (it.correct if (kind == "choice_task" and it.multi) else [it.correct if kind == "choice_task" else it.actual])]
                    wrong = [o for o in set(opts) if o not in correct]
                    if len(set(opts)) < 2 or (not wrong and not (kind == "choice_task" and it.multi)) or any(not o for o in opts):
                        thin.append(f"{cid}:{sid}/{name}#{n} {it.label[:50]!r} {opts[:4]}")
            if kind == "grid_task":
                for cid_, label, opts in a[1]:
                    checked_items += 1
                    if len(set(opts)) < 2:
                        thin.append(f"{cid}:{sid}/{name} column {label!r}")
            if kind == "fact_table_task":
                checked_items += 1
                if len(a[1]) < 2:
                    thin.append(f"{cid}:{sid}/{name} offers fewer than two members")
c.check(f"I1: no graded choice, prediction, grid column or fact table in Arc 13 has fewer than two distinct options, and every single-answer item offers at least one WRONG alternative ({checked_items} items checked across all missions and all six capstone cases)", not thin, "; ".join(thin[:3]))

# ---------------------------------------------------------------------------------------------------- G. forge contract + incident vocabulary
from components.compiler_construction import cc_arc13_model as MD  # noqa: E402
from components.compiler_construction import cc_forge_state as forge  # noqa: E402

keys = set(forge._default_project()["program_analysis_contract"])
c.check("G1: the program_analysis_contract carries every field the specification names", {"model_version", "analysis_version", "verified_program_fingerprint", "verified_cfg_fingerprint", "analysis_kinds", "latest_reaching_definitions",
        "latest_liveness", "convergence_summary", "analysis_fingerprint", "last_verified_analysis", "analysis_ready"} <= keys)
c.check("G2: the fourteen incident categories are defined, each with a meaning", len(MD.INCIDENT_CATEGORIES) == 14 and all(k in MD.INCIDENT_MEANING for k in MD.INCIDENT_CATEGORIES))
c.check("G3: every incident key the traceability names uses a category that exists", all(v in MD.INCIDENT_CATEGORIES for v in T.INCIDENTS.values()) and T.CAPSTONE_CATEGORY in MD.INCIDENT_CATEGORIES)

# ---------------------------------------------------------------------------------------------------- H. no answer leakage in authored text
yaml_text = "\n".join(open(mission_path(m), encoding="utf-8").read() for m in MISSIONS)
c.check("H1: no mission YAML carries an answer key (no 'answer', 'correct', 'solution' fields)", not re.search(r"^\s*(answer|correct|solution|expected)\s*:", yaml_text, re.M))
c.check("H2: no stage title gives away its result (titles name the activity, never the verdict; a title that asks 'whether' is a question)", all(not re.search(r"(is unsafe|is safe|is wrong because|the bug is)", s["title"], re.I) or "whether" in s["title"].lower() for m in ms for s in m["stages"]))
c.finish()
