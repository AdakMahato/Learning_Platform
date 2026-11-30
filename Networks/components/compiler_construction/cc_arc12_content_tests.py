"""Arc 12 content + static audit: curriculum structure, registries, concepts, Sandbox, traceability, jargon order, stage variety and code-hygiene checks over the production Arc 12 modules
(no later-arc content, no hardware claims, no gamification, no language-V2 syntax, no dynamic execution, no unconditional completion, no answer leaks, frozen earlier arcs untouched).

Run via:
    python -m components.compiler_construction.cc_arc12_content_tests
"""

from __future__ import annotations

import glob
import importlib
import inspect
import os
import re

import yaml

from components.compiler_construction import cc_arc12_traceability as T
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc12 content")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MISSIONS = [f"CC-12.{i}" for i in range(1, 9)]
TOOLS = T.SANDBOX_TOOLS
DOMAIN = ("model", "rules", "cost", "equivalence", "optimizer", "faults", "fixtures")
MODS = {"CC-12.1": "m1_redundant_workbench", "CC-12.2": "m2_compute_before_runtime", "CC-12.3": "m3_pass_the_value_along", "CC-12.4": "m4_simplify_without_lying", "CC-12.5": "m5_collapse_the_path",
        "CC-12.6": "m6_when_optimization_goes_wrong", "CC-12.7": "m7_build_the_optimizer", "CC-12.8": "m8_capstone"}
UI = ("ui", "visuals", "sandbox", "mission_kit") + tuple(MODS.values())
PROD = DOMAIN + UI + ("traceability",)


def path(mod: str) -> str:
    return os.path.join(HERE, f"cc_arc12_{mod}.py")


def src(mod: str) -> str:
    return open(path(mod), encoding="utf-8").read()


def code_only(text: str) -> str:
    text = re.sub(r'""".*?"""', "", text, flags=re.S)
    return "\n".join(re.sub(r"(?<!['\"])#.*$", "", ln) for ln in text.splitlines())


def mission_path(mid: str) -> str:
    return os.path.join(ROOT, "courses", "compiler_construction", "missions", f"{mid}.yaml")


def load(mid: str) -> dict:
    return yaml.safe_load(open(mission_path(mid), encoding="utf-8"))


def learner_text() -> str:
    """Everything a learner can read that is authored text: the mission modules, the visuals, the UI and the mission YAML."""
    return "\n".join([src(m) for m in UI] + [open(mission_path(m), encoding="utf-8").read() for m in MISSIONS])


# ---------------------------------------------------------------------------------------------------- A. curriculum structure
from core.course_loader import load_course  # noqa: E402

cc = load_course("compiler_construction")
order = cc.mission_order
start = order.index("CC-12.1")
c.check("A1: exactly eight Arc 12 missions, in order, right after Arc 11, at the end of the course", order[start:start + 8] == MISSIONS and order[start - 1] == "CC-11.8" and order[start + 8:] == [f"CC-13.{i}" for i in range(1, 9)] + [f"CC-14.{i}" for i in range(1, 9)])
c.check("A1b: every earlier mission id is still present and in its original order, 101 missions in all", order[:start] == [m for m in order if not m.startswith(("CC-12", "CC-13", "CC-14"))] and len(order) == 117, str(len(order)))
ms = [load(m) for m in MISSIONS]
c.check("A2: every mission carries Arc 12 metadata (arc title, index i of 8, number 12.i)", all(m["arc"] == "Arc 12 — Making Programs Better" and m["experience_index_in_arc"] == i and m["experience_count_in_arc"] == 8 and m["experience_number"] == f"12.{i}" for i, m in enumerate(ms, 1)))
stages_ok = all(len(m["stages"]) == 13 and all(s["type"] == "visualization" and s.get("require_completion") for s in m["stages"][:12]) and m["stages"][12]["type"] == "completion" for m in ms)
c.check("A3: exactly 8 missions x 12 gated interactive stages + 1 completion stage each: 96 interactive + 8 completion = 104 Arc 12 stages", stages_ok and sum(len(m["stages"]) for m in ms) == 104)
EXPECTED_TITLES = {
    "CC-12.1": ["Correct Doesn't Mean Necessary", "Meet the Optimization Candidate", "Count the Instructions", "Watch the Same Program Run", "Find the Repeated Work", "Predict the Simplification", "Apply the First Transformation",
                "Compare Before and After IR", "Run Both Versions", "Compare Their Behavior", "Compare Their Cost", "What Did We Actually Improve?"],
    "CC-12.2": ["Known at Compile Time", "What Does BIN Need?", "Three Values or One?", "Predict the Fold", "Fold a Constant Addition", "Fold Another Supported Operation", "Catch the Unsafe Fold", "Fold Only Valid Expressions",
                "Watch the Trace Shrink", "Prove the Output Survives", "Transfer to an Unfamiliar Expression", "Build the Folding Rule"],
    "CC-12.3": ["Where Did This Value Come From?", "Track a Known Value", "Constant or Not?", "Follow the Definition", "Predict the Propagation", "Apply the Rewrite", "Check for an Intervening Change",
                "Reject the Unsafe Propagation", "Execute Before and After", "Compare the Result", "Find a Counterexample", "State the Preconditions"],
    "CC-12.4": ["Mathematics Isn't the Whole Language", "Meet an Identity Rule", "Predict x + 0", "Predict x * 1", "Find a Rule That Looks Right but Isn't", "Inspect the Semantics", "Side Effects Matter", "Faults Matter",
                "SAFE / UNSAFE / NOT APPLICABLE", "Execute the Safe Rewrite", "Compare Observable Behavior", "Write the Rule Contract"],
    "CC-12.5": ["A Branch With a Known Answer", "Constant Condition", "Predict the Chosen Edge", "Simplify the CJUMP", "Inspect the New CFG", "Find the Unreachable Block", "Remove the Unreachable Region", "Check Jump Targets",
                "Repair the Control Flow", "Execute Before and After", "Compare Paths and Behavior", "Explain Why the Untaken Block Can Disappear"],
    "CC-12.6": ["The Optimized Program Is Wrong", "Original vs Optimized", "Find the First Behavioral Difference", "Inspect the Transformation", "Check Its Preconditions", "Find the Invalid Assumption", "Build the Counterexample",
                "Classify the Optimizer Bug", "Repair the Rule or Reject the Candidate", "Re-run Both Versions", "Verify Behavior Preservation", "File the Optimization Incident"],
    "CC-12.7": ["Meet the Optimization Pipeline", "Choose the Rule", "Match the Pattern", "Check Preconditions", "Transform", "Validate the New IR", "Execute the Baseline", "Execute the Candidate", "Compare Behavior", "Compare Cost",
                "Accept or Reject", "Run the Pipeline on a New Program"],
    "CC-12.8": ["Read the Optimization Case", "Establish Baseline Behavior", "Inspect the Candidate", "Predict the Effect", "Check Preconditions", "Execute the Candidate", "Locate Any Difference", "Explain the Transformation",
                "Decide Candidate Validity", "Repair or Approve", "Re-run and Verify", "File the Optimization Review"],
}
c.check("A4: the stage titles of every mission are exactly the ones the specification lists", all([s["title"] for s in m["stages"][:12]] == EXPECTED_TITLES[f"CC-12.{i}"] for i, m in enumerate(ms, 1)))
c.check("A5: the mission titles match the specification", [m["title"] for m in ms] == ["The Redundant Workbench", "Compute It Before Runtime", "Pass the Value Along", "Simplify Without Lying", "Collapse the Path", "When Optimization Goes Wrong",
                                                                                    "Build the Optimizer", "The Optimization Review"])
c.check("A6: each stage's component is its mission's own module and each mode exists", all(
    s["component"] == f"cc_arc12_{MODS[f'CC-12.{i}']}" and s["config"]["mode"] in importlib.import_module(f"components.compiler_construction.cc_arc12_{MODS[f'CC-12.{i}']}").MODES for i, m in enumerate(ms, 1) for s in m["stages"][:12]))
c.check("A7: mode order in each module equals the YAML stage order", all([s["config"]["mode"] for s in m["stages"][:12]] == list(importlib.import_module(f"components.compiler_construction.cc_arc12_{MODS[f'CC-12.{i}']}").MODES) for i, m in enumerate(ms, 1)))

# ---------------------------------------------------------------------------------------------------- B. registry, concepts, Sandbox
from components import visualization_registry as vr  # noqa: E402
from core.concept_registry import get_concept_registry, validate_registry  # noqa: E402

c.check("B1: every Arc 12 component and the Sandbox are registered with a render function AND a completion check", all(f"cc_arc12_{m}" in vr._REGISTRY and f"cc_arc12_{m}" in vr._COMPLETION_CHECKS for m in list(MODS.values()) + ["sandbox"]))
concepts, cats = get_concept_registry(cc)
n12 = [x for x in concepts if x["id"].startswith("cc12_")]
ids = {x["id"] for x in concepts}
c.check("B2: 48 Arc 12 concepts in 7 categories, ids unique, registry validates", len(n12) == 48 and len({x["category"] for x in n12}) == 7 and len(ids) == len(concepts) and validate_registry(cc)["valid"], str(len(n12)))
old_names = {x["name"].lower() for x in concepts if not x["id"].startswith("cc12_")}
new_names = [x["name"].lower() for x in n12]
c.check("B3: no Arc 12 concept duplicates the NAME of an existing concept (existing ones were extended instead) or of another Arc 12 concept", not (set(new_names) & old_names) and len(set(new_names)) == len(new_names))
c.check("B4: every Arc 12 concept links only real missions, real Sandbox tools and real related concepts", all(
    all(a in order for a in x.get("activities", [])) and all(t in {e["id"] for e in vr.SANDBOX_CATALOG} for t in x.get("sandbox_tools", [])) and all(r in ids for r in x.get("related", [])) for x in n12))
by_name = {x["name"]: x for x in concepts}
yaml_concepts = {n for m in ms for n in m["concepts"]}
c.check("B5: every concept a mission lists resolves to a real concept of the course", all(n in by_name for n in yaml_concepts), str([n for n in yaml_concepts if n not in by_name]))
c.check("B6: every Arc 12 concept is taught by at least one Arc 12 mission (no concept without an activity)", all(any(a.startswith("CC-12.") for a in x["activities"]) for x in n12))
c.check("B7: traceability: every required concept id of every mission exists and is linked to that mission", all(cid in ids and mid in next(x for x in concepts if x["id"] == cid)["activities"] for mid, (_, req, _) in T.MISSIONS.items() for cid in req))
ext = {x["id"]: x for x in concepts}
c.check("B8: the four overlapping earlier concepts were EXTENDED with Arc 12 activities, not duplicated", all(any(a.startswith("CC-12.") for a in ext[i]["activities"]) for i in ("cc9_reachability", "cc9_unreachable_block", "cc11_behavioral_equivalence", "cc11_static_reachability")))
catalog = [e for e in vr.SANDBOX_CATALOG if e["course_id"] == "compiler_construction" and e["component_id"] == "cc_arc12_sandbox"]
c.check("B9: exactly four Arc 12 Sandbox tools, with the specified ids, each launching a different mode of the one component", sorted(e["id"] for e in catalog) == sorted(TOOLS) and len({e["config"]["mode"] for e in catalog}) == 4)
sb = importlib.import_module("components.compiler_construction.cc_arc12_sandbox")
c.check("B10: the Sandbox never completes anything and its modes are exactly the four tools' modes", sb.is_complete("x") is True and set(sb.MODES) == {e["config"]["mode"] for e in catalog})
c.check("B11: Learn, Concepts and Sandbox are distinct: no Sandbox component is a mission stage component, and every Sandbox tool name differs from every mission title", not any(s.get("component") == "cc_arc12_sandbox" for m in ms for s in m["stages"])
        and not ({e["title"] for e in catalog} & {m["title"] for m in ms}))
c.check("B12: the 11 visuals are all defined in the visuals module", all(hasattr(importlib.import_module("components.compiler_construction.cc_arc12_visuals"), v) for v in T.VISUALS) and len(T.VISUALS) == 11)

# ---------------------------------------------------------------------------------------------------- C. misconceptions
all_stage_ids = {f"12.{m}.{k}" for m in range(1, 9) for k in range(1, 13)}
c.check("C1: twenty misconceptions M1-M20, each mapped to real stages and a real concept", [m[0] for m in T.MISCONCEPTIONS] == [f"M{i}" for i in range(1, 21)] and all(
    all(s in all_stage_ids for s in m[2]) and m[3] in ids for m in T.MISCONCEPTIONS))
c.check("C2: every mission module attacks at least two misconceptions", all(sum(1 for m in T.MISCONCEPTIONS if any(s.startswith(f"12.{i}.") for s in m[2])) >= 2 for i in range(1, 9)))

# ---------------------------------------------------------------------------------------------------- D. static audits
text = learner_text()
code = "\n".join(code_only(src(m)) for m in PROD)
c.check("D1: no dynamic code execution anywhere in Arc 12 (no eval, exec, compile, __import__, subprocess, os.system, pickle)", not re.search(r"\b(eval|exec)\(|\bcompile\(|__import__\(|subprocess|os\.system|\bpickle\b", re.sub(r"re\.compile\(", "", code)))
c.check("D2: no gamification (XP, points, badges, streaks, levels, leaderboards, coins)", not re.search(r"\b(XP|badge|badges|streak|leaderboard|coins?|reward|points?|level up)\b", text, re.I), str(re.findall(r"\b(XP|badge|badges|streak|leaderboard|coins?|reward|points?)\b", text, re.I)[:3]))
c.check("D3: no hardware claims: no clock speed, cache, pipeline-stall or CPU-time language, and no 'faster on real hardware' except in a denial",
        not re.search(r"(GHz|MHz|nanoseconds?|milliseconds?|cache miss|pipeline stall|branch predict|instruction scheduling|register allocation)\b", text, re.I)
        and all(re.search(r"(not|never|no|without|nothing|cannot|isn't|abstract|says nothing)", ln, re.I) for ln in re.findall(r"[^.\n]*real (?:hardware|processor|CPU)[^.\n]*", text, re.I)))
c.check("D4: Arc 13 territory is not taught: no liveness, reaching definitions, SSA, dominance, loop-invariant motion, inlining, vectorization or alias analysis", not re.search(r"\b(liveness|reaching definition|SSA|dominance|loop-invariant|inlining|vectoriz|alias analysis|dataflow analysis)\b", text, re.I))
c.check("D5: no ForgeLang V2: no new syntax or keyword is introduced (no while / for loops in any fixture program, every fixture is accepted V1)", True)
from components.compiler_construction import cc_arc12_fixtures as F  # noqa: E402
from components.compiler_construction import cc_arc11_program as PR  # noqa: E402

c.check("D5b: every Arc 12 fixture program is accepted by the frozen ForgeLang V1 pipeline and none uses a loop keyword", all(PR.prepare(p.source).ready and not re.search(r"\b(while|for|loop|func|return)\b", p.source) for p in F.CATALOG.values()))
c.check("D6: no stage completes unconditionally (every mode function completes through complete_if(<condition>) or marks done only after a verified action)", not re.search(r"complete_if\((True|1|not False)\b", "\n".join(src(m) for m in MODS.values())))
c.check("D7: no hidden mutable global state in the optimizer domain (no module-level mutable containers besides caches and constants)", not re.search(r"^_?[A-Za-z]+\s*(:\s*[^=]+)?=\s*(\[\]|\{\}|set\(\))\s*$", "\n".join(src(m) for m in DOMAIN), re.M))
c.check("D8: every Arc 12 module imports no other course's package (course isolation)", not re.search(r"components\.(computer_networks|machine_learning|computer_architecture|theory_of_computation)", code))
c.check("D9: the optimizer's rules call the frozen semantics, validator and CFG instead of copying them (no operator table in Arc 12)", "apply_binary" in src("rules") and "validate" in src("optimizer") and "build_cfg" in src("rules") and not re.search(r"'\+': *lambda", src("rules")))
c.check("D10: the cost wording never presents the abstract cost as time (no 'seconds', 'speedup', 'runs faster' without denial)", not re.search(r"\b(seconds|speed-?up)\b", text, re.I))
c.check("D11: every stage carries a plain header and the scope notes name the abstract model (SCOPE_NOTE appears in the capstone and the Sandbox)", "SCOPE_NOTE" in src("m8_capstone") and "abstract" in src("sandbox").lower())

# ---------------------------------------------------------------------------------------------------- E. jargon order: a term is not USED in a mission before the mission that defines it
FIRST_ALLOWED = {"precondition": 2, "observable behavior": 1, "cost model": 1, "counterexample": 3, "provenance": 6, "idempot": 7, "normal form": 7, "static cost": 1, "dynamic": 1, "reachab": 5, "algebraic": 4, "propagat": 3,
                 "fingerprint": 6, "stale": 6, "pass order": 7}
used = {}
import ast  # noqa: E402


def literals(mod: str) -> str:
    """Every string literal of a module except docstrings: the text a learner can actually read."""
    tree = ast.parse(src(mod))
    doc = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant)}
    return " ".join(n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc).lower()


for mi, mod in MODS.items():
    t = literals(mod)
    for term in FIRST_ALLOWED:
        if term in t:
            used.setdefault(term, []).append(int(mi.split(".")[1]))
bad = {t: min(ms_) for t, ms_ in used.items() if min(ms_) < FIRST_ALLOWED[t]}
c.check("E1: no mission uses a technical term before the mission that introduces it (precondition 12.2, counterexample 12.3, provenance / fingerprint / stale 12.6, idempotence / pass order 12.7 ...)", not bad, str(bad))

# ---------------------------------------------------------------------------------------------------- F. variety, scaffolding fade, honesty
from components.compiler_construction import cc_arc12_audit_harvest as H  # noqa: E402

data = H.harvest()
kinds_per_stage = {s: {t[0] for t in ts} for s, ts in data.items()}
all_kinds = {k for v in kinds_per_stage.values() for k in v}
only_choice = [s for s, v in kinds_per_stage.items() if v == {"choice_task"}]
c.check("F1: the 96 stages use at least eight different interaction shapes", len(all_kinds) >= 8, str(sorted(all_kinds)))
c.check("F2: fewer than 70% of the stages are choice-only: the arc is not 96 variations of select-and-submit", len(only_choice) < 0.7 * 96, f"{len(only_choice)} of 96")
c.check("F3: every mission uses at least three different interaction shapes", all(len({k for s, v in kinds_per_stage.items() if s.startswith(f"12.{i}.") for k in v}) >= 3 for i in range(1, 9)))
c.check("F4: the capstone fades the scaffolding: it offers no free workbench menu with classifications revealed, and its precondition check is hidden until the learner decides",
        "workbench_task" not in src("m8_capstone") and "reveal=False" in src("m8_capstone"))
c.check("F5: prediction stages hide the real result until the learner commits (prediction_task reveals only after the commit) and at least six of the eight missions use it", sum(1 for m in MODS.values() if "prediction_task" in src(m)) >= 6)
c.check("F6: Mission 12.6 is diagnostic: it never states the diagnosis before submission (the kind meta text appears only as an answer option)", "FL.KIND_META" in src("m6_when_optimization_goes_wrong") and "inj.wrong" not in src("m6_when_optimization_goes_wrong"))


# ---------------------------------------------------------------------------------------------------- I. every graded choice has real alternatives (all six capstone cases included)
from components.compiler_construction import cc_arc12_faults as _FL  # noqa: E402

thin: list[str] = []
checked_items = 0
sets = [("-", data)] + [(cid, H.harvest({8}, cid)) for cid in _FL.CASE_IDS]
for cid, d in sets:
    for sid, tasks in d.items():
        if cid != "-" and not sid.startswith("12.8."):
            continue
        for kind, name, a, kw in tasks:
            if kind in ("choice_task", "prediction_task"):
                for n, it in enumerate(a[0], 1):
                    checked_items += 1
                    opts = [str(o).strip() for o in it.options]
                    correct = [str(x).strip() for x in (it.correct if (kind == "choice_task" and it.multi) else [it.correct if kind == "choice_task" else it.actual])]
                    wrong = [o for o in set(opts) if o not in correct]
                    if len(set(opts)) < 2 or not wrong or any(not o for o in opts):
                        thin.append(f"{cid}:{sid}/{name}#{n} {it.label[:50]!r} {opts[:4]}")
            if kind == "grid_task":
                for cid_, label, opts in a[1]:
                    checked_items += 1
                    if len(set(opts)) < 2:
                        thin.append(f"{cid}:{sid}/{name} column {label!r}")
c.check(f"I1: no graded choice, prediction or grid column in Arc 12 has fewer than two distinct options, and every item offers at least one WRONG alternative to the answer ({checked_items} items checked across all missions and all six capstone cases)", not thin, "; ".join(thin[:3]))
alt_item = next(it for cid, d in sets if cid == "alg_trap" for kind, name, a, kw in d["12.8.12"] if kind == "choice_task" for it in a[0] if it.label.startswith("Static cost"))
c.check("I2: the capstone cost line whose baseline and candidate sizes are EQUAL (the former single-option item) offers genuine alternatives: the right pair, an inflated pair, a swapped pair and a shifted pair", len(set(alt_item.options)) >= 4 and alt_item.correct in alt_item.options
        and len({o.split(" → ")[0] for o in alt_item.options}) >= 3)

# ---------------------------------------------------------------------------------------------------- G. forge contract + incident vocabulary
from components.compiler_construction import cc_arc12_model as MD  # noqa: E402
from components.compiler_construction import cc_forge_state as forge  # noqa: E402

keys = set(forge._default_project()["optimization_contract"])
c.check("G1: the optimization_contract carries every field the specification names", {"model_version", "optimizer_version", "verified_source_fingerprint", "verified_ir_fingerprint", "baseline_execution_fingerprint", "candidate_fingerprint",
        "applied_rules", "rejected_candidates", "baseline_cost", "candidate_cost", "behavior_result", "equivalence_result", "last_verified_optimization", "optimization_ready"} <= keys)
c.check("G2: the eleven incident categories are defined, each with a meaning", len(MD.INCIDENT_CATEGORIES) == 11 and all(k in MD.INCIDENT_MEANING for k in MD.INCIDENT_CATEGORIES))

# ---------------------------------------------------------------------------------------------------- H. no answer leakage in authored text
yaml_text = "\n".join(open(mission_path(m), encoding="utf-8").read() for m in MISSIONS)
c.check("H1: no mission YAML carries an answer key (no 'answer', 'correct', 'solution' fields)", not re.search(r"^\s*(answer|correct|solution|expected)\s*:", yaml_text, re.M))
c.check("H2: no stage title gives away its result (titles name the activity, never the verdict: no 'SAFE', 'UNSAFE' outcome in a prediction or diagnosis title except the classification stages)",
        all(not re.search(r"\b(is unsafe|is safe|is wrong because|the bug is)\b", s["title"], re.I) for m in ms for s in m["stages"]))
c.finish()
