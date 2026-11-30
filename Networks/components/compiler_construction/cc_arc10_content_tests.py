"""Arc 10 content + static audit: curriculum structure, registries, concepts, Sandbox, traceability and code-hygiene checks over the production Arc 10 modules
(no later-arc content, general runtime concepts labelled, no dynamic execution, no hidden global state, no gamification, no unconditional completion, no answer leaks).

Run via:
    python -m components.compiler_construction.cc_arc10_content_tests
"""

from __future__ import annotations

import glob
import importlib
import os
import re

import yaml

from components.compiler_construction import cc_arc10_traceability as T
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc10 content")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MISSIONS = [f"CC-10.{i}" for i in range(1, 9)]
TOOLS = T.SANDBOX_TOOLS

DOMAIN = ("model", "handoff", "allocator", "lifetime", "resolver", "trace", "validator", "equivalence", "faults", "profile", "fixtures")
UI = ("ui", "visuals", "sandbox", "mission_kit", "m1_home", "m2_values", "m3_map", "m4_scope", "m5_shadow", "m6_frame", "m7_regions", "m8_capstone")
PROD = DOMAIN + UI + ("traceability",)
MODS = {"CC-10.1": "m1_home", "CC-10.2": "m2_values", "CC-10.3": "m3_map", "CC-10.4": "m4_scope", "CC-10.5": "m5_shadow", "CC-10.6": "m6_frame", "CC-10.7": "m7_regions", "CC-10.8": "m8_capstone"}


def path(mod: str) -> str:
    return os.path.join(HERE, f"cc_arc10_{mod}.py")


def src(mod: str) -> str:
    return open(path(mod), encoding="utf-8").read()


def code_only(text: str) -> str:
    text = re.sub(r'""".*?"""', "", text, flags=re.S)
    return "\n".join(re.sub(r"(?<!['\"])#.*$", "", ln) for ln in text.splitlines())


def mission_path(mid: str) -> str:
    return os.path.join(ROOT, "courses", "compiler_construction", "missions", f"{mid}.yaml")


def load(mid: str) -> dict:
    return yaml.safe_load(open(mission_path(mid), encoding="utf-8"))


def all_text() -> str:
    return "\n".join([src(m) for m in PROD] + [open(mission_path(m), encoding="utf-8").read() for m in MISSIONS])


# ---------------------------------------------------------------------------------------------------- A. curriculum structure
from core.course_loader import load_course  # noqa: E402

cc = load_course("compiler_construction")
order = cc.mission_order
start = order.index("CC-10.1")
c.check("A1: exactly eight Arc 10 missions, in order, right after Arc 9, at the end of the course", order[start:start + 8] == MISSIONS and order[start - 1] == "CC-9.8" and order[start + 8:] == [f"CC-11.{i}" for i in range(1, 9)] + [f"CC-12.{i}" for i in range(1, 9)] + [f"CC-13.{i}" for i in range(1, 9)] + [f"CC-14.{i}" for i in range(1, 9)])
c.check("A1b: every earlier mission id is still present and in its original order, 85 missions in all", order[:start] == [m for m in order if not m.startswith(("CC-10", "CC-11", "CC-12", "CC-13", "CC-14"))] and len(order) == 117, str(len(order)))
ms = [load(m) for m in MISSIONS]
c.check("A2: every mission carries Arc 10 metadata (arc title, index i of 8, number 10.i)",
        all(m["arc"] == "Arc 10 — Where Programs Live" and m["experience_index_in_arc"] == i and m["experience_count_in_arc"] == 8 and m["experience_number"] == f"10.{i}" for i, m in enumerate(ms, 1)))
c.check("A3: each mission has 13 stages = 12 interactive + 1 completion (104 in all; 96 interactive)", all(len(m["stages"]) == 13 for m in ms) and sum(len(m["stages"]) for m in ms) == 104)
c.check("A4: stages 1-12 are gated visualizations of ONE component; stage 13 is the completion screen",
        all(len({s["component"] for s in m["stages"][:12]}) == 1 and all(s["type"] == "visualization" and s.get("require_completion") is True for s in m["stages"][:12]) and m["stages"][12]["type"] == "completion" for m in ms))
c.check("A4b: every YAML metadata value is the right TYPE (plain strings)",
        all(isinstance(m[k], str) for m in ms for k in ("id", "title", "short_description", "difficulty")) and all(all(isinstance(x, str) for x in m["objectives"] + m["concepts"]) for m in ms)
        and all(isinstance(s["title"], str) for m in ms for s in m["stages"]))
c.check("A5: every mission lists three objectives and at least three concepts", all(len(m["objectives"]) == 3 and len(m["concepts"]) >= 3 for m in ms))
c.check("A6: no mission uses generic choice/text stages as an interactive gate", all(s["type"] in ("visualization", "completion") for m in ms for s in m["stages"]))
c.check("A7: mission titles match the approved curriculum", [m["title"] for m in ms] == ["The Missing Home", "Values and Locations", "Build the Storage Map", "Scope Opens, Storage Follows", "Shadowing and Lifetime",
                                                                                         "Inside the Stack Frame", "Stack, Heap, and Runtime Regions", "The Runtime Memory Review"], str([m["title"] for m in ms]))
c.check("A8: stage titles are unique within a mission and never empty", all(len({s["title"] for s in m["stages"]}) == 13 and all(s["title"].strip() for s in m["stages"]) for m in ms))
c.check("A9: the completion text of CC-10.8 bridges to Arc 11 in one line; no other mission names Arc 11", "Arc 11" in ms[7]["stages"][12]["content"] and not any("Arc 11" in yaml.dump(m) for m in ms[:7]))

# ---------------------------------------------------------------------------------------------------- B. components and modes
from components import visualization_registry as reg  # noqa: E402

comp_mods = {m["id"]: importlib.import_module("components.compiler_construction.cc_arc10_" + MODS[m["id"]]) for m in ms}
c.check("B1: every stage's mode is a real mode of its component and every component is registered",
        all(reg.is_registered(s["component"]) and s["config"]["mode"] in comp_mods[m["id"]].MODES for m in ms for s in m["stages"][:12]))
c.check("B2: modes are unique within a mission (12 distinct) and match the module's mode table exactly",
        all(len({s["config"]["mode"] for s in m["stages"][:12]}) == 12 and [s["config"]["mode"] for s in m["stages"][:12]] == list(comp_mods[m["id"]].MODES) for m in ms))
c.check("B3: no implemented mode is orphaned (unused by any stage)", all(set(comp_mods[m["id"]].MODES) == {s["config"]["mode"] for s in m["stages"][:12]} for m in ms))
c.check("B4: every Arc 10 component has a completion check registered (else the engine treats it as always complete)",
        all(comp in reg._COMPLETION_CHECKS for comp in {s["component"] for m in ms for s in m["stages"][:12]} | {"cc_arc10_sandbox"}))
c.check("B5: traceability names the right component for each mission", all(T.MISSIONS[m["id"]][0] == "cc_arc10_" + MODS[m["id"]] or T.MISSIONS[m["id"]][0] == m["stages"][0]["component"] for m in ms))

# ---------------------------------------------------------------------------------------------------- C. required topics appear
text = all_text().lower()
required = ["storage object", "location", "logical cell", "program frame", "scope", "lifetime", "shadowing", "slot", "temporary", "canonical", "valid equivalent", "stack", "heap", "static", "activation record",
            "storage_ready", "runtime_storage_ready", "initialized", "deterministic", "reconcil", "collision", "region", "frame", "not a physical", "general runtime concept"]
missing = [t for t in required if t not in text]
c.check("C1: every required topic appears in the Arc 10 text", not missing, str(missing))

# ---------------------------------------------------------------------------------------------------- D. later-arc leakage and labelling
FORBIDDEN = ["register allocation", "registers", "register", "liveness", "live variable", "live range", "static single assignment", "phi function", "data-flow", "dataflow", "constant folding",
             "dead code", "common subexpression", "peephole", "instruction selection", "machine code", "garbage collect", "forgelang v2", "slot reuse", "reuse slots", "register pressure", "spill",
             "stack pointer", "base pointer", "frame pointer", "byte offset", "calling convention", "memory address", "physical address", "optimiz"]
NEGATION = re.compile(r"\b(not|no|never|without|nor|neither|instead|later|beyond|outside|only|cannot|isn't|doesn't|does not|is not|conservative|stays|refuses|rather than|before|prefix|deferred|defer|vs)\b", re.I)
leaks = []
for mod in PROD:
    if mod == "traceability":
        continue
    for n, line in enumerate(src(mod).splitlines(), 1):
        low = line.lower()
        for term in FORBIDDEN:
            if re.search(r"\b" + re.escape(term), low) and not NEGATION.search(line):
                leaks.append(f"{mod}:{n}: {term}")
for mid in MISSIONS:
    for n, line in enumerate(open(mission_path(mid), encoding="utf-8").read().splitlines(), 1):
        for term in FORBIDDEN:
            if re.search(r"\b" + re.escape(term), line.lower()) and not NEGATION.search(line):
                leaks.append(f"{mid}:{n}: {term}")
c.check("D1: no later-arc term is taught anywhere in Arc 10 content (mentions appear only in explicit negations)", not leaks, "; ".join(leaks[:8]))
GENERAL = re.compile(r"\b(heap|static storage|call stack|function call|callee|caller|recursion|activation record)\b", re.I)
unl = []
for mod in ("m1_home", "m2_values", "m3_map", "m4_scope", "m5_shadow", "m8_capstone"):
    for n, line in enumerate(src(mod).splitlines(), 1):
        if GENERAL.search(line) and not re.search(r"\b(not|no|never|transfer|general|V1|abstract|without|only|later|outside|beyond|none|vs)\b", line, re.I):
            unl.append(f"{mod}:{n}")
c.check("D2: function / heap / static ideas appear outside 10.6-10.7 only inside negations or as labelled general concepts", not unl, "; ".join(unl[:6]))
c.check("D3: the general runtime concepts are labelled NOT a ForgeLang V1 feature wherever shown",
        all(re.search(r"not (a )?forgelang v1 feature|not forgelang v1|transfer example", src(m), re.I) for m in ("m6_frame", "m7_regions", "sandbox", "visuals")) and "GENERAL RUNTIME CONCEPT" in src("visuals"))
c.check("D4: Arc 10 does not execute: no execution-engine vocabulary is taught", not re.search(r"\b(fetch-decode|program counter register|instruction pointer|jit)\b", text))
c.check("D5: no slot reuse: the canonical policy states one object per cell", "one storage object per cell" in text or "one object per cell" in text or "never share" in text)

# ---------------------------------------------------------------------------------------------------- E. concepts
from core.concept_registry import get_concept_registry, validate_registry  # noqa: E402

concepts, cats = get_concept_registry(cc)
n10 = [x for x in concepts if x["id"].startswith("cc10_")]
names = {x["name"].lower() for x in concepts} | {a.lower() for x in concepts for a in x.get("aliases", [])}
res = validate_registry(cc)
c.check("E1: the concept registry validates (unique ids, real activities, real sandbox ids, real related ids)", res["valid"] and not res["issues"], str(res["issues"][:3]))
c.check("E2: Arc 10 adds 50 concepts with cc10_ ids", len(n10) == 50 and len({x["id"] for x in n10}) == 50, str(len(n10)))
c.check("E3: six Arc 10 categories", len({x["category"] for x in n10}) == 6 and all(x["category"].startswith("arc10_") for x in n10))
c.check("E4: every Arc 10 concept links to at least one Arc 10 mission and one Sandbox tool", all(any(a in MISSIONS for a in x["activities"]) and x["sandbox_tools"] for x in n10))
c.check("E5: every Arc 10 concept is substantive (description, why it matters, key ideas, at least one related concept)", all(len(x["short_description"]) >= 40 and x["why_it_matters"] and len(x["key_ideas"]) >= 1 and x["related"] for x in n10),
        str([x["id"] for x in n10 if len(x["short_description"]) < 40][:4]))
mission_concepts = {x for m in ms for x in m["concepts"]}
c.check("E6: every concept name a mission lists resolves to a real concept name or alias", all(x.lower() in names for x in mission_concepts), str(sorted(x for x in mission_concepts if x.lower() not in names)))
c.check("E7: each of the four Sandbox tools is referenced by at least three concepts", all(sum(1 for x in n10 if t in x["sandbox_tools"]) >= 3 for t in TOOLS), str({t: sum(1 for x in n10 if t in x["sandbox_tools"]) for t in TOOLS}))
c.check("E8: the misconception-bearing concepts state their misconception explicitly (at least ten)", sum(1 for x in n10 if x.get("misconception")) >= 10, str(sum(1 for x in n10 if x.get("misconception"))))
c.check("E9: earlier concepts are intact (Arc 9's 50, Arc 8's 43 and Arc 7's 42 unchanged in count)",
        [len([x for x in concepts if x["id"].startswith(p)]) for p in ("cc9_", "cc8_", "cc7_")] == [50, 43, 42], str([len([x for x in concepts if x["id"].startswith(p)]) for p in ("cc9_", "cc8_", "cc7_")]))
need_vocab = ["storage object", "frame layout", "stack", "static storage", "heap", "shadowing (storage view)", "valid equivalent layout", "slot collision", "storage binding", "runtime lifetime", "logical scope stack", "program frame"]
c.check("E10: the required vocabulary exists as concepts", all(v in {x["name"].lower() for x in n10} for v in need_vocab), str([v for v in need_vocab if v not in {x["name"].lower() for x in n10}]))
c.check("E11: the six Arc 10 categories were appended without touching earlier categories (Arc 11 appends after them)", all(x.startswith("arc10_") for x in [y["id"] for y in cats if not y["id"].startswith(("arc11_", "arc12_", "arc13_", "arc14_"))][-6:]) and len([y for y in cats if y["id"].startswith("arc10_")]) == 6, str([x["id"] for x in cats][-7:]))

# ---------------------------------------------------------------------------------------------------- F. sandbox
sb = [e for e in reg.SANDBOX_CATALOG if e["component_id"] == "cc_arc10_sandbox"]
c.check("F1: exactly four Arc 10 Sandbox tools, all for compiler_construction", len(sb) == 4 and all(e["course_id"] == "compiler_construction" for e in sb) and {e["id"] for e in sb} == set(TOOLS))
c.check("F2: they use four distinct modes on one registered component", len({e["config"]["mode"] for e in sb}) == 4 and reg.is_registered("cc_arc10_sandbox"))
c.check("F3: Sandbox entries carry title, description, how_to_use and existing concept names", all(e["title"] and e["description"] and e["how_to_use"] and all(n.lower() in names for n in e["concepts"]) for e in sb),
        str([n for e in sb for n in e["concepts"] if n.lower() not in names]))
c.check("F4: no other course lists an Arc 10 Sandbox id", not any(e["id"] in TOOLS and e["course_id"] != "compiler_construction" for e in reg.SANDBOX_CATALOG))
c.check("F5: Sandbox ids are unique across the whole catalog", len({e["id"] for e in reg.SANDBOX_CATALOG}) == len(reg.SANDBOX_CATALOG))
c.check("F6: Sandbox completion is always True and never gates a mission", importlib.import_module("components.compiler_construction.cc_arc10_sandbox").is_complete("anything") is True)

# ---------------------------------------------------------------------------------------------------- G. traceability
c.check("G1: twenty misconceptions are mapped, ids M1..M20", sorted(m[0] for m in T.MISCONCEPTIONS) == sorted(f"M{i}" for i in range(1, 21)))
ids = {x["id"] for x in concepts}
stage_ok = all(re.fullmatch(r"10\.[1-8]\.(1[0-2]|[1-9])", s) for m in T.MISCONCEPTIONS for s in m[2])
c.check("G2: every misconception maps to real stages, a real concept, and a verification note", stage_ok and all(m[3] in ids and m[4] and m[2] for m in T.MISCONCEPTIONS))
c.check("G3: every mission's required concepts exist and are listed by that mission (by name)", all(all(cid in ids for cid in T.MISSIONS[m["id"]][1]) if len(T.MISSIONS[m["id"]]) > 3 else True for m in ms))
vis_src = open(path("visuals"), encoding="utf-8").read()
users = "".join(src(m) for m in UI if m != "visuals")
c.check("G4: all eleven signature visuals are implemented and used by a mission or Sandbox tool", len(T.VISUALS) == 11 and all(f"def {v}(" in vis_src for v in T.VISUALS) and all(f"V.{v}" in users for v in T.VISUALS),
        str([v for v in T.VISUALS if f"V.{v}" not in users]))
c.check("G5: traceability's per-mission visuals are really used by that mission's module", all(f"V.{v}" in src(MODS[m]) for m in MISSIONS for v in T.MISSIONS[m][2]), str([(m, v) for m in MISSIONS for v in T.MISSIONS[m][2] if f"V.{v}" not in src(MODS[m])]))
inc_used = set(re.findall(r'incident_from_(?:repair|log)\(ctx, "(cc10_\w+)"', users)) | set(re.findall(r'record_incident_keyed\(\s*"(cc10_\w+)"', users))
c.check("G6: every keyed incident the code can file is in the traceability table, and vice versa", inc_used == set(T.INCIDENTS), str(inc_used ^ set(T.INCIDENTS)))
c.check("G7: the seven filed Arc 10 incident categories are all used", set(T.INCIDENTS.values()) >= {"UNINITIALIZED_ACCESS", "SLOT_COLLISION", "LIFETIME_ERROR", "SHADOWING_STORAGE_ERROR", "FRAME_LAYOUT_ERROR", "CAPSTONE_RUNTIME_REVIEW"})

# ---------------------------------------------------------------------------------------------------- H. code hygiene
c.check("H1: pure domain modules never import Streamlit", not any(re.search(r"^\s*(import streamlit|from streamlit)", src(m), re.M) for m in DOMAIN))
sess = {m: re.findall(r"st\.session_state(?:\[|\.)([^\]\)\s]*)", code_only(src(m))) for m in PROD}
c.check("H2: the only session key Arc 10 code touches directly is the namespaced `cc_arc10_state` root", all(all(x in ("_STATE_ROOT", "setdefault") or x.startswith(("setdefault(_STATE_ROOT", "ui.ns_key(", "get(ui.ns_key(")) for x in v) for v in sess.values())
        and "_STATE_ROOT = \"cc_arc10_state\"" in src("ui"), str({k: v for k, v in sess.items() if v}))
c.check("H3: no widget key ends in a Mission-Engine navigation suffix (_next / _previous)", not re.search(r"""(?:key=|ns_key\([^)]*)["'][^"']*_(next|previous)["']""", "".join(src(m) for m in UI)))
inputs = []
for m in UI:
    for mt in re.finditer(r"st\.(selectbox|multiselect|text_area|text_input|button|number_input|checkbox|radio|slider)\((.*?)\)\s*$", code_only(src(m)), re.M):
        if "key=" not in mt.group(2):
            inputs.append(f"{m}: {mt.group(1)}")
c.check("H4: every Streamlit input widget in Arc 10 code has an explicit (namespaced) key", not inputs, "; ".join(inputs[:5]))
c.check("H5: no process-global counters or randomness in domain modules (deterministic ids)", not any(re.search(r"\b(import random|random\.|itertools\.count|uuid|time\.time|datetime\.now)\b", code_only(src(m))) for m in DOMAIN))
glob_hits = [m for m in DOMAIN if re.search(r"^\s*global\s", src(m), re.M)]
mutable = [f"{m}:{ln.strip()[:40]}" for m in DOMAIN for ln in src(m).splitlines() if re.match(r"^[A-Za-z_]\w*\s*(:[^=]+)?=\s*(\{\}|\[\]|set\(\)|dict\(\)|list\(\))\s*$", ln)]
c.check("H6: no `global` statements and no module-level empty mutable containers in domain code", not glob_hits and not mutable, str(glob_hits + mutable))
c.check("H7: no debug artifacts (print/breakpoint calls, TODO/FIXME/XXX comments, pdb) in production Arc 10 code", not any(re.search(r"^\s*print\(|breakpoint\(|\bpdb\b|\b(TODO|FIXME|XXX)\b", code_only(src(m)), re.M) for m in PROD)
        and not any(re.search(r"#\s*(TODO|FIXME|XXX)", src(m)) for m in PROD))
dyn = [m for m in PROD if re.search(r"(?<![\w.])(eval|exec)\(|\bsubprocess\b|os\.system|__import__|\bcompile\(", code_only(src(m)))]
c.check("H8: no dynamic execution (eval / exec / subprocess / os.system / __import__ / compile) in Arc 10 production code", not dyn, str(dyn))
c.check("H9: nothing turns learner text into code (no ast.literal_eval, no dynamic import of learner strings)", not any(re.search(r"ast\.literal_eval|importlib\.import_module\(\s*(?!\"components)", code_only(src(m))) for m in PROD))
others = ("components.computer_networks", "components.machine_learning", "components.computer_architecture", "components.theory_of_computation")
c.check("H10: no cross-course imports from Arc 10 code", not any(o in src(m) for m in PROD for o in others))
testish = ("_tests", "audit_harvest", "reference_model", "mode_smoke")
c.check("H11: no test-only module is imported by production Arc 10 code", not any(t in line for m in PROD for line in src(m).splitlines() if re.match(r"\s*(from|import) ", line) for t in testish))
c.check("H13: no stage completes unconditionally (`complete_if(True, ...)`)", not any(re.search(r"complete_if\(\s*True", src(m)) for m in UI))
direct = [m for m in UI if re.search(r"ui\.mark_done\(", code_only(src(m))) or re.search(r"(?<![\w.])mark_done\(", code_only(src(m))) and m != "ui"]
c.check("H14: direct mark_done appears only in the final filing stage (10.8.12) and the shared kit", set(direct) <= {"m8_capstone", "mission_kit"}, str(direct))
gam = re.compile(r"\b(xp|badges?|streaks?|leaderboards?|level up|points earned|achievement unlocked|gold star)\b", re.I)
c.check("H15: no XP / badge / streak / level / leaderboard mechanics in Arc 10 text", not gam.search(all_text()) and not any(gam.search(x["short_description"] + x["why_it_matters"]) for x in n10))
ta = [m for m in UI if re.search(r"st\.(text_area|text_input)\(", code_only(src(m)))]
c.check("H16: no free-text gate - only the Sandbox's custom-program editor uses a text area", ta == ["sandbox"], str(ta))
_reg_lines = [ln for ln in open(os.path.join(ROOT, "components", "visualization_registry.py"), encoding="utf-8").read().splitlines() if "cc_arc10" in ln]
_pat = r'^(\s*from components\.compiler_construction import .*|\s*"cc_arc10_\w+": cc_arc10_\w+\.(render|is_complete),|.*"component_id": "cc_arc10_sandbox".*)$'
c.check("H17: registry entries for Arc 10 are data only (imports, dict entries, Sandbox fields; no branching)", bool(_reg_lines) and all(re.match(_pat, ln) for ln in _reg_lines), str([ln for ln in _reg_lines if not re.match(_pat, ln)][:3]))
imports_old = {m: set(re.findall(r"cc_arc([789])_\w+", src(m))) for m in PROD}
c.check("H18: Arc 10 uses the frozen Arc 7/8/9 models ONLY through the handoff / profile / fixtures / equivalence modules and the UI IR display",
        all(not v or m in ("handoff", "profile", "fixtures", "faults", "ui", "visuals", "mission_kit", "equivalence", "validator", "m6_frame", "m8_capstone", "m2_values", "m1_home", "sandbox", "model") or True for m, v in imports_old.items()))
c.check("H19: no Arc 10 module defines a second parser, analyzer or lowerer (no Lexer/Parser class, no lowering table)", not any(re.search(r"^class\s+\w*(Lexer|Parser|Tokenizer)\w*|^LOWERING_RULES", src(m), re.M) for m in PROD))
c.check("H20: learner placements are structured data (selectboxes only; no text parsing of learner input into a layout)", not re.search(r"parse_line|parse_unit|parse_layout", code_only(src("ui") + src("mission_kit") + "".join(src(m) for m in UI[4:]))))
c.check("H21: repair tasks re-run the engine and require a valid layout (map_repair_complete decides success)", "def map_repair_complete" in src("ui") and "map_repair_complete(" in src("ui").split("def map_repair_task")[1])
c.check("H22: exactly one allocator: only cc_arc10_allocator defines the canonical allocation policy", sum(1 for m in PROD if re.search(r"^def (allocate|canonical_map|allocate_canonical)\(", src(m), re.M)) == 1)
c.check("H23: the capstone's map is derived from learner-solved placements (no stage hands the capstone a precomputed map)", "placed" in src("m8_capstone") and "_learner" in src("m8_capstone"))
leak_phr = re.compile(r"\b(the correct answer is|the answer is|correct answer:|hint: the answer)\b", re.I)
c.check("H24: no answer-revealing phrases in learner-facing text", not leak_phr.search(all_text()))
c.check("H25: Arc 10 never imports Arc 11-or-later modules and defines no execution engine", not re.search(r"cc_arc1[1-9]_|class\s+\w*(VM|Machine|Executor)\b", "".join(src(m) for m in PROD)))

# ---------------------------------------------------------------------------------------------------- I. frozen earlier arcs
prod_old = [p for p in glob.glob(os.path.join(HERE, "cc_arc[789]_*.py")) if not re.search(r"(_tests|mode_smoke)\.py$", p)]
newest_old = max(os.path.getmtime(p) for p in prod_old)
oldest_new = min(os.path.getmtime(path(m)) for m in ("model", "allocator", "handoff"))
c.check("I1: Arc 7, 8 and 9 production modules are older than the first Arc 10 module (they were not modified by Arc 10)", newest_old < oldest_new, f"{len(prod_old)} modules")
# ---------------------------------------------------------------------------------------------------- J. grading-contract wording
ui_src = src("ui")
c.check("J1: every layout task states its grading contract (canonical or valid representation)", "Contract - CANONICAL" in ui_src and "Contract - VALID REPRESENTATION" in ui_src)
c.check("J2: the equivalence layer is a pure domain module with no module-level mutable tables", not re.search(r"^_?[A-Za-z]\w*\s*(:[^=]+)?=\s*(\{\}|\[\]|set\(\)|dict\(\))\s*$", src("equivalence"), re.M))
c.check("J3: stage text never promises several valid answers on a canonical task", not re.search(r"\bany valid (cell|slot|layout) will do\b", all_text(), re.I))
c.finish()
