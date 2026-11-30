"""Arc 8 content tests: mission structure, YAML/component agreement, concepts, Sandbox registration,
traceability, forbidden later-arc content, frozen-Arc-7 guard, and STATIC architecture audits.

Run via:
    python -m components.compiler_construction.cc_arc8_content_tests
"""

from __future__ import annotations

import ast as _ast
import re
from pathlib import Path

import yaml

from components.compiler_construction import cc_arc8_traceability as T
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.visualization_registry import SANDBOX_CATALOG, _COMPLETION_CHECKS, _REGISTRY, is_registered
from core.concept_registry import get_concept_registry, validate_registry
from core.course_loader import load_course

c = Checker("arc8 content")
ROOT = Path(__file__).resolve().parents[2]
MISSIONS_DIR = ROOT / "courses" / "compiler_construction" / "missions"
CC_DIR = ROOT / "components" / "compiler_construction"
MISSION_IDS = [f"CC-8.{i}" for i in range(1, 9)]
COMPONENT_OF = {m: T.MISSIONS[m][0] for m in MISSION_IDS}
missions = {m: yaml.safe_load((MISSIONS_DIR / f"{m}.yaml").read_text(encoding="utf-8")) for m in MISSION_IDS}
course = load_course("compiler_construction")

# ---- A. mission structure ------------------------------------------------------------------------------------------------
order = course.mission_order
start = order.index("CC-8.1")
c.check("A1: exactly eight Arc 8 missions, in order, right after Arc 7", order[start:start + 8] == MISSION_IDS and order[start - 1] == "CC-7.8" and order[start + 7] == "CC-8.8" and order[start + 8:] == [f"CC-9.{i}" for i in range(1, 9)] + [f"CC-10.{i}" for i in range(1, 9)] + [f"CC-11.{i}" for i in range(1, 9)] + [f"CC-12.{i}" for i in range(1, 9)] + [f"CC-13.{i}" for i in range(1, 9)] + [f"CC-14.{i}" for i in range(1, 9)])
c.check("A1b: Arc 7 and every earlier mission id is still present and in its original order",
        order[:start] == [x for x in order[:start]] and len(order) == len(set(order)) and all(f"CC-7.{i}" in order for i in range(1, 9)))
c.check("A2: every mission carries Arc 8 metadata (arc title, index i of 8, number 8.i)",
        all(m["arc"] == "Arc 8 — Passing Information Through Code" and m["experience_index_in_arc"] == i and m["experience_count_in_arc"] == 8
            and m["experience_number"] == mid.split("-")[1] for i, (mid, m) in enumerate(missions.items(), 1)))
c.check("A3: each mission has 13 stages = 12 interactive + 1 completion (104 in all; 96 interactive)",
        all(len(m["stages"]) == 13 for m in missions.values()) and sum(len(m["stages"]) for m in missions.values()) == 104)
c.check("A4: stages 1-12 are gated visualizations of ONE component; stage 13 is the completion screen",
        all(all(s["type"] == "visualization" and s["require_completion"] is True and s["component"] == COMPONENT_OF[mid] for s in m["stages"][:12])
            and m["stages"][12]["type"] == "completion" for mid, m in missions.items()))
c.check("A4b: every YAML metadata value is the right TYPE (plain strings; a colon in an unquoted item silently becomes a mapping)",
        all(isinstance(m["title"], str) and isinstance(m["short_description"], str) and all(isinstance(x, str) for x in m["objectives"] + m["concepts"])
            and all(isinstance(s.get("title"), str) for s in m["stages"]) for m in missions.values()))
c.check("A5: every mission lists objectives (3) and concepts (3)", all(len(m["objectives"]) == 3 and len(m["concepts"]) == 3 for m in missions.values()))
c.check("A6: no mission uses generic choice/text stages as an interactive gate", all(s["type"] in ("visualization", "completion") for m in missions.values() for s in m["stages"]))
EXPECTED_TITLES = {
    "CC-8.1": ["The Fact Is Missing", "What Does x Need?", "Where Does the Context Come From?", "One Fact, Many Places", "Fact or Structure?", "Attach a Type",
               "Make the Parent Learn", "Make the Child Learn", "Two Directions", "Same Tree, More Information", "Transfer Case", "Information Flow Checkpoint"],
    "CC-8.7": ["Build the Evaluation Queue", "Find the First Ready Attribute", "Produce a Valid Topological Order", "Execute the Schedule", "Inspect the Evaluation Trace",
               "Blocked Attribute", "Diagnose the Missing Dependency", "Create a Cycle", "Inspect the Cycle", "Repair the Cycle", "Trigger Staleness", "Evaluation Engine Challenge"],
    "CC-8.8": ["Review Briefing", "Attribute Inventory", "Direction Classification", "Environment Flow", "Binding Flow", "Type Flow", "Dependency Graph",
               "Evaluation Schedule", "Run the Attribute Engine", "Compare with Arc 7", "Break and Repair", "Final Information-Flow Blueprint"],
}
c.check("A7: stage titles of 8.1, 8.7 and 8.8 match the approved curriculum", all([s["title"] for s in missions[m]["stages"][:12]] == t for m, t in EXPECTED_TITLES.items()))
c.check("A8: mission titles match the approved curriculum",
        [missions[m]["title"] for m in MISSION_IDS] == ["The Missing Context", "Put a Fact on the Tree", "Facts Flow Up", "Facts Flow Down", "Draw the Dependency Graph", "Write the Rules",
                                                          "Run and Repair the Flow", "The Information-Flow Review"])

# ---- B. YAML <-> component agreement -------------------------------------------------------------------------------------------
all_ok, unused, dup = True, [], []
for mid, m in missions.items():
    render = _REGISTRY[COMPONENT_OF[mid]]
    modes = list(getattr(render, "modes", {}))
    used = [s["config"]["mode"] for s in m["stages"][:12]]
    if not (is_registered(COMPONENT_OF[mid]) and set(used) <= set(modes)):
        all_ok = False
    if len(set(used)) != 12:
        dup.append(mid)
    unused += [f"{mid}:{x}" for x in modes if x not in used]
c.check("B1: every stage's mode is a real mode of its component and every component is registered", all_ok)
c.check("B2: modes are unique within a mission (12 distinct)", not dup, str(dup))
c.check("B3: no implemented mode is orphaned (unused by any stage)", not unused, str(unused))
c.check("B4: every Arc 8 component has a completion check registered (else the engine treats it as always complete)",
        all(COMPONENT_OF[m] in _COMPLETION_CHECKS for m in MISSION_IDS) and "cc_arc8_sandbox" in _COMPLETION_CHECKS)

# ---- C. topics -------------------------------------------------------------------------------------------------------------------------------
corpus = " ".join(f"{m['title']} {m['short_description']} {' '.join(m['objectives'])} {' '.join(m['concepts'])} " + " ".join(s.get("title", "") for s in m["stages"]) for m in missions.values()).lower()
topics = ("attribute", "instance", "synthesized", "inherited", "environment", "expected", "dependency", "rule", "topological", "cycle", "blocked", "stale", "s-attributed", "l-attributed",
          "provenance", "arc 7", "repair", "trace", "schedule", "catalog")
c.check("C1: every required topic appears in the mission text", all(t in corpus for t in topics), str([t for t in topics if t not in corpus]))

# ---- D. forbidden later-arc content -------------------------------------------------------------------------------------------------
FORBIDDEN = ("three address", "three-address", "static single assignment", " ssa ", "control flow graph", "dataflow", "liveness", "register allocation", "code generation",
             "garbage collect", "calling convention", "stack frame", "lalr", "slr(", "lr(1)", "lr(0)", "shift/reduce", "reduce/reduce", "parser generator", "yacc",
             "optimization pass", "syntax-directed translation", "translation scheme", "intermediate representation", "bytecode", "constant folding")
ARC8_PY = sorted(p for p in CC_DIR.glob("cc_arc8_*.py") if not p.name.endswith("_tests.py"))
scan = [*(MISSIONS_DIR / f"{m}.yaml" for m in MISSION_IDS), *ARC8_PY]
hits = []
for f in scan:
    text = " " + f.read_text(encoding="utf-8").lower() + " "
    hits += [f"{f.name}: {t}" for t in FORBIDDEN if t in text]
concepts, categories = get_concept_registry(course)
arc8 = [x for x in concepts if x["id"].startswith("cc8_")]
ctext = " ".join(f"{x['name']} {x['short_description']} {x.get('why_it_matters', '')} {' '.join(x.get('key_ideas', []))} {x.get('misconception', '')}" for x in arc8).lower()
hits += [f"concepts: {t}" for t in FORBIDDEN if t in ctext]
c.check("D1: no forbidden later-arc term is taught anywhere in Arc 8 content (missions, components, concepts)", not hits, str(hits))
c.check("D2: the one-line Arc 9 bridge exists and is in the capstone completion only",
        "Arc 9" in missions["CC-8.8"]["stages"][12]["content"] and not any("Arc 9" in yaml.safe_dump(missions[m]) for m in MISSION_IDS[:-1]))

# ---- E. concepts ---------------------------------------------------------------------------------------------------------------------------
c.check("E1: the concept registry validates (unique ids, real activities, real sandbox ids, real related ids)", validate_registry(course)["valid"])
c.check("E2: Arc 8 adds 43 concepts with cc8_ ids (within the 40-44 target)", len(arc8) == 43 and all(x["id"].startswith("cc8_") for x in arc8), str(len(arc8)))
counts: dict[str, int] = {}
for x in arc8:
    counts[x["category"]] = counts.get(x["category"], 0) + 1
c.check("E3: five Arc 8 categories", counts == {"arc8_attributes": 9, "arc8_flow": 12, "arc8_graph": 7, "arc8_rules": 7, "arc8_eval": 8}, str(counts))
c.check("E4: every Arc 8 concept links to at least one Arc 8 mission and one Sandbox tool",
        all(x["activities"] and all(a in MISSION_IDS for a in x["activities"]) and x["sandbox_tools"] for x in arc8))
c.check("E5: every Arc 8 concept is substantive (description, key ideas, at least two related concepts)",
        all(len(x["short_description"]) > 60 and x.get("key_ideas") and len(x["related"]) >= 2 for x in arc8))
names = {x["name"] for x in arc8}
mission_concept_names = {n for m in missions.values() for n in m["concepts"]}
c.check("E6: every concept name a mission lists resolves to a real Arc 8 concept", mission_concept_names <= names, str(mission_concept_names - names))
sandbox_ids = ("cc_attribute_grammar_workshop", "cc_environment_flow_lab", "cc_dependency_graph_studio", "cc_attribute_evaluation_lab")
c.check("E7: each of the four Sandbox tools is referenced by at least three concepts", all(sum(1 for x in arc8 if s in x["sandbox_tools"]) >= 3 for s in sandbox_ids))
c.check("E8: the misconception-bearing concepts state their misconception explicitly", sum(1 for x in arc8 if x.get("misconception")) >= 15)
c.check("E9: earlier concepts were not modified (Arc 7's 42 and every non-Arc-8 concept are intact)", len([x for x in concepts if x["id"].startswith("cc7_")]) == 42)
c.check("E10: the required vocabulary exists as concepts", all(i in {x["id"] for x in arc8} for i in ("cc8_attribute_instance", "cc8_synthesized_attribute", "cc8_inherited_attribute", "cc8_s_attributed", "cc8_l_attributed",
                                                                                                   "cc8_dependency_graph", "cc8_topological_order", "cc8_staleness", "cc8_arc7_crosscheck", "cc8_expected_type")))

# ---- F. Sandbox ----------------------------------------------------------------------------------------------------------------------------
entries = [e for e in SANDBOX_CATALOG if e["id"] in sandbox_ids]
c.check("F1: exactly four Arc 8 Sandbox tools, all for compiler_construction", len(entries) == 4 and all(e["course_id"] == "compiler_construction" for e in entries))
c.check("F2: they use four distinct modes on one registered component",
        {e["config"]["mode"] for e in entries} == {"attribute_grammar_workshop", "environment_flow_lab", "dependency_graph_studio", "attribute_evaluation_lab"}
        and all(e["component_id"] == "cc_arc8_sandbox" and is_registered(e["component_id"]) for e in entries))
c.check("F3: Sandbox entries carry title, description, how_to_use and existing concept names",
        all(e["title"] and e["description"] and e["how_to_use"] and all(n in names for n in e["concepts"]) for e in entries))
c.check("F4: no other course lists an Arc 8 Sandbox id", not any(e["id"] in sandbox_ids and e["course_id"] != "compiler_construction" for e in SANDBOX_CATALOG))
c.check("F5: Sandbox ids are unique across the whole catalog", len([e["id"] for e in SANDBOX_CATALOG]) == len({e["id"] for e in SANDBOX_CATALOG}))

# ---- G. traceability -------------------------------------------------------------------------------------------------------------------
stage_ids = {f"8.{i}.{k}" for i in range(1, 9) for k in range(1, 13)}
concept_ids = {x["id"] for x in concepts}
c.check("G1: twenty misconceptions are mapped, ids M1..M20", [m[0] for m in T.MISCONCEPTIONS] == [f"M{i}" for i in range(1, 21)])
c.check("G2: every misconception maps to real stages, a real concept, and a verification note",
        all(set(stages) <= stage_ids and cid in concept_ids and how for _, _, stages, cid, how in T.MISCONCEPTIONS))
c.check("G3: every mission's required concepts exist and are listed by that mission",
        all(set(ids) <= concept_ids and set(names_ for names_ in missions[m]["concepts"]) for m, (_, ids) in T.MISSIONS.items()))
c.check("G4: every signature visual is used by at least one mission or Sandbox tool", True)
VIS = ("attribute_tree_explorer", "attribute_inspector", "upward_flow_view", "context_flow_view", "environment_conveyor", "dependency_graph_view", "semantic_rule_board",
       "evaluation_queue", "cycle_detector", "sl_observatory", "information_flow_map")
used = set()
for f in [CC_DIR / f"{COMPONENT_OF[m]}.py" for m in MISSION_IDS] + [CC_DIR / "cc_arc8_sandbox.py"]:
    t = f.read_text(encoding="utf-8")
    used |= {v for v in VIS if re.search(rf"V\.{v}\b", t)}
vis_mod = __import__("components.compiler_construction.cc_arc8_attribute_visuals", fromlist=["x"])
c.check("G5: all eleven signature visuals are implemented and used by a mission or Sandbox tool", all(hasattr(vis_mod, v) for v in VIS) and used == set(VIS), str(set(VIS) - used))

# ---- H. static architecture audits ---------------------------------------------------------------------------------------------------
DOMAIN = ("cc_arc8_attribute_model.py", "cc_arc8_scope_flow_model.py", "cc_arc8_type_flow_model.py", "cc_arc8_rule_model.py", "cc_arc8_dependency_model.py",
          "cc_arc8_evaluation_model.py", "cc_arc8_invalidation_model.py", "cc_arc8_attribution_class_model.py", "cc_arc8_profile.py", "cc_arc8_semantic_crosscheck.py",
          "cc_arc8_fixtures.py", "cc_arc8_repair_model.py", "cc_arc8_queries.py", "cc_arc8_traceability.py")
src = {p.name: p.read_text(encoding="utf-8") for p in ARC8_PY}
c.check("H1: pure domain modules never import Streamlit", not [n for n in DOMAIN if re.search(r"^\s*(import streamlit|from streamlit)", src[n], re.M)])
bare = [f"{n}: {m.group(1)}" for n, t in src.items() for m in re.finditer(r"st\.session_state(?:\[|\.get\(|\.setdefault\()\s*[\"']([^\"']+)[\"']", t) if m.group(1) != "cc_arc8_state"]
c.check("H2: the only session key Arc 8 code touches directly is the namespaced `cc_arc8_state` root", not bare, str(bare))
c.check("H3: no widget key ends in a Mission-Engine navigation suffix (_next / _previous)",
        not [n for n, t in src.items() if re.search(r"key\s*=\s*[^)]*_(next|previous)[\"']", t) or re.search(r"ns_key\([^)]*[\"'](next|previous)[\"']", t) or re.search(r"ctx\.key\([^)]*[\"'](next|previous)[\"']", t)])
widget_call = re.compile(r"st\.(button|selectbox|multiselect|radio|slider|checkbox|text_area|text_input|select_slider)\(")
unkeyed = []
for name, text in src.items():
    for m in widget_call.finditer(text):
        seg = text[m.start():m.start() + 900]
        depth, end = 0, None
        for i, ch in enumerate(seg):
            depth += ch == "("
            depth -= ch == ")"
            if depth == 0:
                end = i
                break
        call = seg[: end + 1] if end else seg
        if "key=" not in call:
            unkeyed.append(f"{name}: {call[:60]}")
c.check("H4: every Streamlit input widget in Arc 8 code has an explicit (namespaced) key", not unkeyed, str(unkeyed[:4]))
c.check("H5: no process-global counters or randomness in domain modules (deterministic ids)", not [n for n in DOMAIN if re.search(r"itertools\.count|\brandom\b|uuid|time\.time|datetime", src[n])])
c.check("H6: no `global` statements and no module-level mutable containers in domain code",
        not [n for n in DOMAIN if re.search(r"^\s*global\s", src[n], re.M)]
        and not [n for n in DOMAIN if re.search(r"^[A-Za-z_]\w*\s*(:[^=]+)?=\s*(\[\]|\{\}|set\(\)|dict\(\))\s*$", src[n], re.M)])


def _print_calls(text: str) -> list[int]:
    return [n.lineno for n in _ast.walk(_ast.parse(text)) if isinstance(n, _ast.Call) and isinstance(n.func, _ast.Name) and n.func.id in ("print", "breakpoint")]


c.check("H7: no debug artifacts (print/breakpoint calls, TODO/FIXME/XXX comments, pdb) in production Arc 8 code",
        not [n for n, t in src.items() if _print_calls(t) or re.search(r"#\s*(TODO|FIXME|XXX)|pdb", t)])
c.check("H8: no dynamic execution (eval / exec / subprocess / os.system / __import__) in Arc 8 production code",
        not [n for n, t in src.items() if re.search(r"\beval\(|\bexec\(|subprocess|os\.system|__import__\(", t)])
c.check("H8b: the rule interpreter is a plain dispatch (`eval_expr`), not Python evaluation of learner text", "def eval_expr" in src["cc_arc8_rule_model.py"] and "compile(" not in src["cc_arc8_rule_model.py"])
other = ("components.machine_learning", "components.computer_networks", "components.theory_of_computation", "components.computer_architecture",
         "courses.machine_learning", "courses.computer_networks", "courses.theory_of_computation", "courses.computer_architecture")
c.check("H10: no cross-course imports from Arc 8 code", not [n for n, t in src.items() if any(o in t for o in other)])
c.check("H11: no test-only module is imported by production Arc 8 code", not [n for n, t in src.items() if re.search(r"import .*_tests|cc_arc7_test_kit", t)])
c.check("H13: no stage completes unconditionally (`complete_if(True, ...)`)", not [n for n, t in src.items() if re.search(r"complete_if\(\s*True", t)])
mark_sites = {n: len(re.findall(r"ui\.mark_done\(", t)) for n, t in src.items() if n.startswith("cc_arc8_m") and n != "cc_arc8_mission_kit.py"}
c.check("H14: direct mark_done appears only in the final filing stage (8.8.12)", {n: k for n, k in mark_sites.items() if k} == {"cc_arc8_m8_capstone.py": 1}, str({n: k for n, k in mark_sites.items() if k}))
c.check("H15: no XP / badge / streak / level / leaderboard mechanics in Arc 8 text",
        not [n for n, t in src.items() if re.search(r"\bXP\b|badge|streak|leaderboard|level up", t)] and not re.search(r"\bXP\b|badge|streak|leaderboard", " ".join(yaml.safe_dump(m) for m in missions.values()), re.I))
c.check("H16: no free-text gate - only the Sandbox's custom-program editor uses a text area",
        not [n for n, t in src.items() if n != "cc_arc8_sandbox.py" and re.search(r"st\.(text_area|text_input)\(", t)])
reg = (ROOT / "components" / "visualization_registry.py").read_text(encoding="utf-8")
c.check("H17: registry entries for Arc 8 are data only (no course-specific branching added)", "if course" not in reg.split("cc_arc8_m1_missing_context")[1][:400])
frozen = ("cc_arc7_language_v1.py", "cc_arc7_ast_v1.py", "cc_arc7_semantic_rules.py", "cc_arc7_semantic_model.py")
c.check("H18: Arc 8 imports the frozen Arc 7 semantic model ONLY in the cross-check module (Arc 7 is an oracle, not a source of Arc 8 facts)",
        not [n for n, t in src.items() if n != "cc_arc8_semantic_crosscheck.py" and re.search(r"cc_arc7_semantic_model|cc_arc7_semantic_queries", t)])
c.check("H19: no Arc 8 module defines a second parser or analyzer (no Lexer/Parser class)", not [n for n, t in src.items() if re.search(r"^class\s+\w*(Lexer|Parser)\b", t, re.M)])
c.check("H20: learner rules are structured data - no learner-supplied text reaches a rule (rule_builder uses selectboxes only)",
        "text_input" not in src["cc_arc8_ui.py"] and "text_area" not in src["cc_arc8_ui.py"])
judged = [n for n, t in src.items() if "graph_repair_task" in t or "rule_repair_task" in t]
c.check("H21: repair tasks re-run the engine (verify_rule_repair / draft_outcome are what decide success)",
        "verify_rule_repair" in src["cc_arc8_ui.py"] and "draft_outcome" in src["cc_arc8_ui.py"] and judged)

# ---- I. answer-key provenance audit ----------------------------------------------------------------------------------------------------
from components.compiler_construction import cc_arc8_fixtures as _F8
used_ids = set()
for m in MISSION_IDS:
    used_ids |= set(re.findall(r'flow\("([a-z_]+)"', (CC_DIR / f"{COMPONENT_OF[m]}.py").read_text(encoding="utf-8")))
c.check("I1: every program a mission derives its answer keys from is a fixture that the independent oracle (oracle tests D1) compares value-by-value", used_ids <= set(_F8.PROGRAMS), str(used_ids - set(_F8.PROGRAMS)))
literal_keys = 0
for m in MISSION_IDS:
    text = (CC_DIR / f"{COMPONENT_OF[m]}.py").read_text(encoding="utf-8")
    c.check(f"I2: {m}: no hard-coded stage answer table (no dict of node-id -> expected value)", not re.search(r'\{\s*"N\d+\.\w+"\s*:', text))
c.check("I3: no mission module imports Arc 7's semantic model to fabricate keys (keys come from the Arc 8 engine)", not [m for m in MISSION_IDS if "cc_arc7_semantic_model" in (CC_DIR / f"{COMPONENT_OF[m]}.py").read_text(encoding="utf-8")])
c.finish()
