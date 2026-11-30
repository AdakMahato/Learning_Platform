"""Arc 7 content tests: mission structure, YAML/component agreement,
concepts, Sandbox registration, traceability, forbidden later-arc content,
and STATIC architecture audits (state keys, key collisions, determinism,
duplicated semantic rules, imports, debug artifacts, completion loopholes).

Run via:
    python -m components.compiler_construction.cc_arc7_content_tests
"""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from components.compiler_construction import cc_arc7_traceability as T
from components.compiler_construction.cc_arc7_test_kit import Checker
from components.visualization_registry import SANDBOX_CATALOG, _COMPLETION_CHECKS, _REGISTRY, is_registered
from core.concept_registry import get_concept_registry, validate_registry
from core.course_loader import load_course

c = Checker("content")
ROOT = Path(__file__).resolve().parents[2]
MISSIONS_DIR = ROOT / "courses" / "compiler_construction" / "missions"
CC_DIR = ROOT / "components" / "compiler_construction"
MISSION_IDS = [f"CC-7.{i}" for i in range(1, 9)]
COMPONENT_OF = {
    "CC-7.1": "cc_arc7_m1_binding", "CC-7.2": "cc_arc7_m2_ledger", "CC-7.3": "cc_arc7_m3_scopes", "CC-7.4": "cc_arc7_m4_types",
    "CC-7.5": "cc_arc7_m5_errors", "CC-7.6": "cc_arc7_m6_references", "CC-7.7": "cc_arc7_m7_pass", "CC-7.8": "cc_arc7_m8_capstone",
}
missions = {m: yaml.safe_load((MISSIONS_DIR / f"{m}.yaml").read_text(encoding="utf-8")) for m in MISSION_IDS}
course = load_course("compiler_construction")

# ---- A. mission structure ------------------------------------------------
order = course.mission_order
start = order.index("CC-7.1")
c.check("A1: exactly eight Arc 7 missions, in order, right after Arc 6", order[start:start + 8] == MISSION_IDS and order[start - 1] == "CC-6.8" and order[start + 7] == "CC-7.8")
c.check("A2: every mission carries Arc 7 metadata (arc title, index i of 8, advanced)",
        all(m["arc"] == "Arc 7 — Finding Meaning in Code" and m["experience_index_in_arc"] == i and m["experience_count_in_arc"] == 8
            and m["difficulty"] == "advanced" and m["experience_number"] == mid.split("-")[1] for i, (mid, m) in enumerate(missions.items(), 1)))
c.check("A3: each mission has 13 stages = 12 interactive + 1 completion (104 in all; 96 interactive)",
        all(len(m["stages"]) == 13 for m in missions.values()) and sum(len(m["stages"]) for m in missions.values()) == 104)
c.check("A4: stages 1-12 are gated visualizations of ONE component; stage 13 is the completion screen",
        all(all(s["type"] == "visualization" and s["require_completion"] is True and s["component"] == COMPONENT_OF[mid] for s in m["stages"][:12])
            and m["stages"][12]["type"] == "completion" for mid, m in missions.items()))
c.check("A4b: every YAML metadata value is the right TYPE (objectives/concepts/titles are plain strings - a colon in an unquoted YAML item silently becomes a mapping)",
        all(isinstance(m["title"], str) and isinstance(m["short_description"], str) and all(isinstance(x, str) for x in m["objectives"] + m["concepts"])
            and all(isinstance(s.get("title"), str) for s in m["stages"]) for m in missions.values()))
c.check("A5: every mission lists objectives (3) and concepts (3)", all(len(m["objectives"]) == 3 and len(m["concepts"]) == 3 for m in missions.values()))
c.check("A6: no mission uses generic choice/text stages as an interactive gate", all(s["type"] in ("visualization", "completion") for m in missions.values() for s in m["stages"]))

# ---- B. YAML <-> component agreement --------------------------------------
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
c.check("B4: every Arc 7 component has a completion check registered (else the engine treats it as always complete)",
        all(COMPONENT_OF[m] in _COMPLETION_CHECKS for m in MISSION_IDS) and "cc_arc7_sandbox" in _COMPLETION_CHECKS)

# ---- C. topics ----------------------------------------------------------------
corpus = " ".join(
    f"{m['title']} {m['short_description']} {' '.join(m['objectives'])} {' '.join(m['concepts'])} " + " ".join(s.get("title", "") for s in m["stages"])
    for m in missions.values()).lower()
topics = ("binding", "symbol", "scope", "shadow", "duplicate", "visibility", "lookup", "type", "diagnostic", "cascad", "semantic pass", "repair", "cross-reference")
c.check("C1: every required semantic topic appears in the mission text", all(t in corpus for t in topics), str([t for t in topics if t not in corpus]))

# ---- D. forbidden later-arc content -----------------------------------------------
FORBIDDEN = ("attribute grammar", "synthesized attribute", "inherited attribute", "syntax-directed translation", "three address", "three-address",
             "static single assignment", " ssa ", "control flow graph", "dataflow", "liveness", "register allocation", "code generation", "garbage collect",
             "calling convention", "stack frame", "lalr", "slr(", "lr(1)", "lr(0)", "shift/reduce", "reduce/reduce", "parser generator", "yacc", "optimization pass")
scan_files = [*(MISSIONS_DIR / f"{m}.yaml" for m in MISSION_IDS), *(CC_DIR / f"{COMPONENT_OF[m]}.py" for m in MISSION_IDS),
              CC_DIR / "cc_arc7_sandbox.py", CC_DIR / "cc_arc7_semantic_visuals.py", CC_DIR / "cc_arc7_mission_kit.py", CC_DIR / "cc_arc7_ui.py"]
hits = []
for f in scan_files:
    text = " " + f.read_text(encoding="utf-8").lower() + " "
    for term in FORBIDDEN:
        if term in text:
            hits.append(f"{f.name}: {term}")
concepts, categories = get_concept_registry(course)
arc7 = [x for x in concepts if x["id"].startswith("cc7_")]
concept_text = " ".join(f"{x['name']} {x['short_description']} {x.get('why_it_matters', '')} {' '.join(x.get('key_ideas', []))} {x.get('misconception', '')}" for x in arc7).lower()
hits += [f"concepts: {t}" for t in FORBIDDEN if t in concept_text]
c.check("D1: no forbidden later-arc term is taught anywhere in Arc 7 content (missions, components, concepts)", not hits, str(hits))
c.check("D2: the one-line Arc 8 bridge exists and is in the capstone completion only",
        "Arc 8" in missions["CC-7.8"]["stages"][12]["content"] and not any("Arc 8" in yaml.safe_dump(missions[m]) for m in MISSION_IDS[:-1]))

# ---- E. concepts ---------------------------------------------------------------------
c.check("E1: the concept registry validates (unique ids, real activities, real sandbox ids, real related ids)", validate_registry(course)["valid"])
c.check("E2: Arc 7 adds 42 concepts", len(arc7) == 42, str(len(arc7)))
counts: dict[str, int] = {}
for x in arc7:
    counts[x["category"]] = counts.get(x["category"], 0) + 1
c.check("E3: five Arc 7 categories with 10 / 10 / 12 / 6 / 4 concepts",
        counts == {"arc7_names": 10, "arc7_scopes": 10, "arc7_types": 12, "arc7_diagnostics": 6, "arc7_analysis": 4}, str(counts))
c.check("E4: every Arc 7 concept links to at least one Arc 7 mission and one Sandbox tool",
        all(x["activities"] and all(a in MISSION_IDS for a in x["activities"]) and x["sandbox_tools"] for x in arc7))
c.check("E5: every Arc 7 concept is substantive (description, key ideas, at least one related concept)",
        all(len(x["short_description"]) > 60 and x.get("key_ideas") and x["related"] for x in arc7))
mission_concept_names = {n for m in missions.values() for n in m["concepts"]}
c.check("E6: every concept name a mission lists resolves to a real Arc 7 concept", mission_concept_names <= {x["name"] for x in arc7}, str(mission_concept_names - {x["name"] for x in arc7}))
sandbox_ids = ("cc_symbol_table_workshop", "cc_scope_explorer", "cc_type_rule_lab", "cc_semantic_analyzer_lab")
c.check("E7: each of the four Sandbox tools is referenced by at least three concepts",
        all(sum(1 for x in arc7 if s in x["sandbox_tools"]) >= 3 for s in sandbox_ids))
c.check("E8: the misconception-bearing concepts state their misconception explicitly", sum(1 for x in arc7 if x.get("misconception")) >= 20)

# ---- F. Sandbox ------------------------------------------------------------------------
entries = [e for e in SANDBOX_CATALOG if e["id"] in sandbox_ids]
c.check("F1: exactly four Arc 7 Sandbox tools, all for compiler_construction", len(entries) == 4 and all(e["course_id"] == "compiler_construction" for e in entries))
modes = {e["config"]["mode"] for e in entries}
c.check("F2: they use the four distinct Sandbox modes on one registered component",
        modes == {"symbol_table_workshop", "scope_explorer", "type_rule_lab", "semantic_analyzer_lab"} and all(e["component_id"] == "cc_arc7_sandbox" and is_registered(e["component_id"]) for e in entries))
c.check("F3: Sandbox entries carry title, description, how_to_use and existing concept names",
        all(e["title"] and e["description"] and e["how_to_use"] and all(n in {x["name"] for x in arc7} for n in e["concepts"]) for e in entries))
c.check("F4: no other course lists an Arc 7 Sandbox id", not any(e["id"] in sandbox_ids and e["course_id"] != "compiler_construction" for e in SANDBOX_CATALOG))

# ---- G. traceability -------------------------------------------------------------------
stage_modes = {(mid, s["config"]["mode"]) for mid, m in missions.items() for s in m["stages"][:12]}
concept_ids = {x["id"] for x in concepts}
c.check("G1: all 14 required misconceptions are mapped", [m[0] for m in T.MISCONCEPTIONS] == list(range(1, 15)))
c.check("G2: every misconception maps to real stages and to a prediction/repair/diagnostic/transfer stage",
        all(entries_ and all(kind in (T.KIND_PREDICTION, T.KIND_BREAK_REPAIR, T.KIND_DIAGNOSTIC, T.KIND_TRANSFER) and (mid, mode) in stage_modes
                             for kind, mid, mode in entries_) for _, _, entries_ in T.MISCONCEPTIONS))
c.check("G3: every syllabus requirement maps to real stages, real concepts and a real visual",
        all(all(ref in stage_modes for ref in refs) and all(f"cc7_{slug}" in concept_ids for slug in slugs) and visual in T.VISUALS for _, refs, slugs, visual in T.REQUIREMENTS))
c.check("G4: all eleven signature visuals are named and implemented",
        len(T.VISUALS) == 11 and all(hasattr(__import__("components.compiler_construction.cc_arc7_semantic_visuals", fromlist=["x"]), v) for v in T.VISUALS))
visual_text = (CC_DIR / "cc_arc7_semantic_visuals.py").read_text(encoding="utf-8")
used_visuals = {v for v in T.VISUALS if any(re.search(rf"V\.{v}\(", (CC_DIR / f"{COMPONENT_OF[m]}.py").read_text(encoding="utf-8")) for m in MISSION_IDS)}
sandbox_text = (CC_DIR / "cc_arc7_sandbox.py").read_text(encoding="utf-8")
used_visuals |= {v for v in T.VISUALS if re.search(rf"V\.{v}\(", sandbox_text)}
c.check("G5: every signature visual is used by at least one mission or Sandbox tool", used_visuals == set(T.VISUALS), str(set(T.VISUALS) - used_visuals))

# ---- H. static architecture audits ----------------------------------------------------------
ARC7_PY = sorted(p for p in CC_DIR.glob("cc_arc7_*.py") if not p.name.endswith("_tests.py") and p.name != "cc_arc7_test_kit.py")
DOMAIN = ("cc_arc7_ast_v1.py", "cc_arc7_language_v1.py", "cc_arc7_semantic_rules.py", "cc_arc7_semantic_model.py", "cc_arc7_semantic_queries.py",
          "cc_arc7_repair.py", "cc_arc7_fixtures.py", "cc_arc7_traceability.py")
src = {p.name: p.read_text(encoding="utf-8") for p in ARC7_PY}
c.check("H1: pure domain modules never import Streamlit", not [n for n in DOMAIN if re.search(r"^\s*(import streamlit|from streamlit)", src[n], re.M)])
bare = []
for name, text in src.items():
    for m in re.finditer(r"st\.session_state(?:\[|\.get\(|\.setdefault\()\s*[\"']([^\"']+)[\"']", text):
        key = m.group(1)
        if key != "cc_arc7_state":
            bare.append(f"{name}: {key}")
c.check("H2: the only session key Arc 7 code touches directly is the namespaced `cc_arc7_state` root", not bare, str(bare))
c.check("H3: no widget key ends in a Mission-Engine navigation suffix (_next / _previous)",
        not [n for n, t in src.items() if re.search(r"key\s*=\s*[^)]*_(next|previous)[\"']", t) or re.search(r"ns_key\([^)]*[\"'](next|previous)[\"']", t) or re.search(r"ctx\.key\([^)]*[\"'](next|previous)[\"']", t)])
widget_call = re.compile(r"st\.(button|selectbox|multiselect|radio|slider|checkbox|text_area|text_input|select_slider)\(")
unkeyed = []
for name, text in src.items():
    for m in widget_call.finditer(text):
        seg = text[m.start():m.start() + 700]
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
c.check("H4: every Streamlit input widget in Arc 7 code has an explicit (namespaced) key", not unkeyed, str(unkeyed[:4]))
c.check("H5: no process-global counters or randomness in domain modules (deterministic ids)",
        not [n for n in DOMAIN if re.search(r"itertools\.count|\brandom\b|uuid|time\.time|datetime", src[n])])
c.check("H6: no `global` statements and no module-level mutable containers in domain code",
        not [n for n in DOMAIN if re.search(r"^\s*global\s", src[n], re.M)]
        and not [n for n in DOMAIN if re.search(r"^[A-Za-z_]\w*\s*(:[^=]+)?=\s*(\[\]|\{\}|set\(\)|dict\(\))\s*$", src[n], re.M)])
import ast as _ast


def _print_calls(text: str) -> list[int]:
    return [n.lineno for n in _ast.walk(_ast.parse(text)) if isinstance(n, _ast.Call) and isinstance(n.func, _ast.Name) and n.func.id in ("print", "breakpoint")]


c.check("H7: no debug artifacts (print/breakpoint calls, TODO/FIXME/XXX comments, pdb) in production Arc 7 code",
        not [n for n, t in src.items() if _print_calls(t) or re.search(r"#\s*(TODO|FIXME|XXX)|pdb", t)])
c.check("H8: no dangerous dynamic execution (eval / exec / subprocess / os.system) in Arc 7 code",
        not [n for n, t in src.items() if re.search(r"\beval\(|\bexec\(|subprocess|os\.system|__import__\(", t)])
c.check("H9: no operator-specific rule branching outside the single rule table",
        not [n for n, t in src.items() if n not in ("cc_arc7_semantic_rules.py", "cc_arc7_ast_v1.py", "cc_arc7_language_v1.py") and re.search(r"operator\s*==\s*[\"'][^\"']+[\"']|\bop\s*==\s*[\"']", t)])
other = ("components.machine_learning", "components.computer_networks", "components.theory_of_computation", "components.computer_architecture",
         "courses.machine_learning", "courses.computer_networks", "courses.theory_of_computation", "courses.computer_architecture")
c.check("H10: no cross-course imports from Arc 7 code", not [n for n, t in src.items() if any(o in t for o in other)])
c.check("H11: no test-only module is imported by production Arc 7 code", not [n for n, t in src.items() if re.search(r"import .*_tests|cc_arc7_test_kit", t)])
unconditional = [n for n, t in src.items() if re.search(r"complete_if\(\s*True", t)]
c.check("H13: no stage completes unconditionally (`complete_if(True, ...)`)", not unconditional)
mark_sites = {n: len(re.findall(r"ui\.mark_done\(", t)) for n, t in src.items() if n.startswith("cc_arc7_m") and n != "cc_arc7_mission_kit.py"}
c.check("H14: direct mark_done appears only in the shared `complete_if` and the 3 filing/persist stages (5.12, 7.12, 8.12)",
        {n: k for n, k in mark_sites.items() if k} == {"cc_arc7_m5_errors.py": 2, "cc_arc7_m7_pass.py": 1, "cc_arc7_m8_capstone.py": 1}, str({n: k for n, k in mark_sites.items() if k}))
c.check("H15: no XP / badge / streak / level / leaderboard mechanics in Arc 7 text",
        not [n for n, t in src.items() if re.search(r"\bXP\b|badge|streak|leaderboard|level up", t)]
        and not re.search(r"\bXP\b|badge|streak|leaderboard", " ".join(yaml.safe_dump(m) for m in missions.values()), re.I))
c.check("H16: no free-text gate - Arc 7 stages use no text_area/text_input as a completion mechanism except the Sandbox's custom-program editor",
        not [n for n, t in src.items() if n != "cc_arc7_sandbox.py" and re.search(r"st\.(text_area|text_input)\(", t)])
c.check("H17: no course-specific branching in generic modules was introduced (registry entries are data only)",
        "if course" not in (ROOT / "components" / "visualization_registry.py").read_text(encoding="utf-8").split("cc_arc7_m1_binding")[1][:400])
c.finish()
